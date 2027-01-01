import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


PLUGIN = Path(__file__).resolve().parents[1]
TOOL = PLUGIN / "tools/gespraechstraining.py"
FIXTURES = PLUGIN / "fixtures/gespraechstraining"
FILES = ("lernset", "pruefsatz", "vorher", "nachher")


class ConversationTrainingTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cwd = Path(tmp.name)
        self.paths = {key: self.cwd / f"{key}.json" for key in FILES}
        for key, path in self.paths.items():
            path.write_bytes((FIXTURES / f"{key}.json").read_bytes())

    def call(self, *args):
        return subprocess.run([sys.executable, "-B", TOOL, *args], cwd=self.cwd, capture_output=True, text=True,
                              encoding="utf-8", timeout=10)

    def checked(self, *args):
        result = self.call(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def rejected(self, message, *args):
        result = self.call(*args)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn(message, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(result.stdout, "")

    def read(self, key):
        return json.loads(self.paths[key].read_text(encoding="utf-8"))

    def save(self, key, data):
        self.paths[key].write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    def compare_args(self):
        return ("vergleichen", *(self.paths[key] for key in FILES))

    def prepare_args(self, transcript):
        return ("vorbereiten", transcript, "--ursprung", "neu-a", "--herkunft", "synthetisch", "--freigegeben", "--datenminimiert")

    def test_plain_speaker_lines_to_reviewed_exercise(self):
        sighting_path = self.cwd / "sichtung.json"
        result = self.call(*self.prepare_args(FIXTURES / "sprecherzeilen.txt"), "--ausgabe", sighting_path)
        self.assertEqual(result.returncode, 0, result.stderr)
        dialog = json.loads(sighting_path.read_bytes())["gespraeche"]["neu-a"]
        self.assertEqual([t["rolle"] for t in dialog["zuege"]], ["team", "anruf", "team"])
        self.assertEqual(dialog["zuege"][1]["zeilen"], [2, 2])
        self.assertEqual(list(dialog["sichtung"]), ["z2-z3"])
        self.assertIn("Welcher alte und neue Wert", dialog["sichtung"]["z2-z3"]["musterfragen"]["korrektur"])
        self.assertFalse(dialog["markierungen"])
        self.rejected("mit markieren", "ableiten", sighting_path)
        observe = ("markieren", sighting_path, "z2-z3", "--beobachtung", "Zug 3 bestätigt den alten Tag.",
                   "--abnahme", "Bestätigt Donnerstag und übernimmt ihn in den Auftrag.", "--ausgangslage", "Dienstag ist vorgemerkt.")
        selected = self.cwd / "neu.json"
        result = self.call(*observe, "--ausgabe", selected)
        self.assertEqual(result.returncode, 0, result.stderr)
        item, = self.checked("ableiten", selected)["einheiten"]
        self.assertEqual(item["beleg"]["anlass_zeilen"], [2, 2])
        self.assertEqual(item["beleg"]["antwort_zeilen"], [3, 3])
        self.assertEqual(item["teamuebung"]["ausgangslage"], item["entwicklungsfall"]["ausgangslage"])

    def test_custom_speakers_multiline_text_and_no_hint(self):
        source = self.cwd / "roh.txt"
        source.write_text("\ufeffS1: Wann öffnet\n  die Rezeption?\nS2: Um acht Uhr.\n", encoding="utf-8")
        args = self.prepare_args(source)
        self.rejected("Zeile 1", *args)
        args += ("--sprecher", "S1=anruf", "--sprecher", "S2=team")
        dialog = self.checked(*args)["gespraeche"]["neu-a"]
        self.assertEqual(dialog["zuege"][0], {"id": "z1", "rolle": "anruf", "text": "Wann öffnet die Rezeption?", "zeilen": [1, 2]})
        self.assertEqual(dialog["sichtung"]["z1-z2"]["musterfragen"], {})
        self.assertIn("Anliegen", dialog["sichtung"]["z1-z2"]["fachfrage"])
        result = self.call(*args, "--ausgabe", self.cwd / "sichtung.json")
        self.assertEqual(result.returncode, 0, result.stderr)
        mark_args = ("markieren", self.cwd / "sichtung.json", "z1-z2", "--beobachtung", "Nennt acht Uhr.", "--abnahme", "Die Uhrzeit stimmt mit dem Plan überein.")
        self.rejected("--muster", *mark_args)
        data = self.checked(*mark_args, "--muster", "eigenes", "--uebungsauftrag", "Prüft die Öffnungszeit.", "--modul", "Firmenwissen", "--vorschlag", "Aktuellen Zeitplan abfragen.")
        self.assertEqual(data["gespraeche"]["neu-a"]["markierungen"]["z1-z2"]["muster"], "eigenes")

    def test_hint_phrases_accept_whitespace_and_preserve_source_text(self):
        source = self.cwd / "abstaende.txt"
        cases = [("Eine andere  Frage.", "nebenfrage"), ("Ich\u00a0meinte morgen.", "korrektur"),
                 ("Schon\tbestellt?", "werkzeugstatus")]
        source.write_text("".join(f"Anruf: {text}\nTeam: Gern.\n" for text, _ in cases), encoding="utf-8")
        dialog = self.checked(*self.prepare_args(source))["gespraeche"]["neu-a"]
        for i, (text, pattern) in enumerate(cases):
            with self.subTest(text=text):
                self.assertEqual(dialog["zuege"][2 * i]["text"], text)
                pair = dialog["sichtung"][f"z{2 * i + 1}-z{2 * i + 2}"]
                self.assertEqual(list(pair["musterfragen"]), [pattern])

    def test_plain_input_needs_both_explicit_confirmations(self):
        args = list(self.prepare_args(FIXTURES / "sprecherzeilen.txt"))
        for flag in ("--freigegeben", "--datenminimiert"):
            with self.subTest(flag=flag):
                self.rejected(flag, *(a for a in args if a != flag))

    def test_exercises_are_reproducible_and_grounded_in_selected_turns(self):
        args = ("ableiten", self.paths["lernset"])
        report = self.checked(*args)
        self.assertEqual(report, self.checked(*args))
        self.assertEqual(report["herkunft"], "synthetisch")
        correction, timeout = report["einheiten"]
        dialog = self.read("lernset")["gespraeche"]["werkstatt-termin"]
        self.assertEqual(correction["teamuebung"]["rollensatz"], dialog["zuege"][1]["text"])
        self.assertEqual(correction["beleg"]["antwort"], "z3")
        self.assertEqual(correction["entwicklungsfall"]["erwartetes_verhalten"], correction["teamuebung"]["beobachtbare_abnahme"])
        self.assertIn("Donnerstag", correction["entwicklungsfall"]["erwartetes_verhalten"])
        self.assertEqual(timeout["agentenaenderung"]["modul"], "Werkzeugablauf")
        self.assertEqual(timeout["entwicklungsfall"]["vorgabe"], timeout["teamuebung"]["rollensatz"])
        self.assertNotIn(dialog["zuege"][0]["text"], json.dumps(report, ensure_ascii=False))

    def test_consent_and_turn_references_are_required(self):
        learn = self.read("lernset")
        args = ("ableiten", self.paths["lernset"])
        for key in ("datenminimiert", "lokale_lernwerkstatt"):
            with self.subTest(key=key):
                learn["freigabe"][key] = "true"
                self.save("lernset", learn)
                self.rejected(key, *args)
                learn["freigabe"][key] = True
        mark = learn["gespraeche"]["werkstatt-termin"]["markierungen"]["terminberichtigen"]
        for reply in ("z1", "z2", "unbekannt"):
            with self.subTest(reply=reply):
                mark["antwort"] = reply
                self.save("lernset", learn)
                self.rejected("Anlass und Antwort", *args)

    def test_custom_coaching_topic(self):
        learn = self.read("lernset")
        mark = learn["gespraeche"]["werkstatt-termin"]["markierungen"]["terminberichtigen"]
        mark.update(muster="eigenes", uebungsauftrag="Nenne den geänderten Tag.", modul="Terminregel",
                    vorschlag="Wiederhole den korrigierten Wochentag.")
        self.save("lernset", learn)
        item = self.checked("ableiten", self.paths["lernset"])["einheiten"][0]
        self.assertEqual(item["teamuebung"]["auftrag"], mark["uebungsauftrag"])
        self.assertEqual(item["agentenaenderung"], {"modul": "Terminregel", "vorschlag": mark["vorschlag"]})

    def test_fixed_suite_reports_offsetting_changes_and_audio(self):
        report = self.checked(*self.compare_args())
        self.assertEqual(report["anzahl_faelle"], 2)
        self.assertEqual(report["bestanden"], {"vorher": 1, "nachher": 1})
        self.assertEqual(report["regressionen"], [{"fall": "materialprobe", "kriterium": "status"}])
        self.assertEqual(report["verbesserungen"], [{"fall": "abholung", "kriterium": "neuer-ort"}])
        self.assertIn("Statusabfrage", report["faelle"]["materialprobe"]["kriterien"]["status"]["nachher"]["beleg"])
        audio = report["audio"]
        self.assertEqual(audio["vorher"]["stand"], "synthetische Beispielwerte")
        self.assertEqual(audio["vorher"]["erstes_audio"], {"n": 2, "p95_ms": 720})
        self.assertEqual(audio["nachher"]["unterbrechung"]["abbruch_p95_ms"], 160)
        self.assertEqual(audio["differenz_nachher_minus_vorher"], {
            "erstes_audio_p95_ms": -100, "abbruch_p95_ms": -80, "unterbrechung_prozentpunkte": 0})

    def test_holdout_requires_separate_origin_distinct_prompt_and_frozen_cases(self):
        suite = self.read("pruefsatz")
        case = suite["faelle"]["abholung"]
        case["ursprung"] = "ROLlenspiel-termin-A"
        self.save("pruefsatz", suite)
        self.rejected("Überschneidung", *self.compare_args())
        case["ursprung"] = "anderer-ursprung"
        case["vorgabe"] = "Moment! ICH meinte Donnerstag statt Dienstag?"
        self.save("pruefsatz", suite)
        self.rejected("Überschneidung", *self.compare_args())
        case["vorgabe"] = "Neuer geprüfter Dialog"
        self.save("pruefsatz", suite)
        self.rejected("Prüfsumme", *self.compare_args())
        suite["vor_abstimmung_fixiert"] = False
        self.save("pruefsatz", suite)
        self.rejected("vor der Abstimmung", *self.compare_args())

    def test_both_runs_use_same_conditions_complete_criteria_and_evidence(self):
        fresh = self.read("nachher")
        for field, value, message in (("version", "werkstatt-a", "verschiedene Versionskennungen"),
                                      ("aufbau", "anderer-kanal", "Versuchsaufbau"),
                                      ("herkunft", "protokolliert", "Belegart")):
            with self.subTest(field=field):
                self.save("nachher", {**fresh, field: value})
                self.rejected(message, *self.compare_args())
        fresh["faelle"]["abholung"]["kriterien"]["neuer-ort"]["beleg"] = " "
        self.save("nachher", fresh)
        self.rejected("beleg benötigt Text", *self.compare_args())
        del fresh["faelle"]["abholung"]["kriterien"]["neuer-ort"]
        self.save("nachher", fresh)
        self.rejected("fehlend: neuer-ort", *self.compare_args())
        del fresh["faelle"]["abholung"]
        self.save("nachher", fresh)
        self.rejected("fehlend: abholung", *self.compare_args())

    def test_incomplete_or_incomparable_audio_does_not_become_a_pass(self):
        new = self.read("nachher")
        audio = new["faelle"]["abholung"].pop("audio")
        self.save("nachher", new)
        report = self.checked(*self.compare_args())["audio"]
        self.assertEqual(report["nachher"]["stand"], "keine Audioprüfung")
        self.assertIsNone(report["nachher"]["erstes_audio"]["p95_ms"])
        self.assertIsNone(report["nachher"]["unterbrechung"]["erfolg_prozent"])
        self.assertTrue(all(v is None for v in report["differenz_nachher_minus_vorher"].values()))
        self.assertTrue(all(v["nachher"] is None for v in report["zielpruefung"].values()))
        audio["erstes_audio_ms"].pop("auskunft")
        audio["hoerurteil"]["erfuellt"] = False
        audio["unterbrechungen"]["torwechsel"] = {"gestoppt": False}
        new["faelle"]["abholung"]["audio"] = audio
        self.save("nachher", new)
        report = self.checked(*self.compare_args())
        self.assertIn({"unterbrechung": "abholung/torwechsel"}, report["regressionen"])
        self.assertIn({"hoerkriterium": "abholung"}, report["regressionen"])
        self.assertIn({"audioziel": "unterbrechung_min_prozent"}, report["regressionen"])
        stop = report["audio"]["nachher"]["unterbrechung"]
        self.assertEqual(stop, {"versuche": 1, "gestoppt": 0, "abbruch_p95_ms": None, "erfolg_prozent": 0})
        self.assertIsNone(report["audio"]["differenz_nachher_minus_vorher"]["erstes_audio_p95_ms"])
        self.assertIsNone(report["audio"]["zielpruefung"]["erstes_audio_p95_max_ms"]["nachher"])

    def test_invalid_measurements_and_unplanned_events_are_rejected(self):
        new = self.read("nachher")
        audio = new["faelle"]["abholung"]["audio"]
        for value in (-1, True, "100"):
            with self.subTest(value=value):
                audio["erstes_audio_ms"]["auskunft"] = value
                self.save("nachher", new)
                self.rejected("Millisekunden", *self.compare_args())
        audio["erstes_audio_ms"] = {"erfunden": 11}
        self.save("nachher", new)
        self.rejected("fehlt im Audioplan", *self.compare_args())
        audio["erstes_audio_ms"] = {}
        audio["unterbrechungen"]["torwechsel"] = {"gestoppt": False, "abbruch_ms": 0}
        self.save("nachher", new)
        self.rejected("keine Abbruchzeit", *self.compare_args())

    def test_nearest_rank_with_twenty_observations(self):
        suite = self.read("pruefsatz")
        events = [f"wechsel-{i}" for i in range(1, 21)]
        suite["faelle"]["abholung"]["audioplan"]["antworten"] = events
        self.save("pruefsatz", suite)
        template = self.checked("vorlage", self.paths["pruefsatz"], "--version", "A", "--aufbau", "Lab1")
        for stage in ("vorher", "nachher"):
            data = self.read(stage)
            data["pruefsatz_sha256"] = template["pruefsatz_sha256"]
            times = dict(zip(events, range(1, 21)))
            times[events[-1]] = 9999
            data["faelle"]["abholung"]["audio"]["erstes_audio_ms"] = times
            self.save(stage, data)
        self.assertEqual(self.checked(*self.compare_args())["audio"]["vorher"]["erstes_audio"], {"n": 20, "p95_ms": 19})

    def test_template_and_exclusive_file_output(self):
        dest = self.cwd / "protokoll.json"
        args = ("vorlage", self.paths["pruefsatz"], "--version", "Werkstatt Test", "--aufbau", "Basis",
                "--ausgabe", dest)
        result = self.call(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "")
        saved = dest.read_bytes()
        template = json.loads(saved)
        self.assertFalse(template["freigabe"]["lokale_lernwerkstatt"])
        self.assertIsNone(template["faelle"]["abholung"]["kriterien"]["neuer-ort"]["erfuellt"])
        self.assertEqual(template["pruefsatz_sha256"], self.read("vorher")["pruefsatz_sha256"])
        if os.name == "posix":
            self.assertEqual(dest.stat().st_mode & 0o077, 0)
        self.rejected("existiert bereits", *args)
        self.assertEqual(dest.read_bytes(), saved)

    def test_duplicate_fields_and_malformed_json_give_actionable_errors(self):
        self.paths["lernset"].write_text('{"freigabe": false, "freigabe": true}', encoding="utf-8")
        self.rejected("Doppeltes JSON-Feld freigabe", "ableiten", self.paths["lernset"])
        self.paths["lernset"].write_text('{\n  "freigabe": ', encoding="utf-8")
        self.rejected("Zeile 2", "ableiten", self.paths["lernset"])


if __name__ == "__main__":
    unittest.main()
