"""Vorhandene Voice-Profile und die versionierten Fachprofile des Codex-Builders lesen."""

import json
from pathlib import Path

from voice_template.voice_runtime.tools import names, validate_requests


def read_profile_template(path):
    if path.is_dir():
        path = path / "profile.json"
    profile = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(profile, dict):
        raise ValueError("Die Profilvorlage muss ein JSON-Objekt enthalten.")
    validate_requests(profile)
    # Der Fachprofil-Builder seit 1.0 schreibt sources sowie wissen/ neben profile.json.
    # Vorhandene Voice-Profile tragen das freigegebene Wissen bereits in ihrer JSON-Datei.
    if "sources" not in profile or ("id" in profile and ("knowledge" in profile or "knowledge_sources" in profile)):
        return profile
    for field in ("name", "goal", "role", "method"):
        if not isinstance(profile.get(field), str) or not profile[field].strip():
            raise ValueError("Fachprofil ohne Pflichtfeld: " + field)
    directory = path.parent / "wissen"
    documents = {}
    for name in names(profile, "sources"):
        if Path(name).name != name or "\\" in name or Path(name).suffix.lower() not in {".md", ".txt"}:
            raise ValueError("Ungültiger Dateiname für eine deklarierte Wissensquelle: " + name)
        source = directory / name
        if name in documents or directory.is_symlink() or source.is_symlink() or not source.is_file():
            raise ValueError("Wissensquelle fehlt, ist verlinkt oder doppelt deklariert: " + name)
        documents[name] = source.read_text(encoding="utf-8")
    profile.pop("sources")
    profile["knowledge_sources"] = documents
    return profile
