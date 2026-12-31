#!/usr/bin/env python3
"""Modulare Sprachagenten für LiveKit Cloud erstellen, versionieren und bereitstellen."""

import argparse
import errno
import fcntl
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path
from profile_import import read_profile_template
from voice_template.voice_runtime.knowledge import knowledge_text
from voice_template.voice_runtime.language import LANGUAGES, language_code, language_instructions
from voice_template.voice_runtime.state import HORMONE_ROLES, hormone_profile
from voice_template.voice_runtime.tools import CALLBACK, KNOWLEDGE, RUNTIME_TOOLS, validate_tools
from wizard_common import ask, event, execute, run

TEMPLATE = Path(__file__).with_name("voice_template")
FIELDS = {
    "name": "Anzeigename",
    "persona": "Rolle/Persona",
    "address": "Anrede (Deutsch: du oder Sie, Englisch: you)",
    "style": "Gesprächsstil",
    "product": "Produkt",
    "goal": "Gesprächsziel",
    "stt": "LiveKit-Inference-Spracherkennungsmodell",
    "llm": "LiveKit-Inference-Sprachmodell",
    "tts": "LiveKit-Inference-Sprachsynthese inklusive Stimme",
}
WHEEL = "voice_hormones-0.3.1-py3-none-any.whl"
PROFILE_VERSION = 2


def slug(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}", value):
        raise ValueError("Kennung: 1–63 Kleinbuchstaben, Ziffern oder Bindestriche.")
    return value


def validate(p):
    slug(p["id"])
    if p.get("voice_profile_version", 1) not in (1, PROFILE_VERSION):
        raise ValueError("Unbekannte Version des Voice-Profils.")
    fields = list(FIELDS)
    if "role" in p or "method" in p:
        fields.extend(("role", "method"))
    if "greeting" in p:
        fields.append("greeting")
    for field in fields:
        if not isinstance(p.get(field), str) or not p[field].strip():
            raise ValueError("Pflichtmodul fehlt: " + field)
    language_instructions(p)
    hormone_profile(p)
    validate_tools(p)
    knowledge_text(p)
    for field in ("llm", "tts", "stt"):
        if "/" not in p[field] or any(c.isspace() for c in p[field]):
            raise ValueError(
                f"{field}: Anbieter/Modell aus dem LiveKit-Inference-Katalog angeben."
            )
    if ":" not in p["tts"] or not p["tts"].split(":")[-1]:
        raise ValueError("TTS braucht Anbieter/Modell:Stimmkennung.")
    if "language" in p and ":" in p["stt"]:
        locale = p["stt"].rsplit(":", 1)[1]
        if locale != "multi" and locale.split("-")[0] != language_code(p):
            raise ValueError("Der Sprachcode im STT-Modell muss zur Gesprächssprache passen.")


def build(root, profile):
    validate(profile)
    modules = json.loads((TEMPLATE / "modules.json").read_text(encoding="utf-8"))
    if CALLBACK not in profile.get("tools_requested", []):
        del modules["voice_runtime/callback.py"]
    if KNOWLEDGE not in profile.get("tools_requested", []):
        del modules["voice_runtime/lookup.py"]
    files = {name: (TEMPLATE / name).read_bytes() for name in (*modules, "Dockerfile", "requirements.txt")}
    if profile.get("gespraechsrolle", "aus") != "aus":
        files[WHEEL] = (TEMPLATE / WHEEL).read_bytes()
        files["requirements.txt"] += f"\n./{WHEEL}\n".encode()
        files["Dockerfile"], count = re.subn(
            rb"^COPY[ \t]+requirements\.txt[ \t]+\./?[ \t]*(?=\r?$)",
            f"COPY requirements.txt {WHEEL} ./".encode(), files["Dockerfile"], flags=re.MULTILINE
        )
        if count != 1:
            raise ValueError("Dockerfile braucht genau eine COPY-Anweisung für requirements.txt und das Hormon-Wheel.")
    files["profile.json"] = (
        json.dumps(profile, sort_keys=True, ensure_ascii=False, indent=2) + "\n"
    ).encode()
    manifest = {k: hashlib.sha256(v).hexdigest() for k, v in files.items()}
    version = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()
    parent = root / "builds" / slug(profile["id"])
    parent.mkdir(parents=True, exist_ok=True)
    target = parent / version
    if not target.exists():
        with tempfile.TemporaryDirectory(dir=parent) as tmp:
            stage = Path(tmp) / "build"
            stage.mkdir()
            for name, data in files.items():
                destination = stage / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(data)
            try:
                stage.rename(target)
            except OSError as exc:
                if exc.errno not in (errno.EEXIST, errno.ENOTEMPTY):
                    raise
    if not matches_build(target, files):
        raise ValueError("Build-Inhalt weicht von der Version ab: " + str(target))
    return target


