"""Lesezugriffe für ein vom Agent Builder erzeugtes Codex-Profil."""
import argparse
import asyncio
import json
import os
from pathlib import Path
import re
import sys
from urllib.error import HTTPError
from urllib.parse import urlsplit, quote
from urllib.request import build_opener, HTTPRedirectHandler, Request


CATALOG = {
    "airtable": ("Datensatz-IDs der ersten Seite lesen", ("AIRTABLE_TOKEN", "AIRTABLE_BASE_ID", "AIRTABLE_TABLE_ID")),
    "grafana": ("Sichtbare Dashboards suchen", ("GRAFANA_URL", "GRAFANA_TOKEN")),
    "livekit": ("Aktive Räume auflisten", ("LIVEKIT_URL", "LIVEKIT_API_KEY", "LIVEKIT_API_SECRET")),
}
LIVEKIT_REQUIREMENT = "livekit-api==2.1.0"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def endpoint(value, schemes):
    parts = urlsplit(value)
    if parts.scheme not in schemes or not parts.hostname or parts.username or parts.password or parts.query or parts.fragment:
        raise ValueError("Dienstadresse prüfen: verschlüsselte URL ohne Zugangsdaten, Query oder Fragment angeben.")
    return value.rstrip("/")


def request_json(url, token):
    request = Request(url, headers={"Authorization": "Bearer " + token, "Accept": "application/json"})
    with build_opener(NoRedirect).open(request, timeout=10) as response:
        return json.load(response)


async def rooms():
    try:
        from livekit import api
    except ImportError as exc:
        raise ValueError("LiveKit-Bibliothek fehlt. requirements-connectors.txt in einer virtuellen Umgebung installieren.") from exc
    url = endpoint(os.environ["LIVEKIT_URL"], {"wss", "https"})
    async with api.LiveKitAPI(url, os.environ["LIVEKIT_API_KEY"], os.environ["LIVEKIT_API_SECRET"]) as client:
        result = await asyncio.wait_for(client.room.list_rooms(api.ListRoomsRequest()), timeout=10)
        return [room.name for room in result.rooms]


def read(service):
    missing = [key for key in CATALOG[service][1] if not os.environ.get(key)]
    if missing:
        raise ValueError("Umgebungsvariablen fehlen: " + ", ".join(missing))
    if service == "livekit":
        return asyncio.run(rooms())
    if service == "grafana":
        url = endpoint(os.environ["GRAFANA_URL"], {"https"})
        rows = request_json(url + "/api/search?type=dash-db&limit=20", os.environ["GRAFANA_TOKEN"])
        if not isinstance(rows, list):
            raise ValueError("Unerwartete Grafana-Antwort.")
        return [{"uid": row["uid"], "title": row["title"]} for row in rows]
    base, table = (os.environ[key] for key in ("AIRTABLE_BASE_ID", "AIRTABLE_TABLE_ID"))
    if not re.fullmatch(r"app[A-Za-z0-9]+", base) or not re.fullmatch(r"tbl[A-Za-z0-9]+", table):
        raise ValueError("Airtable benötigt eine Base-ID (app…) und Tabellen-ID (tbl…).")
    url = f"https://api.airtable.com/v0/{quote(base)}/{quote(table)}?pageSize=20"
    rows = request_json(url, os.environ["AIRTABLE_TOKEN"])["records"]
    if not isinstance(rows, list):
        raise ValueError("Unerwartete Airtable-Antwort.")
    return [row["id"] for row in rows]


def main():
    enabled = json.loads(Path(__file__).with_name("profile.json").read_text(encoding="utf-8"))["connectors"]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["check", "read"])
    parser.add_argument("service", nargs="?", choices=enabled)
    args = parser.parse_args()
    if args.action == "read" and not args.service:
        parser.error("Für read einen Connector auswählen.")
    failed = False
    for service in [args.service] if args.service else enabled:
        try:
            values = read(service)
            result = {"connector": service, "status": "ok", "anzahl": len(values)}
            if args.action == "read":
                result["daten"] = values
        except Exception as exc:
            failed = True
            if isinstance(exc, HTTPError):
                reason = f"HTTP {exc.code}"
            elif isinstance(exc, ValueError) and type(exc) is ValueError:
                reason = str(exc)
            else:
                reason = f"{type(exc).__name__}: Dienstadresse, Rechte, Antwortformat und Netzwerk prüfen."
            result = {"connector": service, "status": "fehler", "grund": reason}
        print(json.dumps(result, ensure_ascii=False))
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
