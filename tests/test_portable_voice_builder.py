import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


REPO = Path(__file__).resolve().parents[1]


def copy_profile(target):
    """Kopiert nur die Dateien des Profils, ohne Git-Daten, Pakete und Zwischenstände."""
    return shutil.copytree(REPO, target, ignore=shutil.ignore_patterns(
        ".git", ".venv", "node_modules", "__pycache__", ".pytest_cache"))


class BuilderMetadataTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.profile = copy_profile(Path(temporary.name) / "profil")

    def call(self, *args):
        return subprocess.run([sys.executable, "-B", self.profile / "tools/voice_builder.py", *args],
                              cwd=self.profile, capture_output=True, text=True, timeout=15)

    def set_description(self, name, description):
        path = self.profile / ".agents/skills" / name / "SKILL.md"
        body = path.read_text(encoding="utf-8").partition("\n---\n")[2]
        path.write_text(f"---\nname: {name}\ndescription: {description}\n---\n{body}", encoding="utf-8")

    def test_catalog_and_plan_keep_reader_with_overlapping_guide_entry(self):
        guide_path = self.profile / "knowledge/voice-planung.json"
        guide = json.loads(guide_path.read_text(encoding="utf-8"))
        guide["anbindungen"]["airtable"] = "Eine spätere Erweiterung planen."
        guide_path.write_text(json.dumps(guide), encoding="utf-8")
        plan = json.loads(self.call("plan", "--role", "support", "--channel", "telefon",
                                    "--integration", "airtable").stdout)["anbindungen"]
        self.assertEqual(plan[0]["stand"], "Codex-Leseadapter vorhanden")
        catalog = json.loads(self.call("katalog").stdout)["anbindungen"]
        self.assertEqual(catalog["airtable"], "Codex-Leseadapter · Datensatz-IDs der ersten Seite lesen")
        self.assertTrue(catalog["n8n"].startswith("Planungsoption · "))
        self.assertTrue(catalog["n8n-callback"].startswith("Optionales Werkzeug der Sprachvorlage · "))

    def test_selftest_accepts_folded_literal_and_plain_multiline_descriptions(self):
        self.set_description("agent-builder", "|\n  Erste Zeile.\n\n  Beispiel: zweite Zeile.")
        self.set_description("dinko-umbau", ">-\n  Einen Umbau\n  gemeinsam planen.")
        self.set_description("sprachkosten", "Kosten\n  je Gespräch vergleichen.")
        result = self.call("selftest")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_selftest_rejects_empty_description_and_unknown_top_level_fields(self):
        for value, message in (("|", "Skill-Kopf unvollständig"),
                               ("|\n  Ablauf: lokal prüfen.\nmodel: fremd", "Unerwartetes Feld")):
            with self.subTest(value=value):
                self.set_description("agent-builder", value)
                result = self.call("selftest")
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(message, result.stderr)

    def test_selftest_checks_indented_shell_fences(self):
        skill = self.profile / ".agents/skills/agent-builder/SKILL.md"
        original = skill.read_text(encoding="utf-8")
        for marker, language, variable in (
                ("```", "bash", "$CLAUDE_PLUGIN_ROOT"), ("~~~", "sh", "${ARGUMENTS}"),
                ("````", "zsh", "$ARGUMENTS"), ("```", "shell", "${CLAUDE_PLUGIN_ROOT}"),
                ("~~~", "Console", "$ARGUMENTS"), ("```", "shell-session", "$CLAUDE_PLUGIN_ROOT"),
                ("```", "shellscript", "$ARGUMENTS"), ("~~~", "BASH title=Beispiel", "${ARGUMENTS}")):
            with self.subTest(language=language):
                skill.write_text(original + f'\n1. Prüfe die Ausgabe.\n\n   {marker}{language}\n'
                                 f'   echo "{variable}"\n   {marker}\n', encoding="utf-8")
                result = self.call("selftest")
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("hostspezifische Variable voraus: agent-builder", result.stderr)

        skill.write_text(original + '\n   ````markdown\n   ```sh\n   echo "$ARGUMENTS"\n   ```\n   ````\n'
                         '   ~~~bash\n   echo "$datei"\n   ~~~~\nText zu `$CLAUDE_PLUGIN_ROOT`.\n'
                         '```console\n$ echo "$datei"\n```\n```text\nDie Variable heißt $ARGUMENTS.\n```\n',
                         encoding="utf-8")
        result = self.call("selftest")
        self.assertEqual(result.returncode, 0, result.stderr)


