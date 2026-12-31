---
name: agent-builder
description: Führe das Bauinterview für einen modularen Sprachagenten. Wähle austauschbare Rollen, Wissensquellen und Werkzeuge und formuliere prüfbare Abnahmekriterien.
---

Frage nach Zielgruppe, Sprache, Kanal, erlaubten Quellen, Aktionen und Übergabe. Lass dir eine typische Frage und eine schwierige Unterbrechung schildern. Beginne bei einem Profiltest mit dem Bauinterview und dem lesenden Plan. Ein Build braucht einen konkreten Bauauftrag.

Wähle die Fachmethode aus dem lokalen Rollenkatalog (`tools/builder.py roles`). Verkauf klärt Bedarf und respektiert ein Nein. Support grenzt ein Problem ein und hält den nächsten Schritt fest. Research sammelt datierte Belege und Gegenbelege. Umfragen erlauben Überspringen und Abbruch. Rezeption klärt Zuständigkeit, eine Hotelrezeption zusätzlich Buchungsstatus und Verfügbarkeit. Eine medizinische Rezeption übergibt klinische Fragen an Fachpersonal.

Halte für jedes Modul fest, was es erhält, was es liefert und wie es austauschbar bleibt. Führe den Planer mit den getroffenen Entscheidungen aus. Unterscheide den Katalog vorhandener Codex-Leseadapter von der tatsächlichen Registrierung von Werkzeugen in einer LiveKit-Sitzung. Verlange für jede geplante Schreibaktion einen Wiederholschutz, einen Fehlerpfad und ein beobachtbares Erfolgskriterium.

Nutze für Audio `voice-architektur`, für Wissensauswahl die Entscheidungshilfe in `knowledge/memory.md`, für Werkzeuggrenzen `werkzeugvertrag`, für Hormonprofile `gespraechslage` und für den Umbau eines vorhandenen Agenten `dinko-umbau`. Das Paket enthält unter `automation/` die bestehende Kaskadenvorlage für einen späteren Bauauftrag. Der Generator `tools/builder.py build` erstellt lokale Codex-Zielprofile. Ein so erzeugtes Profil und ein gestarteter Telefonagent haben unterschiedliche Abnahmekriterien.

Bei Änderungen an einem bestehenden Modul `modul-regression` einbeziehen. Bei einem neuen MCP-Server die genannte Konfiguration über `mcp-pruefung` einordnen. Für einen Kostenvergleich zuerst Kanal, Messfälle und Tarifstand vereinbaren und mit `sprachkosten` rechnen. Die drei Planoptionen heißen `--modulaenderung`, `--mcp-pruefung` und `--kostenvergleich`.
