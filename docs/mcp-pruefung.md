# MCP-Konfiguration des Voice-Agent-Builders prüfen

**Stand 1.3.0.** Das Model Context Protocol (MCP) verbindet den Builder mit Werkzeugen und Datenquellen. Der Prüfer liest eine ausdrücklich gewählte Datei und zeigt dir für jeden Server, ob seine Deklaration die direkte Paketversion festlegt. Das hilft beispielsweise bei der Freigabe eines Dokumentationsdienstes für die Entwicklung eines Sprachagenten.

## Mit dem Beispiel beginnen

Du brauchst Python 3.11 oder neuer. Die Python-Standardbibliothek genügt. Führe die Befehle im entpackten Profil aus. Im DS-Scripts-Checkout wechsle zuvor nach `plugins/ds-agent-builder/`.

```bash
python3 -B tools/mcp_pruefung.py fixtures/mcp-pruefung/beispiel.json
```

Das Beispiel ist synthetisch. Server 1 legt eine Einzelversion fest. Server 2 verwendet den Tag `beta`, den der Paketveröffentlicher verschieben kann. Server 3 verwendet eine URL. Server 4 nennt ein lokales Python-Programm. Das Gesamtergebnis lautet `OFFEN`, der Exitcode ist 1. Ein Exitcode ist die Zahl, mit der das Programm das Ergebnis an die Shell meldet.

Für eine eigene Konfiguration gib den tatsächlichen Dateipfad an. Die Shell des Builders ruft denselben Prüfer auf.

```bash
bash shell/voice-builder.sh mcp-pruefung ./config.toml
python3 -B tools/mcp_pruefung.py ./.mcp.json
```

## Eingabe und Zuordnung zur Datei

JSON-Dateien mit Endung `.json` verwenden genau eine oberste Servertabelle unter `mcpServers` oder `servers`. In einer Codex-Datei mit Endung `.toml` liest der Prüfer die Tabelle `mcp_servers`. Andere allgemeine Client-Einstellungen dürfen daneben stehen. Ein minimales Codex-Beispiel sieht so aus.

```toml
[mcp_servers.terminhilfe]
command = "npx"
args = ["--yes", "@beispiel/terminhilfe@1.4.2"]

[mcp_servers.dokumentation]
url = "https://doku.example.invalid/mcp"
```

Der JSON-Bericht verweist über `server` auf die Reihenfolge in der gelesenen Tabelle. Die Zählung beginnt bei 1. Das optionale Feld `argument` ist der Listenindex in `args` und beginnt bei 0. Im Beispiel zeigt `server: 1, argument: 1` auf das zweite Argument der Terminhilfe. Dadurch kannst du den Befund direkt in deiner Datei prüfen. Der Bericht enthält ausschließlich Positionen, feste Meldungen und Statuswerte. Die Prüfung berücksichtigt auch als deaktiviert deklarierte Einträge.

## Befunde lesen

| Status | Bedeutung und nächster Schritt |
|---|---|
| `EXAKT` | Der direkte npx-Paketbezug nennt eine vollständige Einzelversion, etwa `@beispiel/terminhilfe@1.4.2`. Gleiche sie mit dem geprüften Paketstand ab. |
| `BEWEGLICH` | Der Versionszusatz fehlt oder die Konfiguration verwendet einen npm-Tag wie `beta` oder einen Bereich wie `^1.4.0`. Ermittle die vom Team geprüfte Einzelversion und wiederhole die Prüfung nach der Änderung. |
| `MANUELL` | Bei einem URL-Dienst prüfe Betreiber, Berechtigungen und bereitgestellte Version. Bei anderen Startbefehlen, Paketquellen oder zusätzlichen Client-Feldern prüfe die Quelle und den konkreten Aufruf. |
| `UNGÜLTIG` | Der Prüfer kann Datei, Servertabelle oder Eintrag im unterstützten Format nicht auswerten. Ein Eintrag braucht genau einen Startbefehl oder eine URL. Behebe die gemeldete Ursache und führe den Befehl erneut aus. |

Der Prüfer erkennt `npx` und `npx.cmd` mit einem direkt genannten Paket sowie die Paketoptionen `-p PAKET`, `--package PAKET` und `--package=PAKET`. Mehrere Paketoptionen erhalten einzelne Befunde. `-y`, `--yes` und die Optionsgrenze `--` werden berücksichtigt. Argumente nach dem Programmnamen gehören zum Programm. Weicht dessen Name bei expliziten Paketoptionen von allen angegebenen Paketnamen ab, bleibt seine Zuordnung offen. Auch lokale Pfade, Shell-Aufrufe, alternative Paketmanager und unbekannte Optionen benötigen eine manuelle Prüfung.

Das Gesamtergebnis `EXAKT` mit Exitcode 0 setzt ausschließlich exakte Befunde voraus. `OFFEN` mit Exitcode 1 meldet mindestens einen beweglichen oder manuell zu prüfenden Bezug. `UNGÜLTIG` mit Exitcode 2 hat Vorrang. Auch eine leere, unbekannte oder mehrdeutige Servertabelle ergibt Exitcode 2. Ist die Datei lesbar und ihre Tabelle erkennbar, stehen neben fehlerhaften Einträgen auch die Befunde der übrigen Server im Bericht.

## Grenzen und Rücknahme

Die Prüfung liest die gewählte UTF-8-Datei offline. Sie installiert keine Pakete und startet keine angegebenen Befehle. Geprüft wird die deklarierte direkte Version. Für Paketinhalt, weitere Abhängigkeiten, die tatsächlich laufende Version, Zugriffsrechte und Funktion im Anruf brauchst du zusätzliche Belege. Der Prüfer schreibt ausschließlich ins Terminal. Eine Rücknahme entfällt. Eine von dir bearbeitete Konfiguration kannst du anhand ihres vorherigen Stands zurücksetzen.

Die Auswertungsmethode stammt aus der für diesen Builder ausgewählten ECC-Fassung. Im Skillordner liegt der Lizenzverweis unter `../werkzeugvertrag/references/ECC-LICENSE`. [ECC-Quelle am geprüften Commit](https://github.com/dsactivi-2/ECC/blob/e6e43109fa6c1226ccdfa479bb968d3fa311b21e/skills/mcp-dependency-review/SKILL.md)
