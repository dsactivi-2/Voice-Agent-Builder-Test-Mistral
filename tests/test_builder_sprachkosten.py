import json
from decimal import Decimal
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


PLUGIN = Path(__file__).resolve().parents[1]
TOOL = PLUGIN / "tools/sprachkosten.py"
FIXTURE = PLUGIN / "fixtures/sprachkosten/vergleich.json"
DELETE = object()


class VoiceCosts(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.input = self.folder / "vergleich.json"

    def fixture(self):
        return json.loads(FIXTURE.read_text(encoding="utf-8"))

    def run_tool(self, path):
        return subprocess.run([sys.executable, "-I", "-S", "-B", TOOL, path],
                              cwd=self.folder, capture_output=True, text=True)

    def with_data(self, data):
        self.input.write_text(json.dumps(data), encoding="utf-8")
        return self.run_tool(self.input)

    def report(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def rejected(self, result, explanation):
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn(explanation, result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def check_bad_cases(self, cases):
        for path, value, message in cases:
            with self.subTest(path=path, value=value):
                data = self.fixture()
                *parents, key = path.split(".")
                row = data
                for parent in parents:
                    row = row[parent]
                if value is DELETE:
                    del row[key]
                else:
                    row[key] = value
                self.rejected(self.with_data(data), message)

    def test_fixture_compares_both_denominators_with_phone_and_component_costs(self):
        report = self.report(self.run_tool(FIXTURE))
        self.assertEqual(report["herkunft"], "synthetisch")
        self.assertEqual(report["waehrung"], "EUR")
        native, cascade = (report["varianten"][key] for key in ("realtime", "kaskade"))
        self.assertEqual((native["versuche"], native["erfolge"]), (4, 4))
        self.assertEqual((cascade["versuche"], cascade["erfolge"]), (4, 2))
        self.assertEqual(native["stufenkosten"], {"telefonie": "0.200", "realtime": "0.168"})
        self.assertEqual(cascade["stufenkosten"], {"telefonie": "0.250", "stt": "0.048",
                                                  "llm": "0.024", "tts": "0.024"})
        for row, expected in [(native, ("0.368", "0.092", "0.092")), (cascade, ("0.346", "0.0865", "0.173"))]:
            self.assertEqual((row["gesamt"], row["je_versuch"], row["je_erfolg"]), expected)
            self.assertEqual(sum(Decimal(p["kosten"]) for p in row["positionen"].values()), Decimal(row["gesamt"]))
        self.assertEqual(report["differenz_kaskade_minus_realtime"],
                         {"gesamt": "-0.022", "je_versuch": "-0.0055", "je_erfolg": "0.081"})
        self.assertEqual(cascade["quelle"], self.fixture()["varianten"]["kaskade"]["quelle"])
        self.assertEqual(report["tarife"]["leitung"]["stand"], "2025-02-10")

    def test_fixture_runs_with_network_and_child_processes_blocked(self):
        guard = """
import runpy
import sys
def guard(event, args):
    if event.startswith(("socket.", "subprocess.", "os.exec", "os.spawn", "os.posix_spawn", "os.system")):
        raise RuntimeError(event)
sys.addaudithook(guard)
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
"""
        result = subprocess.run([sys.executable, "-I", "-S", "-B", "-c", guard, TOOL, FIXTURE],
                                env={}, cwd=self.folder, capture_output=True, text=True)
        self.assertEqual(self.report(result)["varianten"]["realtime"]["gesamt"], "0.368")

    def test_custom_unit_and_price_keep_numeric_json_precision(self):
        data = self.fixture()
        data["waehrung"] = "CHF"
        for rate in data["tarife"].values():
            rate["waehrung"] = "CHF"
        price = "0.12345678901234567891"
        data["tarife"]["leitung"].update(einheit="Abrechnungsimpuls", preis=price, pro="2.5")
        for name, quantity in [("realtime", "2.5"), ("kaskade", 5)]:
            data["varianten"][name]["verbrauch"]["leitung"] = {"menge": quantity, "einheit": "Abrechnungsimpuls"}
        raw = json.dumps(data).replace(json.dumps(price), price)
        self.input.write_text(raw, encoding="utf-8")
        report = self.report(self.run_tool(self.input))
        self.assertEqual(report["tarife"]["leitung"]["preis"], price)
        self.assertEqual(Decimal(report["varianten"]["realtime"]["stufenkosten"]["telefonie"]), Decimal(price))
        self.assertEqual(Decimal(report["varianten"]["kaskade"]["stufenkosten"]["telefonie"]), Decimal(price) * 2)

    def test_zero_successes_keep_costs_and_leave_per_success_undefined(self):
        data = self.fixture()
        for name in ("realtime", "kaskade"):
            data["varianten"][name]["erfolge"] = 0
            report = self.report(self.with_data(data))
            row = report["varianten"][name]
            self.assertIsNone(row["je_erfolg"])
            self.assertIn("Erfolgskriterium", row["hinweis"])
            self.assertGreater(Decimal(row["je_versuch"]), 0)
            self.assertIsNone(report["differenz_kaskade_minus_realtime"]["je_erfolg"])
            self.assertEqual(report["differenz_kaskade_minus_realtime"]["gesamt"], "-0.022")

    def test_zero_price_and_quantity_are_valid_with_explicit_measurements(self):
        data = self.fixture()
        data["varianten"]["kaskade"]["verbrauch"]["leitung"]["menge"] = 0
        data["tarife"]["transkription"]["preis"] = "0.00"
        data["tarife"]["anschluss"] = {**data["tarife"]["leitung"], "stufe": "weitere",
                                      "einheit": "Anschluss", "preis": "0.01"}
        data["varianten"]["kaskade"]["verbrauch"]["anschluss"] = {"menge": 2, "einheit": "Anschluss"}
        costs = self.report(self.with_data(data))["varianten"]["kaskade"]["stufenkosten"]
        self.assertEqual([Decimal(costs[key]) for key in ("telefonie", "stt", "weitere")],
                         [Decimal(0), Decimal(0), Decimal("0.02")])

    def test_mismatched_currency_units_architecture_and_cohort(self):
        self.check_bad_cases([
            ("waehrung", "Euro", "Währungscode"),
            ("tarife.text-ein.waehrung", "USD", "Vergleichswährung EUR"),
            ("varianten.kaskade.verbrauch.leitung.einheit", "Sekunde", "Tarifeinheit Minute"),
            ("tarife.transkription.stufe", "realtime", "unpassenden Stufe"),
            ("varianten.kaskade.kohorte", "anderer-versuchsaufbau", "dieselbe Kohorte"),
            ("varianten.kaskade.versuche", 3, "dieselbe Anzahl Versuche"),
        ])

    def test_missing_rates_measurements_and_provenance(self):
        self.check_bad_cases([
            ("varianten.realtime.verbrauch.leitung", DELETE, "Kostenstufen: telefonie"),
            ("varianten.kaskade.verbrauch.transkription", DELETE, "Kostenstufen: stt"),
            ("varianten.realtime.verbrauch.audio-aus", DELETE, "Tarife ohne Verbrauchsangabe: audio-aus"),
            ("tarife.audio-aus", DELETE, "fehlt ein Tarif"),
            ("tarife.leitung.stand", DELETE, "stand"),
            ("tarife.leitung.stand", "2025-02-29", "JJJJ-MM-TT"),
            ("tarife.leitung.quelle", " ", "tarife.leitung.quelle"),
            ("varianten.kaskade.quelle", DELETE, "quelle"),
            ("varianten.realtime.stand", "20250211", "JJJJ-MM-TT"),
            ("varianten.kaskade.verbrauch.leitung.menge", DELETE, "menge"),
            ("erfolgskriterium", "", "erfolgskriterium"),
        ])

    def test_invalid_amounts_counts_and_divisors(self):
        self.check_bad_cases([
            ("tarife.leitung.preis", "-0.1", "tarife.leitung.preis"),
            ("tarife.leitung.pro", -1, "tarife.leitung.pro"),
            ("tarife.leitung.pro", 0, "größer als null"),
            ("tarife.leitung.preis", True, "tarife.leitung.preis"),
            ("varianten.realtime.verbrauch.leitung.menge", -8, "leitung.menge"),
            ("varianten.realtime.verbrauch.leitung.menge", None, "leitung.menge"),
            ("varianten.realtime.verbrauch.leitung.menge", "1,25", "leitung.menge"),
            ("varianten.kaskade.versuche", 0, "mindestens einen Versuch"),
            ("varianten.kaskade.erfolge", -1, "kaskade.erfolge"),
            ("varianten.kaskade.erfolge", True, "kaskade.erfolge"),
            ("varianten.kaskade.erfolge", 1.5, "ganze Zahl"),
            ("varianten.kaskade.erfolge", 5, "höchstens so viele Erfolge"),
        ])

    def test_malformed_json_duplicate_fields_and_nonfinite_number_fail_cleanly(self):
        self.rejected(self.run_tool(self.input), self.input.name)
        for raw, message in [('{"x": 1, "x": 2}', "Doppeltes JSON-Feld x"),
                             ('{\n  "herkunft":', "Zeile 2"),
                             ('{"preis": NaN}', "Ungültige JSON-Zahl"),
                             ('{"preis": Infinity}', "Ungültige JSON-Zahl"),
                             ("[" * 2000, "Sprachkosten:")]:
            with self.subTest(message=message):
                self.input.write_text(raw, encoding="utf-8")
                self.rejected(self.run_tool(self.input), message)


if __name__ == "__main__":
    unittest.main()
