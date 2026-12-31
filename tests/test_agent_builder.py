import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TOOL = Path(__file__).resolve().parents[1] / "tools/builder.py"


class BuilderTest(unittest.TestCase):
    def test_build_reuse_and_remodel(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            doc = root / "handbuch.md"
            doc.write_text("Fiktiver Testbetrieb: Empfang bis 17 Uhr.")
            cmd = [sys.executable, str(TOOL), "build", "--name", "Fiktiver Test",
                   "--goal", "Anfragen klären", "--source", str(doc), "--out", str(root / "builds")]
            def build(role):
                return Path(subprocess.check_output([*cmd, "--role", role], text=True).strip())
            first = build("allgemein")
            self.assertEqual(first, build("allgemein"))
            second = build("hotel")
            self.assertNotEqual(first, second)
            self.assertEqual((first / "wissen/handbuch.md").read_text(), doc.read_text())
            self.assertEqual(json.loads((first / "profile.json").read_text())["role"], "allgemein")
            diff = subprocess.check_output([sys.executable, TOOL, "diff", first, second], text=True)
            self.assertIn("Hotelverwaltungssystem", diff)
            (second / "AGENTS.md").write_text("manuell geändert")
            result = subprocess.run([*cmd, "--role", "hotel"], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("weicht vom Build ab", result.stderr)

    def test_all_roles_and_missing_knowledge(self):
        roles = subprocess.check_output([sys.executable, TOOL, "roles"], text=True)
        self.assertEqual(len(roles.splitlines()), 8)
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run([sys.executable, TOOL, "build", "--role", "sales",
                                     "--name", "Test", "--goal", "Beraten", "--out", tmp,
                                     "--source", str(Path(tmp) / "fehlt.md")], capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(list(Path(tmp).iterdir()))
