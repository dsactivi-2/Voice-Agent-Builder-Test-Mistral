import json
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from itertools import pairwise
from pathlib import Path
from zipfile import ZipFile

REPO = Path(__file__).resolve().parents[1]
TOOLS = REPO / "tools"
SCANNER = TOOLS / "modulpruefung.py"
TEMPLATE = REPO / "automation/voice_template"


class ModuleRegression(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory(prefix="modultest ")))

    def write(self, name, content):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def run_scan(self, *args, script=SCANNER):
        return subprocess.run([sys.executable, "-B", script, *args], cwd=self.root,
                              capture_output=True, text=True, timeout=15, check=False)

    def report(self, *args, script=SCANNER):
        result = self.run_scan(*args, script=script)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_real_lookup_import_reaches_worker_and_plans_matching_tests(self):
        report = self.report("voice_runtime/lookup.py")
        self.assertEqual(report["direkt"], ["voice_runtime/knowledge.py"])
        self.assertIn("agent.py", report["indirekt"])
        self.assertNotIn("voice_runtime/callback.py", report["indirekt"])
        edge, = [row for row in report["importbelege"] if row["importiert"] == "voice_runtime/lookup.py"]
        line = (TEMPLATE / edge["importeur"]).read_text().splitlines()[edge["zeile"] - 1]
        self.assertIn("from .lookup import", line)
        self.assertEqual(report["zyklusbeispiel"], [])
        self.assertIn("DS-Scripts", report["pruefort"])
        for check in report["pruefungen"]:
            self.assertEqual(check["status"], "noch auszuführen")
            args = shlex.split(check["befehl"])
            self.assertTrue((REPO / "tests" / args[args.index("-p") + 1]).is_file())
        commands = " ".join(item["befehl"] for item in report["pruefungen"])
        self.assertIn("test_shared_lookup_in_generated_text_profile", commands)
        self.assertIn("test_livekit_runtime.py", commands)
        self.assertNotIn("test_voice_callback.py", commands)

    def test_real_optional_callback_has_a_separate_contract_test(self):
        report = self.report("voice_runtime/callback.py")
        self.assertEqual(report["direkt"], ["voice_runtime/tools.py"])
        self.assertIn("agent.py", report["indirekt"])
        commands = " ".join(row["befehl"] for row in report["pruefungen"])
        self.assertIn("test_voice_callback.py", commands)
        self.assertNotIn("test_shared_lookup_in_generated_text_profile", commands)

    def test_profile_and_native_cache_produce_same_report_as_checkout(self):
        baseline = self.report("voice_runtime/lookup.py")
        profile = self.root / "entpacktes Profil"
        (profile / "tools").mkdir(parents=True)
        for name in ("modulpruefung.py", "template_source.py"):
            shutil.copyfile(TOOLS / name, profile / "tools" / name)
        cache = self.root / "nativer Cache"
        shutil.copytree(profile, cache)
        shutil.copytree(TEMPLATE, profile / "automation/voice_template")
        self.assertEqual(self.report("voice_runtime/lookup.py", script=profile / "tools" / SCANNER.name), baseline)
        (cache / ".codex-plugin").mkdir()
        (cache / ".codex-plugin/plugin.json").write_text('{"version": "probe"}')
        (cache / "resources").mkdir()
        with ZipFile(cache / "resources/Sprachvorlage-probe.zip", "w") as archive:
            for path in [TEMPLATE / "modules.json", *TEMPLATE.rglob("*.py")]:
                archive.write(path, path.relative_to(REPO))
        self.assertEqual(self.report("voice_runtime/lookup.py", script=cache / "tools" / SCANNER.name), baseline)

    def test_absolute_relative_and_local_imports_in_namespace_packages(self):
        self.write("firma/voice/__init__.py", "")
        self.write("firma/voice/sprache.py", 'text = "Hallo"\n')
        self.write("firma/voice/ansage.py", "def ansage():\n    from .sprache import text\n    return text\n")
        self.write("firma/tools/sprachtest.py", "from ..voice import sprache\n")
        self.write("start.py", "import firma.voice.ansage as ansage\nfrom firma.tools import sprachtest\n")
        self.write("zweiter_start.py", "from firma.voice import sprache\nimport start\n")
        report = self.report("--quelle", ".", "firma/voice/sprache.py")
        self.assertEqual(report["direkt"], ["firma/tools/sprachtest.py", "firma/voice/ansage.py", "zweiter_start.py"])
        self.assertEqual(report["indirekt"], ["start.py"])
        self.assertEqual(report["ungeklaert"], [])
        init = self.report("--quelle", ".", "firma/voice/__init__.py")
        self.assertIn("start.py", init["direkt"])
        self.assertIsNone(report["pruefungen"][0]["befehl"])

    def test_cycle_is_bounded_and_reports_members_once(self):
        self.write("a.py", "import b\n")
        self.write("b.py", "from c import fachwert\n")
        self.write("c.py", "from a import berechne\n")
        self.write("client.py", "import a, b\n")
        report = self.report("a.py", "--quelle", self.root)
        self.assertEqual(report["direkt"], ["c.py", "client.py"])
        self.assertEqual(report["indirekt"], ["b.py"])
        cycle = report["zyklusbeispiel"]
        self.assertEqual(set(cycle), {"a.py", "b.py", "c.py"})
        edges = {(row["importeur"], row["importiert"]) for row in report["importbelege"]}
        self.assertEqual(cycle[0], cycle[-1])
        self.assertTrue(all(pair in edges for pair in pairwise(cycle)))
        self.write("eins.py", "import eins\n")
        self.assertEqual(self.report("eins.py", "--quelle", ".")["zyklusbeispiel"], ["eins.py", "eins.py"])

    def test_dynamic_and_unresolved_edges_and_source_are_read_only(self):
        self.write("paket/__init__.py", "")
        self.write("paket/kern.py", "raise RuntimeError('Quellcode wurde ausgeführt')\n")
        self.write("geladen.py", "import importlib as loader\nloader.import_module('paket.kern')\n")
        self.write("offen.py", "from importlib import import_module as laden\nladen(modulname)\n")
        self.write("paket/verbraucher.py",
                   "import json\nfrom .fehlt import wert\nfrom .. import fremd\nimport drittdienst\nfrom . import *\n")
        self.write("einsprung.py", "__import__('paket.kern')\n")
        self.write("venv/alt.py", "kein : python : hier")
        self.write(".beispiel/alt.py", "import paket.kern\n")
        report = self.report("paket/kern.py", "--quelle", ".")
        self.assertEqual(report["direkt"], ["einsprung.py", "geladen.py"])
        warnings = {(row["datei"], row["zeile"]): row["ziel"] for row in report["ungeklaert"]}
        self.assertEqual(warnings, {
            ("offen.py", 2): "importlib.import_module",
            ("paket/verbraucher.py", 2): "paket.fehlt",
            ("paket/verbraucher.py", 3): "..",
            ("paket/verbraucher.py", 4): "drittdienst",
            ("paket/verbraucher.py", 5): "paket.*",
        })
        self.assertFalse(list(self.root.rglob("__pycache__")))

    def test_custom_project_plans_its_own_executable_unittest(self):
        self.write("zahlen.py", "def zwei():\n    return 2\n")
        self.write("auftrag.py", "from zahlen import zwei\n")
        self.write("tests/__init__.py", "")
        self.write("tests/test_auftrag.py",
                   "from unittest import TestCase as Fall\nfrom auftrag import zwei\n"
                   "class Auftrag(Fall):\n    def test_zwei(self):\n        self.assertEqual(zwei(), 2)\n")
        self.write("tests/test_fachfall.py", "from zahlen import zwei\ndef test_zwei():\n    assert zwei() == 2\n")
        report = self.report("zahlen.py", "--quelle", self.root)
        self.assertIn("tests/test_auftrag.py", report["indirekt"])
        self.assertEqual(report["pruefort"], str(self.root))
        checks = report["pruefungen"]
        self.assertEqual(len(checks), 2)
        for check in checks:
            self.assertEqual(check["status"], "noch auszuführen")
        self.assertIsNone(checks[1]["befehl"])
        self.assertIn("test_fachfall.py", checks[1]["prueffall"])
        _, *args = shlex.split(checks[0]["befehl"])
        proof = subprocess.run([sys.executable, *args], cwd=self.root, capture_output=True, text=True,
                               timeout=15, check=False)
        self.assertEqual(proof.returncode, 0, proof.stderr)
        self.assertIn("Ran 1 test", proof.stderr)

    def test_invalid_targets_fail_and_unrelated_syntax_is_reported(self):
        self.write("gut.py", "x = 1\n")
        (self.root / "link.py").symlink_to(self.root / "gut.py")
        for name in ["../gut.py", str(self.root / "gut.py"), ".", "gut.json", "fehlt.py", "link.py"]:
            with self.subTest(name=name):
                failure = self.run_scan("--quelle", ".", name)
                self.assertNotEqual(failure.returncode, 0)
                self.assertEqual(failure.stdout, "")
                self.assertIn("Modulprüfung abgebrochen", failure.stderr)
        self.assertNotEqual(self.run_scan("--quelle", "gut.py", "gut.py").returncode, 0)
        self.write("defekt.py", "def (\n")
        self.write("nutzt.py", "import gut\n")
        partial = self.report("--quelle", ".", "gut.py")
        self.assertEqual(partial["direkt"], ["nutzt.py"])
        self.assertFalse(partial["alle_dateien_gelesen"])
        self.assertEqual([row["datei"] for row in partial["lesefehler"]], ["defekt.py"])
        self.assertIn("Zeile 1", partial["lesefehler"][0]["grund"])
        failure = self.run_scan("--quelle", ".", "defekt.py")
        self.assertNotEqual(failure.returncode, 0)
        self.assertEqual(failure.stdout, "")
        self.assertIn("defekt.py, Zeile 1", failure.stderr)

    def test_source_encoding_and_ambiguous_module_name(self):
        (self.root / "kern.py").write_bytes("# coding: latin-1\ntext = 'Grüße'\n".encode("latin-1"))
        self.assertEqual(self.report("kern.py", "--quelle", ".")["direkt"], [])
        self.write("kern/__init__.py", "")
        result = self.run_scan("kern.py", "--quelle", ".")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Mehrdeutiger Modulname", result.stderr)
