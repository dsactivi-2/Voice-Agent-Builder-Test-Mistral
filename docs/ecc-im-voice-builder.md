# ECC im Codex Voice Agent Builder 1.3.0

Verglichen wurden der ausgewählte Fork `dsactivi-2/ECC` auf `main`, Commit `e6e43109fa6c1226ccdfa479bb968d3fa311b21e`, und das veröffentlichte npm-Paket `ecc-universal@2.2.3`. Die SHA-512-Prüfsumme des vollständigen npm-Archivs stimmt mit dem gespeicherten Integritätswert überein. Die Prüfung las Git-Objekte und Paketdateien. Im ausgewählten Fork gibt es keinen Tag mit der Zeichenfolge 2.2.3, die npm-Metadaten nennen keinen Release-Commit. Der Vergleich bezieht sich deshalb auf die ausgelieferten Release-Dateien. [Geprüfter Commit](https://github.com/dsactivi-2/ECC/tree/e6e43109fa6c1226ccdfa479bb968d3fa311b21e/.codex-plugin) · [Paket 2.2.3](https://www.npmjs.com/package/ecc-universal/v/2.2.3)

| Gegenstand | ECC 2.2.3 | ECC auf dem geprüften `main` |
|---|---|---|
| `.codex-plugin/plugin.json` | Version 2.2.3. Die Kurzbeschreibung nennt 281 Skills. | Bytegleich. Die Zählung der wirklichen Skill-Dateien weicht von der Beschreibung ab. |
| Direkt registrierbare `skills/*/SKILL.md` | 293 | 329. Davon 37 neu, 1 nur im Release, 59 geändert und 233 bytegleich. |
| `.codex-plugin/README.md` | Anleitung für den lokalen Codex-Marktplatz | Ergänzt die Prüfung des aktiven Plugin-Caches, Node-Abhängigkeiten sowie Hinweise zu Codex 0.164.0. |
| Codex-Marktplatz, zwei Plugin-Bilder, MIT-Lizenz | Im Paket enthalten | Bytegleich. Der Marktplatz verweist auf die Projektwurzel. |
| Sitzungsstart | Ein `SessionStart`-Hook lädt über Node den ECC-Bootstrap. | Weiterhin ein Hook. Er berücksichtigt nun u. a. den Claude-Konfigurationspfad und WSL-Pfade. Der vorgelagerte Bootstrap hat Änderungen für Windows und Zeitlimits. Das eigentliche Skript `session-start-bootstrap.js` ist bytegleich. |
| Browser-MCP in `.mcp.json` | `chrome-devtools-mcp@1.10.1` | `chrome-devtools-mcp@1.15.0`. Bei einer getrennten Vollinstallation betrifft das den Zugriff auf einen verbundenen Debug-Browser. |

## Was wir aus ECC einsetzen

| Ausgangspunkt in ECC | Einsatz im Builder | Wie du ihn erkennst |
|---|---|---|
| `module-regression`, dessen Beispielvorlage, und `change-impact` (neu auf main) | `modul-regression` liest lokale Python-Importe und leitet betroffene Module und offene Prüffälle ab. | Bei einem Dinko-Umbau oder mit `plan --modulaenderung`. |
| `mcp-dependency-review` (neu auf main) | `mcp-pruefung` ordnet deklarierte Werkzeugabhängigkeiten in einer ausgewählten JSON- oder TOML-Datei ein. | Bei LiveKit Docs oder mit `plan --mcp-pruefung`. |
| `cost-aware-llm-pipeline` (bytegleich) | `sprachkosten` berechnet Kosten aus deinen Tarifen, Einheiten und Messreihen, einschließlich Telefonie. | Mit `plan --kostenvergleich`. Beispielpreise in der Fixture sind erfunden. |
| `agent-harness-construction` (erweitert) | Das bisherige Release-Original mit MIT-Lizenz bleibt prüfbar. Die deutsche Anleitung `werkzeugvertrag` übernimmt aus main die Vorabdefinition eines fachlich nachweisbaren Ergebnisses. | Ein Buchungsbeleg im Testkonto zeigt mehr als eine Webhook-Empfangsbestätigung. |
| `skill-host-compat` (neu auf main) | Der Profil-Selbsttest vergleicht registrierte Skillnamen, Schlüssel im Anleitungsheader und beide Plugin-Manifeste. Er prüft Beispiele für Bash, sh und zsh auch innerhalb eingerückter Markdown-Listen auf hostspezifische Variablen. | `bash shell/voice-builder.sh selftest` im ausgelieferten Paket. |

**Freigegeben für dieses Profil** sind die ausgewählten Textquellen im beschriebenen Umfang und die eigens getesteten lokalen Umsetzungen. Beim Gesamtkatalog bleibt der Prüfstatus **REVIEW**. Die vollständige Browseranbindung, ECCs Sitzungs-Hook und die zusätzliche ECC-Datenbank für Arbeitsaufträge sind separate Installationsentscheidungen. Die Quellprüfsummen pro Datei liegen im Profil unter `knowledge/ecc-vergleich.json`. Die ECC-MIT-Lizenz (Affaan Mustafa, 2026) liegt bei `werkzeugvertrag/references/ECC-LICENSE`.

## Weitere Wünsche aus dem Bauinterview

| Frage | Vorhandener Einstieg und Grenze |
|---|---|
| „Kann er aus einem Gespräch den nächsten Agenten verbessern?“ | `gespraechstraining` erstellt aus freigegebenen Ausschnitten Übungen für Menschen und Vergleichsfälle für Agentenversionen. Die Abnahme erfolgt an getrennten Fällen. ECCs allgemeiner `eval-harness` deckt verwandte Aufgaben für Coding-Sitzungen ab. |
| „Muss ich Memory oder eine Wissensdatenbank installieren?“ | `voice-architektur`, `knowledge/memory.md` und `wissenstest` vergleichen Sitzungszustand, Dokumentensuche und Beziehungen. Ein Zugriff auf Cognee erfordert den gewählten Dienst. ECCs `unified-memory` dient der Übergabe zwischen Entwicklungswerkzeugen und benötigt ein eigenes Programm. |
| „Kann der Builder n8n, React oder Websuche einsetzen?“ | Der Planer führt n8n, React-Oberfläche, ReAct-Werkzeugschleife, Websuche und Scraping als unterschiedliche Optionen. Es gibt eine mitgelieferte React-Ansicht sowie einen konkreten n8n-Rückrufadapter. Für andere Abläufe legt `werkzeugvertrag` die freizugebenden Quellen, Toolrechte und Abnahmetests fest. |
| „Hilft ein weiterer Skill für Stimme und Ton?“ | Das Profil hat Rollen, Anrede, Gesprächslagen und Hörtests. ECCs `brand-voice` beschreibt Schreibstile für Inhalte und Öffentlichkeitsarbeit. Für Stimme, Unterbrechung und Latenz bleibt ein Test im vorgesehenen Sprachkanal erforderlich. |

## Vergleich wiederholen

Im DS-Scripts-Checkout brauchst du Python ab 3.11, Git, einen lokalen ECC-Checkout mit dem genannten Commit und das Originalarchiv. Im Cloud-Workspace liegt ECC neben DS-Scripts. Für eine lokale Kopie des veröffentlichten Archivs dient der erste Befehl. Der zweite arbeitet vollständig lokal.

```bash
curl --fail --location --output ecc-universal-2.2.3.tgz https://registry.npmjs.org/ecc-universal/-/ecc-universal-2.2.3.tgz
python3 scripts/compare_ecc_plugin.py --repo ../ECC --release ecc-universal-2.2.3.tgz
```

`--details` zeigt abweichende Skillnamen, `--commit` akzeptiert einen anderen vollständigen Git-Commit. Der eingecheckte Standard hält den Stand von Builder 1.3.0 fest. Eine fehlerhafte Prüfsumme beendet den Vorgang. Das Werkzeug schreibt den Vergleich auf die Standardausgabe. Die Archivdatei kann nach der Prüfung wieder entfernt werden.