class ReportComparisonTest(unittest.TestCase):
    def test_file_selection_and_deep_reports(self):
        result = subprocess.run(["node", "--test", REPO / "tests/report_comparison.mjs"],
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_distinct_report_paths_and_values(self):
        script = """import { reportRows } from './report-rows.mjs';
                    console.log(JSON.stringify(Object.fromEntries(reportRows(JSON.parse(process.argv[1])))));"""
        report = {"a.b": {"c": 1}, "a": {"b": {"c": 2}}, "x": ["3", {}], "x[0]": 3,
                  "": {"0": None}, "quoted\"key": [], "back\\slash": True}
        result = subprocess.check_output(["node", "--input-type=module", "-e", script, json.dumps(report)],
                                         cwd=REPO / "oberflaeche", text=True)
        self.assertEqual(json.loads(result), {
            '$["a.b"].c': "1", "$.a.b.c": "2", "$.x[0]": '"3"', "$.x[1]": "{}",
            '$["x[0]"]': "3", '$[""]["0"]': "null", r'$["quoted\"key"]': "[]", r'$["back\\slash"]': "true",
        })


class PortableVoiceBuilder(unittest.TestCase):
    def test_shared_lookup_in_generated_text_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            policy = root / "hotel.md"
            policy.write_text("Frühstück beginnt um sieben.\n\nDie Rezeption ist durchgehend erreichbar.")
            command = [sys.executable, "-B", REPO / "tools/builder.py", "build",
                       "--name", "Test", "--goal", "Hotelregeln nachschlagen", "--role", "hotel",
                       "--tool", "wissen-nachschlagen", "--source", policy, "--out", root / "profile"]
            profile = Path(subprocess.check_output(command, text=True).strip())
            lookup = [sys.executable, "-B", profile / "lookup_knowledge.py"]
            result = json.loads(subprocess.check_output([*lookup, "Frühstück"], text=True))
            self.assertEqual(result["treffer"], [{"quelle": "hotel.md", "text": "Frühstück beginnt um sieben."}])
            self.assertEqual(json.loads(subprocess.check_output([*lookup, "Sauna"], text=True))["status"], "ohne_treffer")

    def test_profile_runs_from_a_copy_with_spaces_in_its_path(self):
        with tempfile.TemporaryDirectory(prefix="voice builder ") as tmp:
            base = Path(tmp)
            profile = copy_profile(base / "Profil Kopie")
            shell = ["bash", str(profile / "shell/voice-builder.sh")]
            env = dict(os.environ, VOICE_BUILDER_PYTHON=sys.executable)
            def run(*args):
                return subprocess.run([*shell, *args], cwd=base, env=env, capture_output=True, text=True)
            probe = run("selftest")
            self.assertEqual(probe.returncode, 0, probe.stderr)
            self.assertIn("Selbsttest bestanden", probe.stdout)
            self.assertEqual(run("module").returncode, 0)
            result = run("plan", "--role", "hotel", "--channel", "telefon", "--integration", "n8n-callback",
                         "--integration", "n8n", "--integration", "airtable", "--training", "--dinko")
            plan = json.loads(result.stdout)
            self.assertEqual([c["stand"] for c in plan["anbindungen"]],
                             ["Optionales Werkzeug der Sprachvorlage", "Planungsoption", "Codex-Leseadapter vorhanden"])
            self.assertIn("gespraechstraining", plan["skills"])
            self.assertNotIn("gespraechslage", plan["skills"])
            catalog = json.loads((profile / ".agents/plugins/marketplace.json").read_text())
            self.assertEqual(catalog["plugins"][0]["source"]["path"], "./")
            self.assertTrue((profile / "automation/profile_import.py").is_file())
            catalog_js = (profile / "oberflaeche/katalog.js").read_text()
            content = json.loads(catalog_js.removeprefix("window.voiceBuilderCatalog = ").rstrip().removesuffix(";"))
            self.assertEqual(set(content["pruefwerkzeuge"]), {"modul-regression", "mcp-pruefung", "sprachkosten"})
            skills = {f.parent.name for f in profile.glob(".agents/skills/*/SKILL.md")}
            self.assertEqual(skills, {"agent-builder", "dinko-umbau", "gespraechslage", "gespraechstraining",
                                      "voice-architektur", "werkzeugvertrag", "modul-regression", "mcp-pruefung", "sprachkosten"})
            for required in ("CLAUDE.md", "ISSUES.md", "decisions/ADR-0003-ecc-builder-skills.md", "knowledge/ecc-vergleich.json",
                             "docs/modulpruefung.md", "docs/mcp-pruefung.md", "docs/sprachkosten.md"):
                self.assertTrue((profile / required).is_file(), required)
            manifests = [json.loads((profile / f".{host}-plugin/plugin.json").read_text()) for host in ("codex", "claude")]
            self.assertTrue(all(meta["skills"] == "./.agents/skills/" for meta in manifests))
            self.assertEqual(manifests[0]["version"], manifests[1]["version"])
            self.assertIn("modul-regression", plan["skills"])
            self.assertNotIn("sprachkosten", plan["skills"])
            self.assertNotIn("mcp-pruefung", plan["skills"])
            plain = json.loads(run("plan", "--role", "support", "--channel", "browser").stdout)
            self.assertEqual(plain["pruefwerkzeuge"], [])
            docs = json.loads(run("plan", "--role", "support", "--channel", "browser", "--integration", "livekit-docs",
                                  "--mcp-pruefung", "--kostenvergleich").stdout)
            self.assertEqual([item["skill"] for item in docs["pruefwerkzeuge"]], ["mcp-pruefung", "sprachkosten"])
            modules = json.loads(run("plan", "--role", "support", "--channel", "browser", "--modulaenderung").stdout)
            self.assertEqual([item["skill"] for item in modules["pruefwerkzeuge"]], ["modul-regression"])
            self.assertEqual(run("mcp-pruefung", str(profile / "fixtures/mcp-pruefung/beispiel.json")).returncode, 1)
            self.assertEqual(run("mcp-pruefung", str(profile / "fehlt.json")).returncode, 2)
            self.assertEqual(run("sprachkosten", str(profile / "fixtures/sprachkosten/vergleich.json")).returncode, 0)
            self.assertEqual(run("modulpruefung", "voice_runtime/lookup.py").returncode, 0)
            self.assertNotEqual(run("modulpruefung", "gibt-es-nicht.py").returncode, 0)
            self.assertFalse((profile / "hooks").exists() or (profile / ".mcp.json").exists())
            self.assertFalse(list((profile / "automation").rglob("SKILL.md")))
            self.assertFalse(list(base.rglob("voice-projects")))
            evidence = profile / ".agents/skills/werkzeugvertrag/references/agent-harness-construction.md"
            evidence.write_text("verändert")
            self.assertNotEqual(run("selftest").returncode, 0)

    def test_pilot_and_external_results(self):
        script = REPO / "tools/wissenstest.py"
        def run(*args):
            return subprocess.check_output([sys.executable, "-B", script, *args], text=True)
        for satz in ("A", "B"):
            result = json.loads(run("pilot", "--satz", satz))
            self.assertEqual(result["graph"]["gruppen"]["beziehung"]["richtig_mit_beleg"], 20)
            self.assertEqual(result["graph"]["fremde_oder_geloeschte_belege"], 0)
        exported = json.loads(run("fragen"))
        self.assertEqual(len(exported["fragen"]), 60)
        self.assertNotIn("antwort", exported["fragen"][0])
        answers = [{"id": q["id"], "antwort": None, "belege": []} for q in exported["fragen"]]
        foreign = next(d for d in exported["dokumente"] if d["mandant"] != exported["fragen"][0]["mandant"])
        answers[0]["belege"] = [foreign["id"]]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "antworten.json"
            path.write_text(json.dumps(answers))
            report = json.loads(run("vergleich", "--antworten", path))
            self.assertEqual(report["fremde_oder_geloeschte_belege"], 1)
            self.assertEqual(report["korrekte_enthaltungen"], 20)
            self.assertIsNone(report["p95_ms"])
            path.write_text(json.dumps(answers + [answers[0]]))
            with self.assertRaises(subprocess.CalledProcessError):
                run("vergleich", "--antworten", path)
