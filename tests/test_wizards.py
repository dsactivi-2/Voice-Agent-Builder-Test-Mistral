import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "automation"))
import agent_wizard
from agent_wizard import TEMPLATE, build, main, validate


class Wizards(unittest.TestCase):
    def setUp(self):
        self.p = dict(
            id="beratung",
            name="Lina",
            persona="Beraterin",
            address="du",
            style="freundlich",
            product="Kosmetik",
            goal="Beratung",
            knowledge="Produkt A",
            llm="openai/test",
            tts="cartesia/test:stimme",
            stt="deepgram/test",
        )

    def test_build_is_versioned_and_verified(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = build(root, self.p)
            self.assertEqual(first, build(root, self.p))
            second = build(root, dict(self.p, address="Sie"))
            self.assertNotEqual(second, first)
            self.assertEqual(
                json.loads((first / "profile.json").read_text())["address"], "du"
            )
            (first / "agent.py").write_text("changed")
            with self.assertRaisesRegex(ValueError, "weicht"):
                build(root, self.p)

    def test_custom_profile_is_validated_and_changes_build(self):
        from importlib.resources import files

        raw = files("voice_hormones.profiles").joinpath("support_de.toml").read_text()
        with tempfile.TemporaryDirectory() as tmp:
            data = dict(self.p, gespraechsrolle="individuell", hormonprofil_toml=raw)
            target = build(Path(tmp), data)
            self.assertEqual(json.loads((target / "profile.json").read_text())["hormonprofil_toml"], raw)
            self.assertNotEqual(target, build(Path(tmp), dict(data, hormonprofil_toml=raw + "\n")))
            with self.assertRaises(ValueError):
                build(Path(tmp), dict(data, hormonprofil_toml="[meta]"))

    def test_bad_module_fails(self):
        for key, value in [
            ("knowledge", ""),
            ("address", "egal"),
            ("tts", "provider/model"),
            ("id", "../other"),
            ("tools_requested", ["kalender-schreiben"]),
            ("voice_profile_version", 99),
        ]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate(dict(self.p, **{key: value}))
        for changes in ({"role": "hotel"}, {"language": "en"}, {"stt": "anbieter/modell:en", "language": "de"},
                        {"address": "you", "language": "en", "gespraechsrolle": "verkauf"},
                        {"tools_requested": ["n8n-callback"]}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                validate(dict(self.p, **changes))

    def test_nested_modules_are_versioned_verified_and_staged(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base = root / "template"
            shutil.copytree(TEMPLATE, base)
            profile = dict(self.p, tools_requested=["n8n-callback"], tenant_id="test")
            with patch("agent_wizard.TEMPLATE", base):
                first = build(root, profile)
                filename = "voice_runtime/factory.py"
                original = (first / filename).read_bytes()
                (base / filename).write_bytes(original + b"\n")
                second = build(root, profile)
                self.assertNotEqual(second, first)
                self.assertEqual((first / filename).read_bytes(), original)
                self.assertIn("COPY --chown=worker:worker voice_runtime/", (second / "Dockerfile").read_text())
                local_path = root / "profiles" / "beratung.json"
                local_path.parent.mkdir()
                local_path.write_text(json.dumps(profile))

                def fake_lk(command, *, cwd):
                    self.assertEqual(command[:4], ["lk", "--project", "offline", "agent"])
                    self.assertEqual((cwd / filename).read_bytes(), (second / filename).read_bytes())
                    self.assertEqual((cwd / "voice_runtime/callback.py").read_bytes(),
                                     (second / "voice_runtime/callback.py").read_bytes())
                    if command[-1] == "create":
                        (cwd / "livekit.toml").write_text("[agent]\nid='offline'\n")
                    else:
                        self.assertTrue((cwd / "livekit.toml").is_file())

                argv = ["agent_wizard.py", "deploy", "--id", "beratung", "--project", "offline", "--root", str(root)]
                with patch("agent_wizard.run", side_effect=fake_lk) as cli, patch("agent_wizard.event"), \
                     patch.object(sys, "argv", argv):
                    main()
                    cli.assert_not_called()
                    argv.append("--apply")
                    main()
                    main()
                self.assertEqual([c.args[0][-1] for c in cli.call_args_list], ["create", "status", "deploy", "status"])
                self.assertFalse((second / "livekit.toml").exists())
                (second / filename).write_text("abweichend")
                with self.assertRaisesRegex(ValueError, "weicht"):
                    build(root, profile)

    def test_old_builder_profile_and_rejected_requests(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "fachprofil"
            (source / "wissen").mkdir(parents=True)
            (source / "wissen/regel.md").write_text("Fiktive Regel.")
            path = source / "profile.json"
            old = dict(name="Altprofil", goal="Hotelanfragen", role="hotel", method="Prüfe die alte Regel.",
                       sources=["regel.md"], tools_requested=[])

            def create(template, *options):
                return subprocess.run([sys.executable, TEMPLATE.parent / "agent_wizard.py", "new",
                                       "--root", root / "voice", "--id", "probe", "--from-profile", template,
                                       "--style", "klar", "--address", "Sie", "--product", "Hotel",
                                       "--llm", self.p["llm"], "--stt", self.p["stt"], "--tts", self.p["tts"],
                                       *options], text=True, capture_output=True,
                                      env={**os.environ, "DS_WIZARD_LOG_DIR": str(root / "log")})

            for changes, error in [({"connectors": ["grafana"]}, "Codex-Leseadapter"),
                                   ({"tools_requested": ["kalender-schreiben"]}, "kalender-schreiben"),
                                   ({"tools_requested": ["n8n-callback"]}, "--tenant-id"),
                                   ({"sources": ["../regel.md"]}, "Dateiname"),
                                   ({"sources": ["fehlt.txt"]}, "Wissensquelle")]:
                path.write_text(json.dumps(dict(old, **changes)))
                with self.subTest(changes=changes):
                    result = create(source)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(error, result.stderr)
                    self.assertFalse((root / "voice/profiles/probe.json").exists())
            path.write_text(json.dumps(old))
            result = create(path)
            self.assertEqual(result.returncode, 0, result.stderr)
            saved = json.loads((root / "voice/profiles/probe.json").read_text())
            self.assertEqual(saved["knowledge_sources"], {"regel.md": "Fiktive Regel."})
            self.assertEqual((saved["method"], saved["role"], saved["persona"], saved["voice_profile_version"]),
                             (old["method"], "hotel", "hotel", 2))

    def test_edit_can_retire_unimplemented_requests_in_an_old_voice_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "profiles/beratung.json"
            path.parent.mkdir()
            old = dict(self.p, tools_requested=["fremddienst"], connectors=["grafana"])
            previous = json.dumps(old, indent=2).encode()
            path.write_bytes(previous)
            with patch("agent_wizard.event"), patch.object(sys, "argv", [
                    "agent_wizard.py", "edit", "--root", tmp, "--id", "beratung", "--no-tools"]):
                main()
            snapshot, = (root / "profiles/history/beratung").iterdir()
            self.assertEqual(snapshot.read_bytes(), previous)
            saved = json.loads(path.read_text())
            self.assertEqual(saved["tools_requested"], [])
            self.assertNotIn("connectors", saved)
            self.assertEqual(saved["knowledge"], self.p["knowledge"])
            self.assertTrue(build(root, saved).is_dir())

    def test_missing_wheel_copy_instruction_stops_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            template = root / "template"
            shutil.copytree(agent_wizard.TEMPLATE, template)
            dockerfile = template / "Dockerfile"
            dockerfile.write_bytes(dockerfile.read_bytes().replace(b"COPY requirements.txt .", b"# COPY requirements.txt ."))
            with patch.object(agent_wizard, "TEMPLATE", template), self.assertRaisesRegex(ValueError, "COPY"):
                build(root, dict(self.p, gespraechsrolle="support"))
            self.assertFalse((root / "builds").exists())

    def test_empty_interactive_toml_path_and_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            args = [sys.executable, agent_wizard.__file__, "new", "--id", "probe", "--root", tmp,
                    "--gespraechsrolle", "individuell", "--language", "de", "--no-tools"]
            env = dict(os.environ, DS_WIZARD_LOG_DIR=tmp)
            # Ohne echtes Terminal, weil abgeschottete Prüfungen keines öffnen dürfen.
            with patch.object(sys, "argv", args[1:]), patch.object(sys, "stdin") as stdin, \
                    patch("builtins.input", return_value="") as eingabe:
                stdin.isatty.return_value = True
                with self.assertRaisesRegex(ValueError, "Eingabe fehlt: Pfad"):
                    main()
            eingabe.assert_called_once()
            directory = subprocess.run([*args, "--hormonprofil", tmp], env=env, capture_output=True, text=True)
            self.assertNotEqual(directory.returncode, 0)
            self.assertIn("TOML-Datei", directory.stderr)
            self.assertFalse((Path(tmp) / "profiles").exists())



