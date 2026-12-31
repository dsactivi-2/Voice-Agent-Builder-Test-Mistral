# Arbeitsstand des Codex Voice Agent Builders · 1.3.0

| Punkt | Stand und Beleg | Nächster Schritt und Zuständigkeit |
|---|---|---|
| ECC-01 · Versionsvergleich | Abgeschlossen für ECC `main@e6e43109fa6c` und npm 2.2.3. Dateivergleich, Quellprüfsummen und Katalogzählung stehen im [Herkunftsnachweis](knowledge/ecc-vergleich.json). | Bei der nächsten Übernahme vergleicht die Profilpflege den gewählten Commit erneut. Das Verfahren steht in [ADR-0003](decisions/ADR-0003-ecc-builder-skills.md). |
| VOICE-06 · Moduländerungen | Der Builder ermittelt betroffene Python-Module und nennt die offenen Prüffälle. Der Selbsttest verwendet die mitgelieferte Sprachvorlage. | Beim konkreten Umbau führt der Entwickler die relevanten Tests und den betroffenen Gesprächsfall durch und trägt das Ergebnis beim Zielprojekt ein. |
| VOICE-07 · MCP | Der eingebaute Mischfall enthält feste und bewegliche Abhängigkeiten sowie einen manuell zu prüfenden Dienst. Der Selbsttest erwartet einen Prüfhinweis. | Der Betreiber prüft die eigene Konfiguration. Die Registrierung der Werkzeuge und ihre tatsächlichen Berechtigungen prüft er im Testkonto. |
| VOICE-08 · Sprachkosten | Zwei synthetische Messreihen zeigen Kosten pro Versuch und erfolgreichem Gespräch. | Für die Anbieterwahl verwendet der Betreiber dieselben Gesprächsfälle, eigene Tarife und gemessenen Verbrauch. Hörprobe und Aufgabenerfolg ergänzen den Kostenvergleich. |
| VOICE-09 · Fachliche Live-Abnahme | Offen für den jeweils beauftragten Use Case. Zum Profil gehören lokale Beispiele. | Erst mit freigegebenem Testkonto, Ziel und Kanal weist der Betreiber z. B. einen vollständigen n8n-Rückruf im Zielsystem und den hörbaren Gesprächsverlauf nach. |
