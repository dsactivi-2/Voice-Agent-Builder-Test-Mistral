window.voiceBuilderCatalog = {
  "module": {
    "agent.py": "Versioniertes Profil laden und seinen Einstieg unter der Agentenkennung bei LiveKit registrieren.",
    "voice_runtime/__init__.py": "Die importierbaren Module dieser Sprachlaufzeit zusammenfassen.",
    "voice_runtime/factory.py": "Fachprompt, Gesprächssteuerung und freigegebene Werkzeuge zu einem LiveKit-Agenten für den aktuellen Anruf verbinden.",
    "voice_runtime/models.py": "Die Kaskade aus Spracherkennung, Textmodell, Sprachsynthese und Sprachaktivitätserkennung mit der gewählten Stimme erstellen.",
    "voice_runtime/language.py": "Gesprächssprache, Anrede, Begrüßung und Bestätigungssatz pro Sprachvariante bereitstellen.",
    "voice_runtime/prompts.py": "Identität, Fachmethode, Produkt, Ziel, Sprache und Aktionsregeln in den wirksamen Gesprächsprompt einsetzen.",
    "voice_runtime/knowledge.py": "Freigegebene Wissensquellen samt Dateinamen aus dem Profil in das Gespräch einbringen.",
    "voice_runtime/lookup.py": "Optional dieselbe lokale Quellensuche wie das Codex-Fachprofil für die registrierte LiveKit-Funktion lookup_knowledge verwenden.",
    "voice_runtime/state.py": "Für jede Sitzung einen eigenen Zustand und bei Bedarf das gewählte Hormonprofil initialisieren.",
    "voice_runtime/tools.py": "Angefragte Sprachwerkzeuge prüfen und die erlaubten Aktionen an diesen Anruf binden.",
    "voice_runtime/callback.py": "Optional einen bestätigten Rückruf für den serverseitig zugeordneten Mandanten und Lead an n8n übertragen.",
    "voice_runtime/lifecycle.py": "Beim Anruf Sitzung und Agent erzeugen, mit dem LiveKit-Raum verbinden und die konfigurierte Begrüßung auslösen."
  },
  "anbindungen": {
    "airtable": "Codex-Leseadapter · Datensatz-IDs der ersten Seite lesen",
    "grafana": "Codex-Leseadapter · Sichtbare Dashboards suchen",
    "livekit": "Codex-Leseadapter · Aktive Räume auflisten",
    "wissen-nachschlagen": "Werkzeug für Codex-Profil und Sprachvorlage · Wissensabschnitte aus den freigegebenen Quelldateien samt Beleg abrufen. Dieselbe Frage im Codex-Profil und im registrierten Sprachwerkzeug lookup_knowledge vergleichen.",
    "n8n": "Planungsoption · Für allgemeine n8n-Abläufe Eingabe, Antwort, Berechtigung, Timeout und Wiederholschutz vereinbaren. Für einen bestätigten Rückruf gibt es den speziellen Vorlagenadapter n8n-callback.",
    "n8n-callback": "Optionales Werkzeug der Sprachvorlage · Einen bestätigten Rückruf pro eindeutig zugeordnetem Lead testen. Vorgegebenen Mandanten, Dispatch-Metadaten, Webhook und Datenbank des Testsystems prüfen.",
    "websuche": "Planungsoption · Freigegebene Suchquelle, Zeitbudget, Beleg-URL und Verhalten bei fehlenden Treffern festlegen.",
    "scraping": "Planungsoption · Zugelassene Quellseiten, Abrufintervall, Aktualität, erlaubte Nutzung und Entfernen veralteter Inhalte dokumentieren.",
    "graph-memory": "Planungsoption · Adapter wie Cognee gegen die vorhandene Suche bewerten. Datenmodell, Herkunft der Beziehungen, Zugriff und Löschung im Test nachweisen.",
    "react": "Planungsoption · Für eine Bedienoberfläche in React die konkreten Aufgaben, Benutzerrechte und den API-Vertrag festlegen.",
    "react-agent": "Planungsoption · Für eine ReAct-Werkzeugschleife erlaubte Aktionen, maximale Schritte und Übergabe nach einem Fehler festlegen.",
    "livekit-docs": "Planungsoption · Passende SDK-Version und Dokumentationsquelle festhalten. Verfügbarkeit und Zugang zum Docs-MCP beim Betreiber prüfen."
  },
  "pruefwerkzeuge": {
    "modul-regression": "bash shell/voice-builder.sh modulpruefung voice_runtime/lookup.py",
    "mcp-pruefung": "bash shell/voice-builder.sh mcp-pruefung fixtures/mcp-pruefung/beispiel.json",
    "sprachkosten": "bash shell/voice-builder.sh sprachkosten fixtures/sprachkosten/vergleich.json"
  }
};
