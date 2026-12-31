"""Prüft die direkten Paketbezüge einer lokalen MCP-Konfiguration."""

import json
import math
from pathlib import Path
import re
import sys
import tomllib


NAME = r"[a-z0-9][a-z0-9._-]*"
PACKAGE = re.compile(rf"(?P<name>(?:@{NAME}/)?{NAME})(?:@(?P<version>.*))?")
NUMBER = r"(?:0|[1-9][0-9]*)"
IDENTIFIERS = r"[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)*"
VERSION = re.compile(rf"=?v?({NUMBER})\.({NUMBER})\.({NUMBER})"
                     rf"(?:-(?P<pre>{IDENTIFIERS}))?(?:\+{IDENTIFIERS})?")
PART = rf"(?:{NUMBER}|[xX*])"
RANGE_TERM = re.compile(rf"(?:\^|~|[<>]=?|=)?v?{PART}(?:\.{PART}){{0,2}}"
                        rf"(?:-{IDENTIFIERS})?(?:\+{IDENTIFIERS})?")
TAG = re.compile(r"[a-zA-Z][a-zA-Z0-9._-]*")
HTTP_TYPES = {"http", "sse", "streamable-http", "streamable_http"}
STDIO_FIELDS = {
    "command", "args", "type", "transport", "env", "env_vars", "cwd", "enabled", "disabled",
    "required", "enabled_tools", "disabled_tools", "startup_timeout_sec", "startup_timeout_ms",
    "tool_timeout_sec",
}
EXIT_CODES = {"EXAKT": 0, "BEWEGLICH": 1, "MANUELL": 1, "UNGÜLTIG": 2}


class ConfigError(ValueError):
    """Enthält ausschließlich fest formulierte, veröffentlichbare Fehlermeldungen."""


def unique_object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ConfigError("Ein JSON-Schlüssel kommt im selben Objekt mehrfach vor.")
    return obj


def reject_constant(_):
    raise ConfigError("Die Datei enthält eine für JSON unzulässige Zahl.")


def read_servers(path):
    if not path.is_file():
        raise ConfigError("Die angegebene Datei fehlt, ist unzugänglich oder keine reguläre Datei.")
    with path.open("rb") as source:
        if path.suffix.lower() == ".toml":
            data = tomllib.load(source)
            containers = ("mcp_servers",)
        elif path.suffix.lower() == ".json":
            data = json.loads(source.read().decode("utf-8-sig"), object_pairs_hook=unique_object,
                              parse_constant=reject_constant)
            containers = ("mcpServers", "servers")
        else:
            raise ConfigError("Unterstützt werden die Dateiendungen .json und .toml.")
    if not isinstance(data, dict) or len(set(containers).intersection(data)) != 1:
        raise ConfigError("Auf oberster Ebene muss genau eine unterstützte Servertabelle stehen.")
    servers = next(data[key] for key in containers if key in data)
    if not isinstance(servers, dict) or not servers:
        raise ConfigError("Die Servertabelle muss mindestens einen benannten Eintrag enthalten.")
    return servers


def finding(status, reason, index=None):
    row = {"status": status, "grund": reason}
    if index is not None:
        row["argument"] = index
    return row


def is_range(version):
    for group in version.split("||"):
        terms = group.split()
        if len(terms) == 3 and terms[1] == "-":
            terms = [terms[0], terms[2]]
        if not terms or not all(RANGE_TERM.fullmatch(term) for term in terms):
            return False
    return True


def inspect_package(reference, index):
    manual = finding("MANUELL", "Paketquelle oder Versionsausdruck lokal prüfen.", index)
    match = PACKAGE.fullmatch(reference)
    if not match or len(match["name"]) > 214:
        return manual
    version = match["version"]
    if not version:
        return finding("BEWEGLICH", "Der Paketname enthält keine Versionsangabe.", index)
    if len(version) > 256 or version != version.strip():
        return manual
    exact = VERSION.fullmatch(version)
    if exact:
        # npm verwendet JavaScript-Ganzzahlen. Numerische Vorabkennungen sind kanonisch.
        if any(int(part) > 2**53 - 1 for part in exact.groups()[:3]):
            return manual
        pre = (exact["pre"] or "").split(".")
        if any(item.isdigit() and len(item) > 1 and item.startswith("0") for item in pre):
            return manual
        return finding("EXAKT", "Der direkte Paketbezug nennt eine vollständige Einzelversion.", index)
    if is_range(version):
        return finding("BEWEGLICH", "Der direkte Paketbezug enthält einen Versionsbereich.", index)
    if TAG.fullmatch(version) and not re.match(r"[vV][0-9]", version):
        return finding("BEWEGLICH", "Ein npm-Tag kann künftig auf eine andere Version zeigen.", index)
    return manual


