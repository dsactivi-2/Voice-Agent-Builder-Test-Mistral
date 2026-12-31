#!/usr/bin/env bash
set -eu
profile_dir=$(cd "$(dirname "$0")/.." && pwd -P)
python_bin=${VOICE_BUILDER_PYTHON:-python3}
command -v "$python_bin" >/dev/null || { echo "Python 3.11 oder neuer installieren oder VOICE_BUILDER_PYTHON setzen." >&2; exit 1; }
case "${1:-hilfe}" in
  start)
    shift
    command -v codex >/dev/null || { echo "Codex CLI fehlt. Installiere sie und melde dich mit codex login an." >&2; exit 1; }
    if [[ ! -d "$profile_dir/.agents/skills" ]]; then
      echo "Für start die versionierte Profil-ZIP entpacken. Dort liegen die von Codex erkannten Projekt-Skills." >&2
      exit 1
    fi
    exec codex -C "$profile_dir" "$@"
    ;;
  plan|selftest|module|ansicht)
    exec "$python_bin" -B "$profile_dir/tools/voice_builder.py" "$@"
    ;;
  rollen|connectoren)
    if [[ $1 == rollen ]]; then action=roles; else action=connectors; fi
    shift
    exec "$python_bin" -B "$profile_dir/tools/builder.py" "$action" "$@"
    ;;
  wizard)
    shift
    exec "$python_bin" -B "$profile_dir/tools/template_source.py" "$@"
    ;;
  training|wissenstest|modulpruefung|mcp-pruefung|sprachkosten)
    case "$1" in
      training) tool=gespraechstraining ;;
      mcp-pruefung) tool=mcp_pruefung ;;
      *) tool=$1 ;;
    esac
    shift
    exec "$python_bin" -B "$profile_dir/tools/$tool.py" "$@"
    ;;
  hilfe|-h|--help)
    echo "Codex Voice Agent Builder"
    echo "  start [Auftrag]       Lokales Codex-Profil öffnen"
    echo "  selftest              Builder ohne Anmeldung testen"
    echo "  plan --help           Bauinterview und Modulwahl vorbereiten"
    echo "  module                Quelldateien der Sprachvorlage mit Zweck anzeigen"
    echo "  wizard --help         Vorlagen-Wizard für einen späteren Bauauftrag"
    echo "  ansicht [--port N]    Modulkatalog und Prüfberichte im lokalen Browser ansehen"
    echo "  rollen | connectoren  Gemeinsame Rollen und Codex-Leseadapter anzeigen"
    echo "  training --help       Transkripte für Coaching und Agententests auswerten"
    echo "  modulpruefung DATEI   Python-Module und offene Prüffälle für eine Änderung ermitteln"
    echo "  mcp-pruefung DATEI    Lokale MCP-Konfiguration auf Versionsbindung prüfen (JSON/TOML)"
    echo "  sprachkosten DATEI    Gesprächskosten aus Messwerten und eigenen Tarifen vergleichen"
    echo "  wissenstest --help    Wissensabruf an einem festen Fragensatz messen"
    ;;
  *) echo "Unbekannter Befehl: $1. Mit hilfe die verfügbaren Befehle anzeigen." >&2; exit 2 ;;
esac
