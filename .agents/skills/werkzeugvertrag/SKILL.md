---
name: werkzeugvertrag
description: Plane und prüfe die Schnittstelle zwischen einem Sprachagenten und einem Dienst wie n8n, Airtable oder LiveKit. Verwende dies bei neuen Anbindungen, Fehlerfällen oder wiederholten Aufrufen.
---

Lies die [lokale ECC-Anleitung für Agentenwerkzeuge](references/agent-harness-construction.md). Sie ist als Text Bestandteil dieses Skills und funktioniert offline.

1. Formuliere eine fachliche Aktion, etwa „Termin lesen“. Lege Eingaben, Antwort, Empfänger, Berechtigung und zuständigen Mandanten fest. Für einen Schreibvorgang eine Bestätigung und einen Wiederholschlüssel vorsehen.
2. Ordne die Schnittstelle ihrem Einsatzort zu. Ein Builder mit lesendem Zugriff auf LiveKit-Räume hat dadurch keine Telefonfunktion, die Termine bucht. Für ein Werkzeug im Anruf prüfe dessen Registrierung am gewählten Einstieg und die sichtbare Wirkung in einem Testkonto.
3. Für n8n vereinbare Webhook-Vertrag, Zeitlimit, Auftragskennung und den Nachweis der abgeschlossenen Aktion. Eine Empfangsbestätigung bestätigt nur den Eingang. Nach einem Timeout bei einer Buchung zuerst den Status derselben Auftragskennung prüfen.
4. Prüfe gültige Antwort, leeres Ergebnis, verweigerten Zugriff, doppelten Auftrag, Timeout und Handoff. Lege je Fall fest, was die anrufende Person hört und was im Fachsystem sichtbar sein muss.
5. Halte im Bauplan fest, welcher Zugriff im Programm vorhanden ist, welchen du im Testkonto geprüft hast und was erst implementiert werden muss. Testdaten auf den jeweiligen Auftrag begrenzen.

6. Lege das Abnahmekriterium vor dem ersten Aufruf fest. Ordne im Test Belege aus Auftrag, Aufruf und Ergebnis einander zu. Beispiel für einen Rückruf: Die Testdatenbank enthält zur Auftragskennung genau einen Eintrag mit dem vereinbarten Zeitpunkt. Nach einer Korrektur denselben Fall erneut prüfen. Für die Konfiguration eines MCP-Servers zusätzlich `mcp-pruefung` verwenden.
