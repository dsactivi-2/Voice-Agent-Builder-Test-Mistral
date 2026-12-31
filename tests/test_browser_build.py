import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
import unittest


UI = Path(__file__).resolve().parents[1] / "oberflaeche"


class BrowserBuild(unittest.TestCase):
    def test_build_arguments_need_no_shell_quoting(self):
        command = json.loads((UI / "package.json").read_text(encoding="utf-8"))["scripts"]["build"]
        args = shlex.split(command)
        for arg in args:
            self.assertRegex(arg, r"\A[A-Za-z0-9_./=:-]+\Z")
        self.assertEqual(command.split(), args)
        self.assertEqual(subprocess.list2cmdline(args), command)

    @unittest.skipUnless((UI / "node_modules/esbuild/package.json").is_file(),
                         "Der Frontend-Bautest benötigt npm ci im Ordner oberflaeche.")
    def test_pinned_build_emits_production_react(self):
        package = json.loads((UI / "package.json").read_text(encoding="utf-8"))
        installed = json.loads((UI / "node_modules/esbuild/package.json").read_text(encoding="utf-8"))
        self.assertEqual(installed["version"], package["devDependencies"]["esbuild"])
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "ansicht.js"
            meta = Path(tmp) / "meta.json"
            npm = "npm.cmd" if os.name == "nt" else "npm"
            result = subprocess.run([shutil.which(npm) or npm, "run", "build", "--",
                                     f"--outfile={output}", f"--metafile={meta}"],
                                    cwd=UI, env=dict(os.environ, NODE_ENV="development"),
                                    capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stderr)
            bundle, = json.loads(meta.read_text(encoding="utf-8"))["outputs"].values()
            inputs = {path.replace("\\", "/") for path, info in bundle["inputs"].items() if info["bytesInOutput"]}
            self.assertIn("node_modules/react/cjs/react.production.js", inputs)
            self.assertIn("node_modules/react-dom/cjs/react-dom-client.production.js", inputs)
            self.assertFalse(any(path.endswith(".development.js") for path in inputs), inputs)
            self.assertTrue(output.read_bytes() == (UI / "ansicht.js").read_bytes(),
                            "Das gebaute Produktionsbundle weicht von der ausgelieferten Datei ab.")