def inspect_npx(args):
    command_names = set()
    index = 0
    while index < len(args):
        arg = args[index]
        if arg == "--":
            index += 1
            break
        if arg in {"-y", "--yes"}:
            index += 1
            continue
        if arg in {"--package", "-p"}:
            index += 1
            if index == len(args) or not args[index] or args[index].startswith("-"):
                yield finding("MANUELL", "Zur Paketoption fehlt ein eindeutiger Wert.", index - 1)
                return
            reference = args[index]
        elif arg.startswith("--package="):
            reference = arg.removeprefix("--package=")
            if not reference:
                yield finding("MANUELL", "Die Paketoption hat einen leeren Wert.", index)
                return
        elif arg.startswith("-"):
            yield finding("MANUELL", "Die Wirkung dieser npx-Option auf die Paketauswahl prüfen.", index)
            return
        else:
            break
        yield inspect_package(reference, index)
        package = PACKAGE.fullmatch(reference)
        command_names.add(package["name"].split("/")[-1] if package else None)
        index += 1
    if index == len(args) or not args[index].strip():
        yield finding("MANUELL", "Der npx-Aufruf enthält kein eindeutiges Programm.")
    elif not command_names:
        yield inspect_package(args[index], index)
    elif args[index] not in command_names:
        yield finding("MANUELL", "Die Zuordnung des aufgerufenen Programms zum Paket prüfen.", index)
    # Nach dem Programmnamen gehören alle Argumente zum gestarteten Programm.


def option_error(server):
    for key in ("args", "env_vars", "enabled_tools", "disabled_tools", "scopes"):
        if key in server and (not isinstance(server[key], list) or
                              not all(isinstance(item, str) for item in server[key])):
            return f"Das Feld {key} erwartet eine Liste von Textwerten."
    for key in ("env", "headers", "http_headers", "env_http_headers"):
        if key in server and (not isinstance(server[key], dict) or
                              not all(isinstance(item, str) for item in server[key].values())):
            return f"Das Feld {key} erwartet eine Tabelle mit Textwerten."
    for key in ("enabled", "disabled", "required"):
        if key in server and not isinstance(server[key], bool):
            return f"Das Feld {key} erwartet einen Wahrheitswert."
    for key in ("type", "transport", "cwd", "bearer_token_env_var"):
        if key in server and (not isinstance(server[key], str) or not server[key].strip()):
            return f"Das Feld {key} erwartet einen nichtleeren Textwert."
    for key in ("startup_timeout_sec", "tool_timeout_sec", "startup_timeout_ms"):
        if key not in server:
            continue
        value = server[key]
        if type(value) not in (int, float) or value < 0 or (isinstance(value, float) and not math.isfinite(value)):
            return f"Das Feld {key} erwartet eine endliche, nichtnegative Zahl."
        if key == "startup_timeout_ms" and not isinstance(value, int):
            return "Das Feld startup_timeout_ms erwartet ganze Millisekunden."
    return None


def inspect_server(name, server):
    if not name.strip() or not isinstance(server, dict) or ("command" in server) == ("url" in server):
        yield finding("UNGÜLTIG", "Jeder benannte Server braucht genau eines der Felder command und url.")
        return
    error = option_error(server)
    if error:
        yield finding("UNGÜLTIG", error)
        return
    target = "command" if "command" in server else "url"
    if not isinstance(server[target], str) or not server[target].strip():
        yield finding("UNGÜLTIG", f"Das Feld {target} erwartet einen nichtleeren Textwert.")
        return
    kinds = {server[key] for key in ("type", "transport") if key in server}
    if len(kinds) > 1 or (target == "url" and ("stdio" in kinds or "args" in server)) or (
            target == "command" and kinds & HTTP_TYPES):
        yield finding("UNGÜLTIG", "Transportart und Serverfelder widersprechen sich.")
    elif kinds - HTTP_TYPES - {"stdio"}:
        yield finding("MANUELL", "Die deklarierte Transportart anhand der Client-Dokumentation prüfen.")
    elif target == "url":
        yield finding("MANUELL", "URL-Transport. Betreiber, Berechtigungen und dort betriebene Version prüfen.")
    elif server["command"] not in {"npx", "npx.cmd"}:
        yield finding("MANUELL", "Quelle und Versionsbindung des konfigurierten Startbefehls prüfen.")
    else:
        if server.keys() - STDIO_FIELDS:
            yield finding("MANUELL", "Der Eintrag enthält zusätzliche Felder mit ungeprüfter Bedeutung.")
        yield from inspect_npx(server.get("args", []))


def main(argv):
    usage = "python3 tools/mcp_pruefung.py DATEI.json|DATEI.toml"
    if argv in (["-h"], ["--help"]):
        print(f"{usage}\n{__doc__}")
        return 0
    if len(argv) == 2 and argv[0] == "--":
        argv = argv[1:]
    elif len(argv) != 1 or argv[0].startswith("-"):
        print(usage, file=sys.stderr)
        return 2
    try:
        servers = read_servers(Path(argv[0]))
        rows = [{"server": number, **row}
                for number, (name, server) in enumerate(servers.items(), 1)
                for row in inspect_server(name, server)]
    except ConfigError as exc:
        rows = [finding("UNGÜLTIG", str(exc))]
    except (OSError, ValueError, RecursionError):
        rows = [finding("UNGÜLTIG", "Die Datei ließ sich nicht lesen oder als JSON bzw. TOML auswerten.")]
    code = max(EXIT_CODES[row["status"]] for row in rows)
    print(json.dumps({"ergebnis": ("EXAKT", "OFFEN", "UNGÜLTIG")[code], "befunde": rows},
                     ensure_ascii=False, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
