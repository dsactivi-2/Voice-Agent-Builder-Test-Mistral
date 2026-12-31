"""Vergleicht die Kosten zweier Spracharchitekturen anhand lokaler Mess- und Tarifdaten."""

import argparse
from datetime import date
from decimal import Decimal, DecimalException, ROUND_HALF_EVEN, Underflow, localcontext
import json
from pathlib import Path
import re
import sys


REQUIRED_STAGES = {"realtime": {"realtime", "telefonie"}, "kaskade": {"stt", "llm", "tts", "telefonie"}}
ALL_STAGES = REQUIRED_STAGES["realtime"] | REQUIRED_STAGES["kaskade"] | {"weitere"}
COST_METRICS = ("gesamt", "je_versuch", "je_erfolg")


def mapping(value, where):
    if not isinstance(value, dict) or not value:
        raise ValueError(f"{where} benötigt ein gefülltes JSON-Objekt.")
    return value


def check_fields(value, required, where):
    mapping(value, where)
    missing = required - value.keys()
    if missing:
        raise ValueError(f"{where} fehlen Pflichtfelder: {', '.join(sorted(missing))}.")
    unknown = value.keys() - required
    if unknown:
        raise ValueError(f"{where} enthält unbekannte Felder: {', '.join(sorted(unknown))}.")


def label(value, where):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{where} benötigt Text.")
    return value.strip()


def as_of(value, where):
    stamp = label(value, where)
    try:
        parsed = date.fromisoformat(stamp)
    except ValueError:
        parsed = None
    if parsed is None or parsed.isoformat() != stamp:
        raise ValueError(f"{where} benötigt ein gültiges Datum im Format JJJJ-MM-TT.")
    return stamp


def amount(value, where):
    if isinstance(value, str) and re.fullmatch(r"-?[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?", value):
        value = Decimal(value)
    if type(value) not in (int, Decimal):
        raise ValueError(f"{where} benötigt eine nichtnegative Dezimalzahl.")
    number = Decimal(value)
    if not number.is_finite() or number < 0:
        raise ValueError(f"{where} benötigt eine endliche, nichtnegative Dezimalzahl.")
    return number


def count(value, where):
    if type(value) is not int or value < 0:
        raise ValueError(f"{where} benötigt eine nichtnegative ganze Zahl.")
    return value


def read_rates(data, currency):
    rates = {}
    for key, row in mapping(data, "tarife").items():
        label(key, "Tarifkennung")
        where = f"tarife.{key}"
        check_fields(row, {"stufe", "einheit", "preis", "pro", "waehrung", "stand", "quelle"}, where)
        stage = label(row["stufe"], f"{where}.stufe")
        if stage not in ALL_STAGES:
            raise ValueError(f"{where}.stufe ist unbekannt: {stage}.")
        if row["waehrung"] != currency:
            raise ValueError(f"{where}.waehrung muss mit der Vergleichswährung {currency} übereinstimmen.")
        block = amount(row["pro"], f"{where}.pro")
        if block == 0:
            raise ValueError(f"{where}.pro muss größer als null sein.")
        rates[key] = {
            "stufe": stage, "einheit": label(row["einheit"], f"{where}.einheit"),
            "preis": amount(row["preis"], f"{where}.preis"), "pro": block, "waehrung": currency,
            "stand": as_of(row["stand"], f"{where}.stand"), "quelle": label(row["quelle"], f"{where}.quelle"),
        }
    return rates