def matches_build(target, files):
    if not target.is_dir() or target.is_symlink():
        return False
    expected = {Path(name) for name in files}
    for name in files:
        expected.update(Path(name).parents)
    expected.discard(Path("."))
    entries = list(target.rglob("*"))
    if {p.relative_to(target) for p in entries} != expected or any(p.is_symlink() for p in entries):
        return False
    return all((target / name).is_file() and (target / name).read_bytes() == data for name, data in files.items())


def archive_previous(root, ident, previous):
    profile = json.loads(previous)
    if profile.get("voice_profile_version", 1) == 1:
        try:
            validate(profile)
        except ValueError as error:
            # Der frühere Wizard konnte unerfüllte Toolwünsche in Voice-Profile schreiben.
            # Für eine Korrektur die Originalbytes sichern, auch wenn die neue Vorlage sie ablehnt.
            directory = root / "profiles" / "history" / ident
            directory.mkdir(parents=True, exist_ok=True)
            path = directory / (hashlib.sha256(previous).hexdigest() + ".json")
            with tempfile.NamedTemporaryFile(dir=directory) as file:
                file.write(previous)
                file.flush()
                try:
                    os.link(file.name, path)
                except FileExistsError:
                    if path.is_symlink() or not path.is_file() or path.read_bytes() != previous:
                        raise ValueError("Archivierte Profilfassung weicht ab: " + str(path))
            event(f"Früheres Profil als Originaldatei gesichert: {path}. Grund: {error}")
            return
    build(root, profile)


def configure_voice(args, profile):
    if args.language:
        profile["language"] = args.language
    elif sys.stdin.isatty():
        default = profile.get("language", "wie bisher" if "id" in profile else "de")
        code = ask(None, "Gesprächssprache (" + ", ".join(LANGUAGES) + ")", default)
        if code != "wie bisher":
            profile["language"] = code
    elif "voice_profile_version" not in profile and "id" not in profile:
        profile.setdefault("language", "de")

    for field in ("role", "method", "greeting", "tenant_id"):
        value = getattr(args, field)
        if value is not None:
            profile[field] = value
    if args.no_tools:
        profile["tools_requested"] = []
        profile.pop("tenant_id", None)
        profile.pop("connectors", None)
    elif args.tool is not None:
        profile["tools_requested"] = list(dict.fromkeys(args.tool))
    elif sys.stdin.isatty():
        selected = ask(None, "Sprachwerkzeuge (aus oder mit Komma getrennt: " + ", ".join(RUNTIME_TOOLS) + ")",
                       ", ".join(profile.get("tools_requested", [])) or "aus")
        profile["tools_requested"] = [] if selected == "aus" else [name.strip() for name in selected.split(",")]
    if CALLBACK in profile.get("tools_requested", []) and not profile.get("tenant_id"):
        profile["tenant_id"] = ask(None, "Freigegebene Mandantenkennung für n8n-callback (--tenant-id)")

    if args.hormonprofil and args.gespraechsrolle not in (None, "individuell"):
        raise ValueError("--hormonprofil benötigt die Rolle individuell.")
    if args.hormonprofil:
        profile["gespraechsrolle"] = "individuell"
    elif args.gespraechsrolle:
        profile["gespraechsrolle"] = args.gespraechsrolle
    elif sys.stdin.isatty():
        profile["gespraechsrolle"] = ask(None, "Gesprächsrolle (aus, verkauf, support, recruiting, individuell)",
                                         profile.get("gespraechsrolle", "aus"))
    if profile.get("gespraechsrolle") == "individuell":
        source = args.hormonprofil
        if source is None and not profile.get("hormonprofil_toml"):
            source = Path(ask(None, "Pfad zur freigegebenen Hormonprofil-TOML"))
        if source is not None:
            if not source.is_file():
                raise ValueError("Hormonprofil muss eine vorhandene TOML-Datei sein.")
            profile["hormonprofil_toml"] = source.read_text(encoding="utf-8")
    else:
        profile.pop("hormonprofil_toml", None)


