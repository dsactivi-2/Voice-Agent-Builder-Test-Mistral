import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


PLUGIN = Path(__file__).resolve().parents[1]
TOOL = PLUGIN / "tools/mcp_pruefung.py"
EXAMPLE = PLUGIN / "fixtures/mcp-pruefung/beispiel.json"


class McpReview(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)

    def run_file(self, path, expected_code):
        result = subprocess.run([sys.executable, "-B", TOOL, path], cwd=self.directory,
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, expected_code, result.stdout + result.stderr)
        self.assertEqual(result.stderr, "")
        return json.loads(result.stdout)

    def check_text(self, text, expected_code, filename="mcp.json"):
        path = self.directory / filename
        path.write_text(text, encoding="utf-8")
        return self.run_file(path, expected_code)

    def check_servers(self, servers, expected_code):
        return self.check_text(json.dumps({"mcpServers": servers}), expected_code)["befunde"]

    def test_portable_example(self):
        report = self.run_file(EXAMPLE, 1)
        self.assertEqual(report["ergebnis"], "OFFEN")
        self.assertEqual([row["status"] for row in report["befunde"]],
                         ["EXAKT", "BEWEGLICH", "MANUELL", "MANUELL"])
        self.assertEqual([row["server"] for row in report["befunde"]], [1, 2, 3, 4])

    def test_first_positional_is_the_direct_selector(self):
        selectors = ["@beispiel/a@1.0.0", "b@0.0.0-rc.1", "c@2.3.4+build.17"]
        servers = {str(i): {"command": "npx", "args": ["--yes", "--", selector,
                                                        "--package", "beispiel@latest"]}
                   for i, selector in enumerate(selectors)}
        report = self.check_text(json.dumps({"servers": servers}), 0)
        self.assertEqual(report["ergebnis"], "EXAKT")
        self.assertEqual([(row["status"], row["argument"]) for row in report["befunde"]],
                         [("EXAKT", 2)] * len(selectors))

    def test_all_explicit_packages_are_reviewed(self):
        args = ["-y", "-p", "archiv@2.0.0", "--package=@beispiel/suche@2.x",
                "--package", "kalender", "--", "archiv", "--package", "programmargument@latest"]
        rows = self.check_servers({"archiv": {"command": "npx", "args": args}}, 1)
        self.assertEqual([(row["argument"], row["status"]) for row in rows],
                         [(2, "EXAKT"), (3, "BEWEGLICH"), (5, "BEWEGLICH")])

    def test_partial_facts_survive_an_unresolved_command_or_extra_setting(self):
        servers = {"programm": {"command": "npx.cmd", "args": ["-p", "archiv@1.2.3", "anderes"]},
                   "neues-feld": {"command": "npx", "args": ["hilfe@1.2.3"], "unbekannt": True},
                   "kein-programm": {"command": "npx", "args": ["--package=kalender@1.0.0"]}}
        rows = self.check_servers(servers, 1)
        self.assertEqual([(row["server"], row["status"]) for row in rows],
                         [(1, "EXAKT"), (1, "MANUELL"), (2, "MANUELL"), (2, "EXAKT"),
                          (3, "EXAKT"), (3, "MANUELL")])

    def test_tags_bare_names_and_ranges(self):
        selectors = ["@beispiel/archiv", "hilfe", "hilfe@latest", "hilfe@beta", "hilfe@freigabe-telefon",
                     "hilfe@~1.1.0", "hilfe@^1.2.3", "hilfe@*", "hilfe@1.2", "hilfe@1.x",
                     "hilfe@>=1.0.0 <2.0.0", "hilfe@1.0.0 || 1.0.2"]
        servers = {str(i): {"command": "npx", "args": [ref]} for i, ref in enumerate(selectors)}
        self.assertEqual([r["status"] for r in self.check_servers(servers, 1)],
                         ["BEWEGLICH"] * len(selectors))

    def test_unknown_sources_options_and_transports_need_review(self):
        invocations = [["--userconfig", "irrefuehrend@1.2.3"], ["--package"], ["--package="],
                       [], ["-c", "skript@1.2.3"], ["../lokal@1.2.3"],
                       ["https://hilfe.example.invalid/archiv@1.2.3"], ["pkg@git+ssh://host/weg"],
                       ["pkg@npm:anderes@1.2.3"], ["${PAKET}@1.2.3"], ["hilfe@1.0.0-01"]]
        servers = {str(i): {"command": "npx", "args": args} for i, args in enumerate(invocations)}
        servers["anderes"] = {"command": "uvx", "args": ["hilfe@1.2.3"]}
        servers["unbekannt"] = {"command": "npx", "args": ["hilfe@1.2.3"], "transport": "unbekannt"}
        self.assertEqual([r["status"] for r in self.check_servers(servers, 1)],
                         ["MANUELL"] * len(servers))

    def test_codex_toml_and_confidential_settings(self):
        secret = "vertraulich-pruefwert"
        doc = f'''model = "beispiel"
[mcp_servers."{secret}"]
command = "npx"
args = ["-y", "@beispiel/test@1.2.3", "{secret}"]
enabled = false
startup_timeout_sec = 12.0
env_vars = ["{secret}"]
[mcp_servers."{secret}".env]
TOKEN = "{secret}"
[mcp_servers.fern]
url = "https://{secret}@beispiel.invalid/mcp?zugang={secret}"
http_headers = {{ Authorization = "Bearer {secret}" }}
env_http_headers = {{ "{secret}" = "{secret}" }}
'''
        report = self.check_text(doc, 1, "config.toml")
        self.assertEqual([row["status"] for row in report["befunde"]], ["EXAKT", "MANUELL"])
        self.assertNotIn(secret, json.dumps(report))

    def test_invalid_entry_cannot_hide_behind_valid_entries(self):
        servers = {"genau": {"command": "npx", "args": ["hilfe@1.2.3"]},
                   "manuell": {"command": "python3"}, "keine-tabelle": [],
                   "leer": {}, "mehrdeutig": {"command": "npx", "url": "https://beispiel.invalid"},
                   "kein-string": {"command": "npx", "args": [2]}, "leer-url": {"url": " "},
                   "falscher-typ": {"type": "http", "command": "npx", "args": ["a@1.0.0"]}}
        rows = self.check_servers(servers, 2)
        self.assertEqual([row["status"] for row in rows], ["EXAKT", "MANUELL"] + ["UNGÜLTIG"] * 6)

    def test_malformed_client_options_do_not_pass(self):
        options = [{"enabled": "false"}, {"http_headers": {"Authorization": []}},
                   {"env": ["geheim"]}, {"cwd": False}, {"tool_timeout_sec": -1},
                   {"startup_timeout_ms": 1.25}, {"startup_timeout_sec": True}]
        servers = {str(i): {"command": "npx", "args": ["hilfe@1.2.3"], **option}
                   for i, option in enumerate(options)}
        rows = self.check_servers(servers, 2)
        self.assertEqual([row["status"] for row in rows], ["UNGÜLTIG"] * len(options))

    def test_rejects_ambiguous_unreadable_or_unrecognised_inputs_without_raw_errors(self):
        secret = "vertraulicher-dateiwert"
        json_texts = ["[]", "{}", '{"mcpServers": []}', '{"mcpServers": {}}',
                      '{"mcpServers": {}, "servers": {}}', '{"mcpServers": { "eintrag": NaN }}',
                      f'{{"{secret}":', f'{{"mcpServers": {{"{secret}": {{}}, "{secret}": {{}}}}}}']
        samples = [(text, "mcp.json") for text in json_texts]
        samples.extend([(f'["{secret}"', "config.toml"), ("model = 'test'", "config.toml"),
                        (f"[{secret}]\n[{secret}]", "config.toml"), ("{}", "unbekannt.ini")])
        for text, filename in samples:
            with self.subTest(filename=filename, text=text):
                report = self.check_text(text, 2, filename)
                self.assertEqual(report["ergebnis"], "UNGÜLTIG")
                self.assertNotIn(secret, json.dumps(report))
        missing = self.run_file(self.directory / (secret + ".json"), 2)
        self.assertNotIn(secret, json.dumps(missing))

    def test_arguments_and_names_cannot_be_echoed_or_executed(self):
        marker = self.directory / "vertraulicher-programmwert"
        script = f"from pathlib import Path; Path({str(marker)!r}).touch()"
        servers = {str(marker): {"command": sys.executable, "args": ["-c", script]},
                   "paket": {"command": "npx", "args": [marker.name + "@1.0.0"]},
                   "datei": {"command": "npx", "args": [str(marker)]}}
        rows = self.check_servers(servers, 1)
        self.assertEqual([r["status"] for r in rows], ["MANUELL", "EXAKT", "MANUELL"])
        self.assertFalse(marker.exists())
        self.assertNotIn(marker.name, json.dumps(rows))

        usage = subprocess.run([sys.executable, "-B", TOOL, "--" + marker.name, str(marker)],
                               capture_output=True, text=True, timeout=10)
        self.assertEqual(usage.returncode, 2)
        self.assertNotIn(marker.name, usage.stdout + usage.stderr)

    def test_offline_example_with_network_and_child_processes_blocked(self):
        guard = '''
import runpy
import sys
def block(event, args):
    if event.startswith(("socket.", "subprocess.", "os.exec", "os.spawn", "os.posix_spawn", "os.system")):
        raise AssertionError("Offline-Prüfung hat einen externen Aufruf versucht")
sys.addaudithook(block)
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
'''
        result = subprocess.run([sys.executable, "-B", "-c", guard, str(TOOL), str(EXAMPLE)],
                                cwd=self.directory, capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(json.loads(result.stdout)["ergebnis"], "OFFEN")
        self.assertEqual(result.stderr, "")