def evaluate_run(name, data, rates):
    where = f"varianten.{name}"
    check_fields(data, {"kohorte", "stand", "quelle", "versuche", "erfolge", "verbrauch"}, where)
    cohort = label(data["kohorte"], f"{where}.kohorte")
    stamp = as_of(data["stand"], f"{where}.stand")
    source = label(data["quelle"], f"{where}.quelle")
    attempts = count(data["versuche"], f"{where}.versuche")
    successes = count(data["erfolge"], f"{where}.erfolge")
    if attempts == 0 or successes > attempts:
        raise ValueError(f"{where} benötigt mindestens einen Versuch und höchstens so viele Erfolge wie Versuche.")

    positions, stage_costs = {}, {}
    for key, row in mapping(data["verbrauch"], f"{where}.verbrauch").items():
        position = f"{where}.verbrauch.{key}"
        check_fields(row, {"menge", "einheit"}, position)
        if key not in rates:
            raise ValueError(f"{position} fehlt ein Tarif mit derselben Kennung.")
        rate = rates[key]
        stage = rate["stufe"]
        if stage not in REQUIRED_STAGES[name] and stage != "weitere":
            raise ValueError(f"{position} verwendet einen Tarif der unpassenden Stufe {stage}.")
        unit = label(row["einheit"], f"{position}.einheit")
        if unit != rate["einheit"]:
            raise ValueError(f"{position}.einheit muss mit der Tarifeinheit {rate['einheit']} übereinstimmen.")
        quantity = amount(row["menge"], f"{position}.menge")
        cost = quantity * rate["preis"] / rate["pro"]
        positions[key] = {"menge": quantity, "einheit": unit, "kosten": cost}
        stage_costs[stage] = stage_costs.get(stage, Decimal(0)) + cost

    missing = REQUIRED_STAGES[name] - stage_costs.keys()
    if missing:
        raise ValueError(f"{where}.verbrauch fehlen Kostenstufen: {', '.join(sorted(missing))}.")
    total = sum(stage_costs.values(), Decimal(0))
    report = {
        "kohorte": cohort, "stand": stamp, "quelle": source, "versuche": attempts, "erfolge": successes,
        "positionen": positions, "stufenkosten": stage_costs, "gesamt": total,
        "je_versuch": total / attempts, "je_erfolg": total / successes if successes else None,
    }
    if successes == 0:
        report["hinweis"] = "Kein Gespräch erfüllte das Erfolgskriterium. Kosten je Erfolg sind nicht bestimmbar."
    return report


def compare(data):
    check_fields(data, {"herkunft", "waehrung", "erfolgskriterium", "tarife", "varianten"}, "Vergleich")
    origin = label(data["herkunft"], "herkunft")
    if origin not in ("synthetisch", "praxis"):
        raise ValueError("herkunft benötigt synthetisch oder praxis.")
    currency = label(data["waehrung"], "waehrung")
    if not re.fullmatch(r"[A-Z]{3}", currency):
        raise ValueError("waehrung benötigt einen dreistelligen Währungscode wie EUR.")
    criterion = label(data["erfolgskriterium"], "erfolgskriterium")
    rates = read_rates(data["tarife"], currency)
    variants = data["varianten"]
    check_fields(variants, set(REQUIRED_STAGES), "varianten")
    with localcontext(prec=34, rounding=ROUND_HALF_EVEN) as context:
        context.traps[Underflow] = True
        runs = {name: evaluate_run(name, variants[name], rates) for name in REQUIRED_STAGES}
        native, cascade = runs["realtime"], runs["kaskade"]
        if native["kohorte"] != cascade["kohorte"] or native["versuche"] != cascade["versuche"]:
            raise ValueError("Beide Varianten benötigen dieselbe Kohorte und dieselbe Anzahl Versuche.")
        unused = rates.keys() - native["positionen"].keys() - cascade["positionen"].keys()
        if unused:
            raise ValueError(f"Tarife ohne Verbrauchsangabe: {', '.join(sorted(unused))}.")
        difference = {key: cascade[key] - native[key] if None not in (cascade[key], native[key]) else None
                      for key in COST_METRICS}
    return {"herkunft": origin, "waehrung": currency, "erfolgskriterium": criterion, "tarife": rates,
            "varianten": runs, "differenz_kaskade_minus_realtime": difference}


def unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Doppeltes JSON-Feld {key}.")
        result[key] = value
    return result


def reject_constant(token):
    raise ValueError(f"Ungültige JSON-Zahl {token}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", metavar="DATEI", type=Path, help="Lokale JSON-Datei mit Vergleichsdaten")
    args = parser.parse_args()
    try:
        if not args.file.is_file():
            raise ValueError(f"Lokale JSON-Datei fehlt: {args.file}")
        data = json.loads(args.file.read_text(encoding="utf-8-sig"), parse_float=Decimal,
                          object_pairs_hook=unique_fields, parse_constant=reject_constant)
        report = compare(data)
    except json.JSONDecodeError as exc:
        sys.exit(f"Sprachkosten: ungültiges JSON in Zeile {exc.lineno}, Spalte {exc.colno}.")
    except RecursionError:
        sys.exit("Sprachkosten: Die JSON-Datei ist zu tief verschachtelt.")
    except DecimalException:
        sys.exit("Sprachkosten: Zahlen außerhalb des darstellbaren Dezimalbereichs.")
    except (ValueError, OSError) as exc:
        sys.exit(f"Sprachkosten: {exc}")
    print(json.dumps(report, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
