"""Belegte Absätze in den für dieses Profil freigegebenen Dokumenten nachschlagen."""

import argparse
import json
from pathlib import Path
import re
import sys


def lookup_knowledge(documents: dict[str, str], query: str) -> dict:
    terms = set(re.findall(r"\w{3,}", query.casefold())) - {
        "der", "die", "das", "den", "ein", "eine", "ist", "gibt", "wie", "the", "and", "are",
    }
    ranked = []
    for name, content in sorted(documents.items()):
        for paragraph in re.split(r"\n\s*\n", content.strip()):
            matched = terms.intersection(re.findall(r"\w{3,}", paragraph.casefold()))
            if matched:
                ranked.append((len(matched), name, paragraph))
    ranked.sort(key=lambda row: -row[0])
    return {"status": "gefunden" if ranked else "ohne_treffer",
            "treffer": [{"quelle": name, "text": text} for _, name, text in ranked[:3]]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frage")
    args = parser.parse_args()
    folder = Path(__file__).resolve().parent
    config = json.loads((folder / "profile.json").read_text(encoding="utf-8"))
    knowledge = folder / "wissen"
    documents = {}
    for name in config["sources"]:
        source = knowledge / name
        if Path(name).name != name or source.resolve().parent != knowledge or source.is_symlink():
            raise ValueError("Ungültige Wissensquelle im Profil.")
        documents[name] = source.read_text(encoding="utf-8")
    print(json.dumps(lookup_knowledge(documents, args.frage), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError) as error:
        sys.exit(f"Wissensabfrage abgebrochen: {error}")
