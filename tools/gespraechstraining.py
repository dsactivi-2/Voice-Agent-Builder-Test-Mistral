"""Teamübungen ableiten und protokollierte Agentenläufe lokal vergleichen."""

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
import unicodedata
from pathlib import Path


PATTERNS = {
    "korrektur": (
        "Spiele die laufende Vereinbarung durch. Lass dein Gegenüber einen Wert korrigieren. "
        "Bestätige den neuen Stand in eigenen Worten.",
        "Dialogzustand", "Bei einer Korrektur den alten Wert ersetzen und den neuen Stand vor der Aktion bestätigen.",
    ),
    "nebenfrage": (
        "Unterbrich die Bearbeitung mit einer Nebenfrage. Antworte kurz und greife danach die offene Aufgabe wieder auf.",
        "Gesprächsführung", "Das offene Anliegen über eine Zwischenfrage hinweg merken und gezielt wieder aufnehmen.",
    ),
    "uebergabe": (
        "Spielt eine Frage außerhalb der eigenen Zuständigkeit. Kläre mit der anrufenden Person, wer wie übernimmt.",
        "Übergabe", "Bei einer Wissens- oder Zuständigkeitsgrenze eine erreichbare Übergabe beschreiben und abstimmen.",
    ),
    "werkzeugstatus": (
        "Simuliert eine ausbleibende Bestätigung. Klärt den Status des ersten Vorgangs, bevor ihr über den nächsten Schritt entscheidet.",
        "Werkzeugablauf", "Nach einer ausbleibenden Bestätigung den Status desselben Vorgangs ermitteln.",
    ),
}
AUDIO_TARGETS = ("erstes_audio_p95_max_ms", "abbruch_p95_max_ms", "unterbrechung_min_prozent")
SPEAKERS = {
    "anruf": ("anruf", "anrufer", "anruferin", "anrufende", "anrufende person", "kunde", "kundin", "caller", "customer", "user"),
    "team": ("team", "service", "mitarbeiter", "mitarbeiterin", "mitarbeitende", "berater", "beraterin", "kundenservice"),
    "agent": ("agent", "agentin", "sprachagent", "voice-agent", "assistent", "assistentin", "assistant", "bot"),
}
REVIEW_QUESTIONS = {
    "korrektur": (r"\b(ich meinte|ich korrigiere|statt|besser gesagt)\b",
                  "Welcher alte und neue Wert stehen im Anruf? Welchen Wert verwendet die Antwort?"),
    "werkzeugstatus": (r"\b(bestätigung|schon bestellt|bereits bestellt|timeout|doppelt)\b",
                       "Was ist über den ersten Vorgang belegt? Welche Prüfung oder Aktion nennt die Antwort?"),
    "uebergabe": (r"\b(verbinden|weiterleiten|zuständig|menschlichen|übernehmen)\b",
                  "Wer könnte übernehmen und welchen nächsten Schritt vereinbart die Antwort mit der Person?"),
    "nebenfrage": (r"\b(nebenbei|übrigens|zwischenfrage|andere frage)\b",
                   "Welches Anliegen war offen? Wo greift der weitere Verlauf es nach der Nebenfrage wieder auf?"),
}


def mapping(value, where, *, nonempty=False):
    if not isinstance(value, dict) or (nonempty and not value):
        raise ValueError(f"{where} benötigt ein{' gefülltes' if nonempty else ''} JSON-Objekt.")
    return value


def label(value, where):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{where} benötigt Text.")
    return value.strip()


def identifier(value, where):
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*", value):
        raise ValueError(f"{where} benötigt eine Kennung aus Buchstaben, Ziffern, Punkt, Minus oder Unterstrich.")
    return value


def indexed(value, where):
    rows = mapping(value, where, nonempty=True)
    for key in rows:
        identifier(key, where)
    return rows


