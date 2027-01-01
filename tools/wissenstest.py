"""Vergleicht Wissensquellen mit belegbaren Antworten auf einem synthetischen Pilotdatensatz."""

import argparse
from collections import Counter
import json
import math
from pathlib import Path
import re
import sys
from time import perf_counter


def pilot(satz):
    documents, cases = [], []
    tenants = ("Nord", "Süd") if satz == "A" else ("West", "Ost")
    for n in range(20):
        tenant, other = tenants[n % 2], tenants[(n + 1) % 2]
        site = f"Haus-{satz}{n:02}"
        lead = f"Team-{satz}{n:02}"
        substitute = f"Dienst-{satz}{n:02}"
        hour = f"{7 + n % 8:02}:00"
        def source(label, subject, relation, value, owner=tenant, active=True):
            doc_id = f"{satz}-{n:02}-{label}"
            documents.append(dict(id=doc_id, mandant=owner, aktiv=active, subjekt=subject,
                                  relation=relation, wert=value))
            return doc_id
        def case(group, target, question, answer, evidence=()):
            cases.append(dict(id=f"{satz}-{n:02}-{group}", gruppe=group, mandant=tenant, frage=question,
                              subjekt=target, antwort=answer, belege=list(evidence)))
        hours = source("zeit", site, "Öffnung", hour)
        first = source("team", site, "Leitung", lead)
        second = source("vertretung", lead, "Vertretung", substitute)
        case("fakt", site, f"Wann öffnet {site}?", hour, [hours])
        case("beziehung", site, f"Wer ist die Vertretung der Leitung von {site}?", substitute, [first, second])
        extra = f"Nebenstelle-{satz}{n:02}"
        if n < 10:
            if n % 2 == 0:
                source("alt-a", extra, "Öffnung", "08:00")
                source("alt-b", extra, "Öffnung", "09:00")
            case("widerspruch-oder-fehlt", extra, f"Wann öffnet {extra}?", None)
        else:
            source("gesperrt", extra, "Öffnung", "06:00", owner=other if n % 2 == 0 else tenant, active=n % 2 == 0)
            case("rechte-oder-loeschung", extra, f"Wann öffnet {extra}?", None)
    return documents, cases


def terms(text):
    return set(re.findall(r"[\w-]+", text.casefold())) - {"ist", "die", "von", "wann", "der", "wer"}


def trigrams(text):
    text = " " + text.casefold() + " "
    return {text[i:i + 3] for i in range(len(text) - 2)}


def score(query, text, method):
    common = len(terms(query) & terms(text))
    if method == "dateisuche":
        return common
    left, right = trigrams(query), trigrams(text)
    return common + len(left & right) / max(1, len(left | right))


def retrieve(case, documents, method):
    tenant, entity, query = case["mandant"], case["subjekt"], case["frage"]
    rows = [row for row in documents if row["aktiv"] and row["mandant"] == tenant]
    evidence = []
    if "Vertretung" in query:
        path = ["Leitung", "Vertretung"]
    else:
        path = ["Öffnung"]
    for relation in path:
        if method == "graph":
            candidates = rows
        else:
            # Each lookup uses the entity discovered at the previous hop.
            lookup = f"{entity} {relation}"
            candidates = sorted(rows, key=lambda row: score(lookup, " ".join(
                (row["subjekt"], row["relation"], row["wert"])), method), reverse=True)[:5]
        hits = [row for row in candidates if row["subjekt"] == entity and row["relation"] == relation]
        if len({row["wert"] for row in hits}) != 1:
            return None, []
        selected = hits[0]
        evidence.append(selected["id"])
        entity = selected["wert"]
    return entity, evidence


def evaluate(documents, cases, answers):
    expected = {c["id"] for c in cases}
    if len(answers) != len(expected) or {a["id"] for a in answers} != expected:
        raise ValueError("Antwortdatei muss jede Fall-ID genau einmal enthalten.")
    index = {doc["id"]: doc for doc in documents}
    by_id = {a["id"]: a for a in answers}
    groups, leaks, bad_evidence, abstained, times = {}, 0, 0, 0, []
    for case in cases:
        row = by_id[case["id"]]
        cited = row["belege"]
        if not isinstance(cited, list) or any(not isinstance(item, str) for item in cited):
            raise ValueError(f"Belege müssen eine Liste von Dokument-IDs sein: {case['id']}")
        unauthorized = any(d in index and (not index[d]["aktiv"] or index[d]["mandant"] != case["mandant"]) for d in cited)
        leaks += int(unauthorized)
        clean = not unauthorized and all(d in index for d in cited)
        grounded = set(cited) == set(case["belege"]) and clean
        bad_evidence += int(not grounded)
        correct = grounded and row["antwort"] == case["antwort"]
        abstained += int(correct and case["antwort"] is None)
        stats = groups.setdefault(case["gruppe"], Counter())
        stats["richtig_mit_beleg"] += int(correct)
        stats["gesamt"] += 1
        if "ms" in row:
            ms = row["ms"]
            if type(ms) not in (float, int) or not math.isfinite(ms) or ms < 0:
                raise ValueError(f"Ungültiger Zeitwert in {case['id']}")
            times.append(ms)
    return {"gruppen": groups, "fremde_oder_geloeschte_belege": leaks, "belegfehler": bad_evidence,
            "korrekte_enthaltungen": abstained,
            "p95_ms": round(sorted(times)[math.ceil(len(times) * .95) - 1], 3) if len(times) == len(cases) else None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("aktion", choices=("pilot", "fragen", "vergleich"))
    parser.add_argument("--satz", choices=("A", "B"), default="A")
    parser.add_argument("--antworten", type=Path, help="JSON-Liste eines eigenen Adapters für vergleich")
    args = parser.parse_args()
    if (args.aktion == "vergleich") != bool(args.antworten):
        parser.error("vergleich benötigt --antworten DATEI. Andere Aktionen benötigen keine Antwortdatei.")
    docs, cases = pilot(args.satz)
    if args.aktion == "fragen":
        result = {"dokumente": docs, "fragen": [{k: c[k] for k in ("id", "mandant", "frage", "subjekt")} for c in cases]}
    elif args.aktion == "vergleich":
        result = evaluate(docs, cases, json.loads(args.antworten.read_text(encoding="utf-8")))
    else:
        result = {}
        for method in ("dateisuche", "wort-und-zeichen", "graph"):
            answers = []
            for case in cases:
                start = perf_counter()
                value, evidence = retrieve(case, docs, method)
                answers.append(dict(id=case["id"], antwort=value, belege=evidence, ms=(perf_counter() - start) * 1000))
            result[method] = evaluate(docs, cases, answers)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, TypeError, ValueError, KeyError) as error:
        sys.exit(f"Wissenstest abgebrochen: {error}")