def configure_fields(args, profile):
    old_product = profile.get("product")
    if "role" in profile and "persona" not in profile and language_code(profile) == "de":
        profile["persona"] = profile["role"]
    for key, label in FIELDS.items():
        value = getattr(args, key)
        if not value and (sys.stdin.isatty() or not profile.get(key)):
            value = ask(None, label, profile.get(key, ""))
        if value:
            profile[key] = value
    missing = not profile.get("knowledge") and not profile.get("knowledge_sources")
    product_changed = old_product is not None and profile["product"] != old_product
    if args.knowledge or missing or product_changed:
        source = args.knowledge or Path(ask(None, "Pfad zur Wissensdatei (--knowledge)"))
        profile["knowledge"] = source.read_text(encoding="utf-8")
        # Ein bestehendes Voice-Profil erhält bei einem Wissenswechsel neue Quellen.
        # Beim Erstimport aus dem Fachprofil ergänzt --knowledge die deklarierten Dateien.
        if "id" in profile or product_changed:
            profile.pop("knowledge_sources", None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action",
        choices=("new", "edit", "check", "build", "login", "deploy"),
        nargs="?",
    )
    parser.add_argument("--root", type=Path, default=Path("voice-projects"))
    parser.add_argument("--id")
    parser.add_argument("--from-profile", type=Path, help="Voice-Profil oder Fachprofil (Versionsordner oder profile.json)")
    parser.add_argument("--knowledge", type=Path)
    parser.add_argument("--language", choices=LANGUAGES)
    parser.add_argument("--role", help="Name der Fachrolle, zusammen mit einer Fachmethode")
    parser.add_argument("--method", help="Fachmethode für die Gesprächsanweisungen")
    parser.add_argument("--greeting", help="Anweisung für die erste Äußerung")
    parser.add_argument("--tenant-id", help="Mandant für den serverseitigen Rückrufauftrag")
    tools = parser.add_mutually_exclusive_group()
    tools.add_argument("--tool", choices=RUNTIME_TOOLS, action="append", help="Sprachwerkzeug für dieses Profil")
    tools.add_argument("--no-tools", action="store_true", help="Optionale Sprachwerkzeuge ausschalten")
    for key in FIELDS:
        parser.add_argument("--" + key)
    parser.add_argument("--project", help="Gespeicherter LiveKit-CLI-Projektalias")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--gespraechsrolle", choices=HORMONE_ROLES)
    parser.add_argument("--hormonprofil", type=Path, help="Freigegebenes individuelles TOML-Profil übernehmen")
    args = parser.parse_args()
    action = ask(args.action, "Aktion: new, edit, check, build, login oder deploy")
    if action == "login":
        run(["lk", "cloud", "auth"])
        event("LiveKit-Anmeldung abgeschlossen.")
        return
    if action not in {"new", "edit", "check", "build", "deploy"}:
        raise ValueError("Unbekannte Aktion.")
    ident = slug(ask(args.id, "Agentenkennung"))
    root = args.root.resolve()
    path = root / "profiles" / (ident + ".json")
    if action in {"new", "edit"}:
        if action == "edit" and args.from_profile:
            raise ValueError("--from-profile nur beim Anlegen verwenden.")
        previous = path.read_bytes() if action == "edit" else None
        if previous is not None:
            p = json.loads(previous)
        elif args.from_profile:
            p = read_profile_template(args.from_profile)
        else:
            p = {}
        if "voice_profile_version" in p and p["voice_profile_version"] not in (1, PROFILE_VERSION):
            raise ValueError("Unbekannte Version des Voice-Profils.")
        configure_voice(args, p)
        configure_fields(args, p)
        p["id"] = ident
        p["voice_profile_version"] = PROFILE_VERSION
        validate(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with (path.parent / (ident + ".lock")).open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            if previous is None:
                with path.open("x", encoding="utf-8") as f:
                    json.dump(p, f, ensure_ascii=False, indent=2)
            else:
                if path.read_bytes() != previous:
                    raise ValueError("Profil parallel geändert. Erneut öffnen.")
                archive_previous(root, ident, previous)
                with tempfile.NamedTemporaryFile(
                    mode="w", dir=path.parent, delete=False
                ) as f:
                    json.dump(p, f, ensure_ascii=False, indent=2)
                Path(f.name).replace(path)
        event("Profil gespeichert: " + str(path))
        return
    p = json.loads(path.read_text())
    validate(p)
    if p["id"] != ident:
        raise ValueError("Kennung und Dateiname stimmen nicht überein.")
    if action == "check":
        tools = ", ".join(p.get("tools_requested", [])) or "keine"
        role = p.get("role", p["persona"])
        event(f"Profil {ident} lokal geprüft. Fachrolle {role}, Sprache {language_code(p)}, "
              f"optionale Sprachwerkzeuge {tools}. Modellfreischaltung und Verbindungen im Zielprojekt testen.")
        return
    target = build(root, p)
    event("Verifizierter Build: " + str(target))
    if action == "build":
        return
    project = slug(ask(args.project, "LiveKit-Projektalias"))
    state = root / "deployments" / project / ident
    event(f"Deployziel {project}, Agent {ident}, Build {target.name}")
    if not args.apply:
        print("Vorschau. Veröffentlichung mit --apply.")
        return
    state.mkdir(parents=True, exist_ok=True)
    with (state / "deploy.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        binding = state / "livekit.toml"
        pending = state / "create.pending"
        if pending.exists() and not binding.exists():
            raise ValueError(
                "Frühere Anlage unbestätigt. LiveKit prüfen und livekit.toml über lk agent config wiederherstellen. Nach bestätigter Nichtanlage create.pending entfernen."
            )
        with tempfile.TemporaryDirectory(dir=state) as tmp:
            stage = Path(tmp) / "worker"
            shutil.copytree(target, stage)
            cmd = "deploy" if binding.exists() else "create"
            if binding.exists():
                shutil.copyfile(binding, stage / binding.name)
            else:
                pending.touch(exist_ok=False)
            try:
                run(["lk", "--project", project, "agent", cmd], cwd=stage)
            finally:
                if (stage / binding.name).is_file():
                    shutil.copyfile(stage / binding.name, binding)
            if not binding.exists():
                raise ValueError(
                    "LiveKit lieferte keine Projektbindung. Registrierung prüfen."
                )
            pending.unlink(missing_ok=True)
            run(["lk", "--project", project, "agent", "status"], cwd=stage)
            (state / "last-submitted").write_text(target.name + "\n")
            event(
                "Deployment übertragen und Status abgefragt. Audio-Smoke-Test separat durchführen."
            )


if __name__ == "__main__":
    execute(main)