def exactly(actual, expected, where):
    if set(actual) != set(expected):
        missing = ", ".join(sorted(set(expected) - set(actual))) or "keine"
        extra = ", ".join(sorted(set(actual) - set(expected))) or "keine"
        raise ValueError(f"{where} weicht vom Prüfsatz ab (fehlend: {missing}, zusätzlich: {extra}).")


def authorized(data, where):
    consent = mapping(data.get("freigabe"), f"{where}.freigabe")
    for key in ("lokale_lernwerkstatt", "datenminimiert"):
        if consent.get(key) is not True:
            raise ValueError(f"{where}.freigabe.{key} braucht eine ausdrückliche Bestätigung (true).")


def provenance(data, where, choices):
    value = data.get("herkunft")
    if value not in choices:
        raise ValueError(f"{where}.herkunft muss einen dieser Werte haben: {', '.join(choices)}.")
    return value


def normalized(text):
    return " ".join(re.findall(r"\w+", unicodedata.normalize("NFKC", text).casefold()))


def prepare_transcript(args):
    origin = identifier(args.ursprung, "Ursprung")
    dialog_id = identifier(args.gespraech or origin, "Gesprächskennung")
    speakers = {name: role for role, aliases in SPEAKERS.items() for name in aliases}
    for pair in args.sprecher:
        name, separator, role = pair.partition("=")
        name = name.strip().casefold()
        if not separator or not name or role not in SPEAKERS:
            raise ValueError("--sprecher erwartet KÜRZEL=anruf, KÜRZEL=team oder KÜRZEL=agent.")
        speakers[name] = role
    if not args.transkript.is_file():
        raise ValueError(f"Lokale Transkriptdatei fehlt: {args.transkript}")
    turns = []
    for number, line in enumerate(args.transkript.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not line.strip():
            continue
        speaker, colon, speech = line.strip().partition(":")
        role = speakers.get(speaker.strip().casefold()) if colon else None
        if role:
            turns.append({"id": f"z{len(turns) + 1}", "rolle": role, "text": speech.strip(), "zeilen": [number, number]})
        elif turns and (not colon or line[0].isspace() or (speaker[-1:].isdigit() and speech[:1].isdigit())):
            turns[-1]["text"] = (turns[-1]["text"] + " " + line.strip()).strip()
            turns[-1]["zeilen"][1] = number
        else:
            raise ValueError(f"Zeile {number}: Sprecherrolle vor dem Doppelpunkt angeben, bei eigenen Kürzeln --sprecher verwenden.")
    dialogue_turns(turns, dialog_id)
    proposals, pending = {}, []
    for turn in turns:
        if turn["rolle"] == "anruf":
            pending.append(turn)
            continue
        for caller in pending:
            pair_id = f"{caller['id']}-{turn['id']}"
            hint_text = " ".join(caller["text"].split())
            hints = {name: question for name, (signal, question) in REVIEW_QUESTIONS.items()
                     if re.search(signal, hint_text, flags=re.IGNORECASE)}
            proposals[pair_id] = {"anlass": caller["id"], "antwort": turn["id"],
                                  "musterfragen": hints, "fachfrage": "Was war das Anliegen, was tut die Antwort und woran erkennt ihr einen gelungenen Verlauf?"}
        pending.clear()
    return {"herkunft": args.herkunft, "freigabe": {"lokale_lernwerkstatt": args.freigegeben, "datenminimiert": args.datenminimiert},
            "gespraeche": {dialog_id: {"ursprung": origin, "zuege": turns, "sichtung": proposals, "markierungen": {}}}}


def mark_pair(data, args):
    authorized(data, "Sichtung")
    provenance(data, "Sichtung", ("synthetisch", "praxis"))
    dialogs = indexed(data.get("gespraeche"), "Sichtung.gespraeche")
    dialog_id = args.gespraech or (next(iter(dialogs)) if len(dialogs) == 1 else None)
    if dialog_id not in dialogs:
        raise ValueError("Bei mehreren Gesprächen eine vorhandene Kennung mit --gespraech wählen.")
    dialog = mapping(dialogs[dialog_id], dialog_id)
    pairs = mapping(dialog.get("sichtung"), f"{dialog_id}.sichtung")
    if args.paar not in pairs:
        raise ValueError(f"Paar {args.paar} fehlt unter {dialog_id}.sichtung.")
    pair = mapping(pairs[args.paar], f"{dialog_id}.sichtung.{args.paar}")
    hints = mapping(pair.get("musterfragen"), f"{args.paar}.musterfragen")
    pattern = args.muster or (next(iter(hints)) if len(hints) == 1 else None)
    if pattern not in (*PATTERNS, "eigenes"):
        raise ValueError("Für dieses Zugpaar das fachlich passende --muster wählen.")
    mark = {"muster": pattern, "anlass": pair.get("anlass"), "antwort": pair.get("antwort"),
            "beobachtung": args.beobachtung, "abnahme": args.abnahme}
    for field in ("rollensatz", "ausgangslage", "uebungsauftrag", "modul", "vorschlag"):
        if getattr(args, field) is not None:
            mark[field] = getattr(args, field)
    mapping(dialog.get("markierungen"), f"{dialog_id}.markierungen")[args.paar] = mark
    learning_material({**data, "gespraeche": {dialog_id: dialog}})
    return data


def dialogue_turns(value, where):
    if not isinstance(value, list) or not value:
        raise ValueError(f"{where}.zuege benötigt eine geordnete Liste von Gesprächszügen.")
    turns = {}
    for pos, raw in enumerate(value):
        turn = mapping(raw, f"{where}.zuege[{pos}]")
        key = identifier(turn.get("id"), f"{where}.zuege[{pos}].id")
        if key in turns or turn.get("rolle") not in ("anruf", "team", "agent"):
            raise ValueError(f"{where}, Zug {key}: Eindeutige ID und Rolle anruf, team oder agent angeben.")
        lines = turn.get("zeilen")
        if "zeilen" in turn and (not isinstance(lines, list) or len(lines) != 2
                                 or not all(type(n) is int and n > 0 for n in lines) or lines[1] < lines[0]):
            raise ValueError(f"{where}, Zug {key}: zeilen benötigt die erste und letzte Quellzeile.")
        turns[key] = (pos, turn["rolle"], label(turn.get("text"), f"{where}, Zug {key}.text"))
    return turns


def learning_material(data):
    authorized(data, "Lernset")
    source = provenance(data, "Lernset", ("synthetisch", "praxis"))
    units, origins, cues = [], set(), set()
    for dialog_id, raw in indexed(data.get("gespraeche"), "Lernset.gespraeche").items():
        dialog = mapping(raw, dialog_id)
        origins.add(identifier(dialog.get("ursprung"), f"{dialog_id}.ursprung").casefold())
        turns = dialogue_turns(dialog.get("zuege"), dialog_id)
        cues.update(normalized(text) for _, role, text in turns.values() if role == "anruf")
        if "sichtung" in dialog and not dialog.get("markierungen"):
            raise ValueError(f"{dialog_id}: Wähle mit markieren ein belegtes Zugpaar aus der Sichtung.")
        for mark_id, raw_mark in indexed(dialog.get("markierungen"), f"{dialog_id}.markierungen").items():
            case_id = f"{dialog_id}/{mark_id}"
            mark = mapping(raw_mark, case_id)
            trigger = identifier(mark.get("anlass"), f"{case_id}.anlass")
            reply = identifier(mark.get("antwort"), f"{case_id}.antwort")
            if (trigger not in turns or reply not in turns or turns[trigger][1] != "anruf"
                    or turns[reply][1] == "anruf" or turns[trigger][0] >= turns[reply][0]):
                raise ValueError(f"{case_id}: Anlass und Antwort müssen auf einen Anruferzug und eine spätere Antwort verweisen.")
            pattern = label(mark.get("muster"), f"{case_id}.muster")
            if pattern == "eigenes":
                drill, module, change = (label(mark.get(k), f"{case_id}.{k}") for k in ("uebungsauftrag", "modul", "vorschlag"))
            elif pattern in PATTERNS:
                drill, module, change = PATTERNS[pattern]
            else:
                raise ValueError(f"{case_id}.muster: Wähle {', '.join(PATTERNS)} oder eigenes.")
            cue = label(mark.get("rollensatz", turns[trigger][2]), f"{case_id}.rollensatz")
            cues.add(normalized(cue))
            criterion = label(mark.get("abnahme"), f"{case_id}.abnahme")
            observation = label(mark.get("beobachtung"), f"{case_id}.beobachtung")
            evidence = {"gespraech": dialog_id, "anlass": trigger, "antwort": reply, "beobachtung": observation}
            for field, turn_id in (("anlass", trigger), ("antwort", reply)):
                turn = dialog["zuege"][turns[turn_id][0]]
                if "zeilen" in turn:
                    evidence[field + "_zeilen"] = turn["zeilen"]
            context = {"ausgangslage": label(mark["ausgangslage"], f"{case_id}.ausgangslage")} if "ausgangslage" in mark else {}
            units.append({"id": case_id, "beleg": evidence,
                          "teamuebung": {**context, "rollensatz": cue, "auftrag": drill, "beobachtbare_abnahme": criterion,
                                        "nachbesprechung": "Zitiert den Zug, der das Kriterium erfüllt oder offenlässt. Tauscht die Rollen und spielt die Stelle erneut."},
                          "agentenaenderung": {"vorschlag": change, "modul": module},
                          "entwicklungsfall": {**context, "vorgabe": cue, "erwartetes_verhalten": criterion}})
    return {"herkunft": source, "einheiten": units}, origins, cues


def audio_plan(case, where):
    plan = mapping(case.get("audioplan", {}), f"{where}.audioplan")
    if set(plan) - {"antworten", "unterbrechungen", "hoerkriterium"}:
        raise ValueError(f"{where}.audioplan enthält ein unbekanntes Feld.")
    events = {}
    for field in ("antworten", "unterbrechungen"):
        entries = plan.get(field, [])
        if not isinstance(entries, list):
            raise ValueError(f"{where}.audioplan.{field} benötigt eine Liste von Ereigniskennungen.")
        keys = [identifier(k, f"{where}.audioplan.{field}") for k in entries]
        if len(set(keys)) != len(keys):
            raise ValueError(f"{where}.audioplan.{field} enthält doppelte Ereignisse.")
        events[field] = keys
    if "hoerkriterium" in plan:
        events["hoerkriterium"] = label(plan["hoerkriterium"], f"{where}.audioplan.hoerkriterium")
    return events


def test_suite(data, origins=(), cues=()):
    authorized(data, "Prüfsatz")
    provenance(data, "Prüfsatz", ("synthetisch", "praxis"))
    if data.get("vor_abstimmung_fixiert") is not True:
        raise ValueError("Der zurückgehaltene Prüfsatz muss vor der Abstimmung beider Varianten festgelegt worden sein.")
    targets = mapping(data.get("audioziele", {}), "Prüfsatz.audioziele")
    for field, value in targets.items():
        if field not in AUDIO_TARGETS:
            raise ValueError(f"Unbekanntes Audioziel {field}. Möglich sind {', '.join(AUDIO_TARGETS)}.")
        if field == "unterbrechung_min_prozent":
            if type(value) not in (int, float) or not 0 <= value <= 100:
                raise ValueError(f"{field} benötigt eine Prozentzahl von 0 bis 100.")
        else:
            milliseconds(value, field)
    cases = indexed(data.get("faelle"), "Prüfsatz.faelle")
    seen = set(cues)
    for key, raw in cases.items():
        case = mapping(raw, key)
        origin = identifier(case.get("ursprung"), f"{key}.ursprung")
        prompt = normalized(label(case.get("vorgabe"), f"{key}.vorgabe"))
        if origin.casefold() in origins or prompt in seen:
            raise ValueError(f"Prüffall {key}: Überschneidung bei Ursprung oder Vorgabe im Lernmaterial oder im Prüfsatz.")
        seen.add(prompt)
        for criterion, description in indexed(case.get("kriterien"), f"{key}.kriterien").items():
            label(description, f"{key}.kriterien.{criterion}")
        audio_plan(case, key)
    canonical = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return cases, hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def run_template(data, version, setup):
    cases, digest = test_suite(data)
    rows = {}
    for key, case in cases.items():
        plan = audio_plan(case, key)
        row = {"kriterien": {k: {"erfuellt": None, "beleg": ""} for k in case["kriterien"]}}
        if case.get("audioplan"):
            row["audio"] = {"erstes_audio_ms": dict.fromkeys(plan["antworten"]),
                            "unterbrechungen": dict.fromkeys(plan["unterbrechungen"])}
            if "hoerkriterium" in plan:
                row["audio"]["hoerurteil"] = None
        rows[key] = row
    return {"version": label(version, "Version"), "aufbau": label(setup, "Aufbau"), "pruefsatz_sha256": digest,
            "herkunft": None, "freigabe": {"lokale_lernwerkstatt": False, "datenminimiert": False}, "faelle": rows}


def judgment(value, where):
    decision = mapping(value, where)
    passed = decision.get("erfuellt")
    if type(passed) is not bool:
        raise ValueError(f"{where}.erfuellt benötigt ein beobachtetes Urteil (true oder false).")
    return {"erfuellt": passed, "beleg": label(decision.get("beleg"), f"{where}.beleg")}


def milliseconds(value, where):
    if type(value) not in (int, float) or not 0 <= value <= sys.float_info.max:
        raise ValueError(f"{where} benötigt endliche, nichtnegative Millisekunden.")
    return value


def read_audio(row, case, key, where):
    plan = audio_plan(case, key)
    data = mapping(row.get("audio", {}), where)
    if set(data) - {"erstes_audio_ms", "unterbrechungen", "hoerurteil"}:
        raise ValueError(f"{where} enthält ein unbekanntes Audiofeld.")
    answers, stops = {}, {}
    for field, planned in (("erstes_audio_ms", "antworten"), ("unterbrechungen", "unterbrechungen")):
        for event, value in mapping(data.get(field, {}), f"{where}.{field}").items():
            if event not in plan[planned]:
                raise ValueError(f"{where}.{field}: Das Ereignis {event} fehlt im Audioplan.")
            if value is None:
                continue
            event_key = f"{key}/{event}"
            if field == "erstes_audio_ms":
                answers[event_key] = milliseconds(value, f"{where}.{event}")
                continue
            attempt = mapping(value, f"{where}.{event}")
            if type(attempt.get("gestoppt")) is not bool:
                raise ValueError(f"{where}.{event}.gestoppt benötigt true oder false.")
            if attempt["gestoppt"]:
                stops[event_key] = milliseconds(attempt.get("abbruch_ms"), f"{where}.{event}.abbruch_ms")
            elif attempt.get("abbruch_ms") is not None:
                raise ValueError(f"{where}.{event}: Eine durchsprechende Ausgabe hat keine Abbruchzeit.")
            else:
                stops[event_key] = None
    hearing = {}
    if data.get("hoerurteil") is not None:
        if "hoerkriterium" not in plan:
            raise ValueError(f"{where}: Das Hörkriterium fehlt im Prüfsatz.")
        hearing[key] = judgment(data["hoerurteil"], f"{where}.hoerurteil")
    return answers, stops, hearing


def read_run(data, cases, digest, where):
    authorized(data, where)
    source = provenance(data, where, ("synthetisch", "protokolliert"))
    version = label(data.get("version"), f"{where}.version")
    setup = label(data.get("aufbau"), f"{where}.aufbau")
    if data.get("pruefsatz_sha256") != digest:
        raise ValueError(f"{where}: Die Prüfsumme passt nicht zum fixierten Prüfsatz. Protokoll und Fallstand prüfen.")
    rows = indexed(data.get("faelle"), f"{where}.faelle")
    exactly(rows, cases, f"{where}.faelle")
    scores, answers, stops, hearing = {}, {}, {}, {}
    for key, case in cases.items():
        row = mapping(rows[key], f"{where}.{key}")
        criteria = indexed(row.get("kriterien"), f"{where}.{key}.kriterien")
        exactly(criteria, case["kriterien"], f"{where}.{key}.kriterien")
        scores[key] = {k: judgment(criteria[k], f"{where}.{key}.{k}") for k in case["kriterien"]}
        a, s, h = read_audio(row, case, key, f"{where}.{key}.audio")
        answers.update(a)
        stops.update(s)
        hearing.update(h)
    return {"version": version, "aufbau": setup, "herkunft": source, "urteile": scores,
            "antworten": answers, "stopps": stops, "hoeren": hearing}


def p95(values):
    ordered = sorted(values)
    rank = (95 * len(ordered) + 99) // 100
    return ordered[rank - 1] if ordered else None


def audio_summary(run):
    answers, stops, hearing = run["antworten"], run["stopps"], run["hoeren"]
    times = [v for v in stops.values() if v is not None]
    status = "keine Audioprüfung"
    if answers or stops or hearing:
        status = "synthetische Beispielwerte" if run["herkunft"] == "synthetisch" else "aus bereitgestelltem Protokoll"
    return {"stand": status, "erstes_audio": {"n": len(answers), "p95_ms": p95(answers.values())},
            "unterbrechung": {"versuche": len(stops), "gestoppt": len(times), "abbruch_p95_ms": p95(times),
                               "erfolg_prozent": round(100 * len(times) / len(stops), 2) if stops else None},
            "hoerurteile": hearing}


def assess_targets(targets, summary, planned):
    answers, stops = summary["erstes_audio"], summary["unterbrechung"]
    values = {"erstes_audio_p95_max_ms": (answers["p95_ms"], answers["n"] == planned["antworten"]),
              "abbruch_p95_max_ms": (stops["abbruch_p95_ms"], stops["versuche"] == planned["unterbrechungen"]),
              "unterbrechung_min_prozent": (stops["erfolg_prozent"], stops["versuche"] == planned["unterbrechungen"])}
    results = {}
    for field, threshold in targets.items():
        value, complete = values[field]
        if value is None or not complete:
            results[field] = None
        elif field == "unterbrechung_min_prozent":
            results[field] = stops["gestoppt"] * 100 >= threshold * stops["versuche"]
        else:
            results[field] = value <= threshold
    return results


def compare(learn, suite, old_data, new_data):
    _, origins, cues = learning_material(learn)
    cases, digest = test_suite(suite, origins, cues)
    old = read_run(old_data, cases, digest, "Vorher")
    new = read_run(new_data, cases, digest, "Nachher")
    if old["version"] == new["version"]:
        raise ValueError("Für Vorher und Nachher verschiedene Versionskennungen angeben.")
    if old["aufbau"] != new["aufbau"] or old["herkunft"] != new["herkunft"]:
        raise ValueError("Beide Protokolle brauchen denselben Versuchsaufbau und dieselbe Belegart (herkunft).")
    regressions, improvements, rows = [], [], {}

    def record_change(before, after, entry):
        if before != after:
            (improvements if after else regressions).append(entry)

    for key, case in cases.items():
        results = {}
        for criterion, description in case["kriterien"].items():
            before, after = old["urteile"][key][criterion], new["urteile"][key][criterion]
            results[criterion] = {"kriterium": description, "vorher": before, "nachher": after}
            record_change(before["erfuellt"], after["erfuellt"], {"fall": key, "kriterium": criterion})
        rows[key] = {"kriterien": results}
        for field in ("vorher", "nachher"):
            rows[key][field + "_bestanden"] = all(v[field]["erfuellt"] for v in results.values())
    for key in sorted(old["stopps"].keys() & new["stopps"].keys()):
        record_change(old["stopps"][key] is not None, new["stopps"][key] is not None, {"unterbrechung": key})
    for key in sorted(old["hoeren"].keys() & new["hoeren"].keys()):
        record_change(old["hoeren"][key]["erfuellt"], new["hoeren"][key]["erfuellt"], {"hoerkriterium": key})
    audio = {"vorher": audio_summary(old), "nachher": audio_summary(new)}
    planned = {key: audio_plan(case, key) for key, case in cases.items()}
    audio["geplant"] = {"antworten": sum(len(p["antworten"]) for p in planned.values()),
                        "unterbrechungen": sum(len(p["unterbrechungen"]) for p in planned.values()),
                        "hoerurteile": sum("hoerkriterium" in p for p in planned.values())}
    audio["hoerkriterien"] = {key: p["hoerkriterium"] for key, p in planned.items() if "hoerkriterium" in p}
    targets = suite.get("audioziele", {})
    before_targets = assess_targets(targets, audio["vorher"], audio["geplant"])
    after_targets = assess_targets(targets, audio["nachher"], audio["geplant"])
    audio["zielpruefung"] = {}
    for field, threshold in targets.items():
        before, after = before_targets[field], after_targets[field]
        audio["zielpruefung"][field] = {"grenze": threshold, "vorher": before, "nachher": after}
        if before is not None and after is not None:
            record_change(before, after, {"audioziel": field})
    old_stopped = {k: v for k, v in old["stopps"].items() if v is not None}
    new_stopped = {k: v for k, v in new["stopps"].items() if v is not None}
    deltas = {}
    for name, before, after in (("erstes_audio_p95_ms", old["antworten"], new["antworten"]),
                                ("abbruch_p95_ms", old_stopped, new_stopped)):
        deltas[name] = p95(after.values()) - p95(before.values()) if before and before.keys() == after.keys() else None
    if old["stopps"] and old["stopps"].keys() == new["stopps"].keys():
        deltas["unterbrechung_prozentpunkte"] = round(100 * (len(new_stopped) - len(old_stopped)) / len(old["stopps"]), 2)
    else:
        deltas["unterbrechung_prozentpunkte"] = None
    audio["differenz_nachher_minus_vorher"] = deltas
    return {"versionen": [old["version"], new["version"]], "aufbau": old["aufbau"], "belegart": old["herkunft"],
            "pruefsatz_sha256": digest, "anzahl_faelle": len(cases),
            "bestanden": {stage: sum(row[stage + "_bestanden"] for row in rows.values()) for stage in ("vorher", "nachher")},
            "regressionen": regressions, "verbesserungen": improvements, "faelle": rows, "audio": audio}


def load(path):
    def unique(pairs):
        data = {}
        for key, value in pairs:
            if key in data:
                raise ValueError(f"Doppeltes JSON-Feld {key}.")
            data[key] = value
        return data

    if not path.is_file():
        raise ValueError(f"Lokale Eingabedatei fehlt: {path}")
    try:
        return mapping(json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique), str(path))
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path}: Ungültiges JSON in Zeile {exc.lineno}, Spalte {exc.colno}.") from exc
    except ValueError as exc:
        raise ValueError(f"{path}: {exc}") from exc


def output(data, path):
    content = json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    if path is None:
        sys.stdout.write(content)
        return
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as tmp:
        name = Path(tmp.name)
        try:
            tmp.write(content)
            tmp.close()
            os.link(name, path)
        except FileExistsError as exc:
            raise ValueError(f"Ausgabedatei existiert bereits: {path}") from exc
        finally:
            name.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prepare = commands.add_parser("vorbereiten", help="Minimierte lokale Sprecherzeilen mit Zugkennungen und Fachfragen zur Sichtung aufbereiten")
    prepare.add_argument("transkript", type=Path, help="Lokale UTF-8-Textdatei mit Sprecherkürzeln")
    prepare.add_argument("--ursprung", required=True, help="Neutrale Kennung für alle Ableitungen desselben Ursprungs")
    prepare.add_argument("--gespraech", help="Gesprächskennung, standardmäßig der Ursprung")
    prepare.add_argument("--herkunft", choices=("synthetisch", "praxis"), required=True)
    prepare.add_argument("--freigegeben", action="store_true", required=True, help="Lokale Nutzung für Teamübungen und Agententests ist freigegeben")
    prepare.add_argument("--datenminimiert", action="store_true", required=True, help="Die ausgewählten Ausschnitte sind bereits minimiert")
    prepare.add_argument("--sprecher", action="append", default=[], metavar="KÜRZEL=ROLLE", help="Zusätzliche Zuordnung, z. B. S1=anruf und S2=team")
    mark = commands.add_parser("markieren", help="Ausgewähltes Zugpaar mit fachlicher Beobachtung und Abnahmekriterium als Lernstelle übernehmen")
    mark.add_argument("sichtung", type=Path)
    mark.add_argument("paar", help="Zugpaar aus der Sichtung, etwa z2-z3")
    mark.add_argument("--gespraech", help="Gesprächskennung bei mehreren Gesprächen in der Datei")
    mark.add_argument("--beobachtung", required=True, help="Was geschah an der Belegstelle?")
    mark.add_argument("--abnahme", required=True, help="Woran erkennt ihr die gewünschte Handlung?")
    mark.add_argument("--muster", choices=(*PATTERNS, "eigenes"), help="Fachlich gewähltes Muster. Bei genau einem Hinweis ist er voreingestellt.")
    mark.add_argument("--rollensatz", help="Umformulierte Ausgangsäußerung für die Übung")
    mark.add_argument("--ausgangslage", help="Nötiger Vorlauf des Rollenspiels und des Agentenfalls")
    mark.add_argument("--uebungsauftrag", help="Auftrag beim Muster eigenes")
    mark.add_argument("--modul", help="Agentenmodul beim Muster eigenes")
    mark.add_argument("--vorschlag", help="Moduländerung beim Muster eigenes")
    derive = commands.add_parser("ableiten", help="Teamübungen, Entwicklungsfälle und Änderungsvorschläge aus Belegstellen ableiten")
    derive.add_argument("lernset", type=Path)
    template = commands.add_parser("vorlage", help="Leeres Laufprotokoll an einen fixierten Prüfsatz binden")
    template.add_argument("pruefsatz", type=Path)
    template.add_argument("--version", required=True, help="Eindeutige Kennung des geprüften Agentenstands")
    template.add_argument("--aufbau", required=True, help="Gemeinsamer Stand von Testaufbau und Bewertungsanleitung")
    compare_cmd = commands.add_parser("vergleichen", help="Zwei ausgefüllte Laufprotokolle fallweise vergleichen")
    for argument in ("lernset", "pruefsatz", "vorher", "nachher"):
        compare_cmd.add_argument(argument, type=Path)
    for command in (prepare, mark, derive, template, compare_cmd):
        command.add_argument("--ausgabe", metavar="DATEI", type=Path, help="Neue lokale JSON-Datei anlegen (Standard: Terminal)")
    args = parser.parse_args()
    try:
        if args.command == "vorbereiten":
            result = prepare_transcript(args)
        elif args.command == "markieren":
            result = mark_pair(load(args.sichtung), args)
        elif args.command == "ableiten":
            result, _, _ = learning_material(load(args.lernset))
        elif args.command == "vorlage":
            result = run_template(load(args.pruefsatz), args.version, args.aufbau)
        else:
            result = compare(load(args.lernset), load(args.pruefsatz), load(args.vorher), load(args.nachher))
        output(result, args.ausgabe)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Gesprächstraining: {exc}\n")


if __name__ == "__main__":
    main()
