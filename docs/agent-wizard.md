# Agenten-Wizard 1.3.2 für die modulare LiveKit-Kaskade

Der Wizard setzt ein vereinbartes Voice-Profil in einen versionierten Build um. Bei dieser Kaskade wandelt ein Modell Sprache in Text um, ein Textmodell führt das Gespräch und ein drittes Modell spricht die Antwort mit der ausgewählten Stimme. `python3 automation/agent_wizard.py --help` zeigt die Befehle. Im DS-Scripts-Checkout bietet `python3 automation/wizard.py` ein interaktives Menü. Zum lokalen Bauen brauchst du Python ab 3.11 auf Linux oder macOS. Für einen Lauf des erzeugten Workers gelten die in `requirements.txt` festgehaltenen SDK-Versionen.

## Fachprofil aus dem Builder übernehmen

Mit `new --from-profile` wählst du den Versionsordner eines vorhandenen Codex-Fachprofils oder dessen `profile.json`. Das gilt auch für die Profile des Builders 1.0 und 1.1. Der Wizard übernimmt Name, Ziel, Fachrolle, Fachmethode und die in `sources` aufgeführten Markdown- und Textdateien aus `wissen/`. Im Voice-Profil stehen die Inhalte mit ihren Dateinamen unter `knowledge_sources`. Das Modell erhält sie zusammen mit der Fachmethode bei jedem Anruf. Änderungen im ursprünglichen Ordner erfordern einen neuen Import. Fehlende, doppelte und verlinkte Quelldateien führen beim Import zu einer Fehlermeldung.

Das folgende Beispiel gilt für ein bereits vorhandenes Fachprofil. Trage die gewählte Produktbezeichnung sowie die im eigenen LiveKit-Projekt freigeschalteten Modelle und die Stimme ein.

```bash
python3 automation/agent_wizard.py new --id empfang \
  --from-profile '<Fachprofil-Versionsordner>' --product '<Produkt>' \
  --language de --address Sie --style 'klar und zugewandt' \
  --stt '<Anbieter/Modell>' --llm '<Anbieter/Modell>' --tts '<Anbieter/Modell:Stimme>'
python3 automation/agent_wizard.py check --id empfang
python3 automation/agent_wizard.py build --id empfang
```

Wenn du für Deutsch keine separate Persona angibst, verwendet der Wizard die gewählte Fachrolle als Persona. Mit `--persona` kannst du sie im selben Schritt festlegen. Für Englisch wählst du `--language en --address you` und gibst die passende Persona an. Ohne deklarierte Quellen ergänze `--knowledge DATEI`. Beim Erstimport eines Fachprofils mit Quellen fügt diese Option weiteres Wissen hinzu. Bei einem späteren Wissens- oder Produktwechsel im Voice-Profil ersetzt sie das bisherige Wissen. Das Modellbriefing umfasst bis zu 16.000 Zeichen Wissen einschließlich Quellenkennzeichnungen. Verwende dafür freigegebene Daten.

`tools_requested` wird gegen die verfügbaren Sprachwerkzeuge geprüft. Ein Wunsch ohne Adapter und Codex-Leseadapter wie `grafana`, `airtable` oder `livekit` führen mit Namen und Ursache zum Abbruch.

- Mit `--tool wissen-nachschlagen` registriert der Worker `lookup_knowledge(query)`. Das Werkzeug durchsucht die freigegebenen Quellen dieses Profils und gibt Textstellen mit Quellenangabe zurück. Der Codex-Aufruf verwendet dieselbe Suchfunktion.
- Für einen freigegebenen Rückruf wähle `--tool n8n-callback --tenant-id <Mandant>`. Steht `n8n-callback` bereits im Fachprofil, ergänze nur `--tenant-id`. Der Worker registriert `request_callback`. Bei der Ausführung verbindet der Adapter die konfigurierte Mandantenkennung mit der serverseitigen Zuordnung aus `ctx.job.metadata`. Erst der Werkzeugstatus `recorded` bestätigt den Eintrag. Der Vertrag und die Variablennamen für den Betrieb stehen in der [Rückrufanleitung](n8n-rueckruf.md).
- Gib `--tool` mehrfach an, um beide Werkzeuge zu wählen. Bei `edit` ersetzen die ausgewählten Werkzeuge die vorherige Liste. `--no-tools` leert sie.

## Module auswählen und austauschen

| Aufgabe | Profil oder Option | Auswirkung beim Anruf |
|---|---|---|
| Fachidentität | `--name`, `--persona`, `--role`, `--method` | Name, Persona und die vereinbarte Fachmethode erscheinen im Gesprächsprompt. Fachrolle und Methode bilden ein Paar. |
| Gesprächsführung | `--style`, `--product`, `--goal`, `--greeting` | Der Prompt beschreibt den konkreten Auftrag. Die optionale Begrüßungsanweisung steuert die erste Äußerung. |
| Sprache und Stimme | `--language`, `--address`, `--stt`, `--llm`, `--tts` | Deutsch und Englisch haben eigene Anrede, Begrüßung und Rückrufbestätigung. Der Worker setzt Sprache und Stimme auf den Inference-Adaptern. Ein regionaler STT-Code wie `:de-CH` bleibt erhalten. |
| Gesprächslage | `--gespraechsrolle aus`, `verkauf`, `support`, `recruiting` oder `--hormonprofil DATEI` | Jede Sitzung bekommt einen eigenen Zustand. Die mitgelieferten deutschen Rollen registrieren `update_hormones`. Ein individuelles TOML-Profil bestimmt selbst die zulässigen Situationen und den Toolnamen. |
| Wissen und externe Aktionen | `--from-profile`, `--knowledge`, `--tool` | Der Agent erhält die freigegebenen Quellen und nur die Werkzeuge der gewählten Konfiguration. |

Das Containerimage nutzt Python 3.13 für das Hormon-Wheel und das Silero-Sprachaktivitätsmodell. Beim Bau einer aktiven Gesprächsrolle prüft der Wizard die Kopieranweisung für das Wheel. Scheitert das Laden des Rollenprofils, die Erweiterung des Prompts oder die Bindung an den Agenten, protokolliert der Worker eine Warnung. Der betroffene Anruf startet mit dem Fachprompt und den freigegebenen Werkzeugen für Wissen und Rückrufe. Der nächste Anruf erhält einen eigenen Zustand und lädt die Gesprächsrolle erneut. Fehler in Pflichtangaben wie Wissen oder Mandant für Rückrufe meldet der Worker beim Start. Seine `profile.json` kann in UTF-8 mit oder ohne Byteordnungsmarkierung (BOM) gespeichert sein.

Die [Modulübersicht](../automation/voice_template/modules.json) nennt für jede Python-Datei ihren Zweck. `agent.py` registriert den LiveKit-Einstieg. `lifecycle.py` startet den Anruf. `factory.py` setzt den wirksamen Agenten aus Sprache, Prompt, Wissen, Zustand und Tools zusammen. `models.py` erstellt die Sitzung mit den ausgewählten Modelladaptern. Für eine weitere Sprache wie Bosnisch ergänze in `language.py` den Sprachcode, die Anrede, die Begrüßung und den Bestätigungswortlaut. Falls der Rückruf dort angeboten werden soll, ergänze den zugehörigen Bestätigungsnachweis in `callback.py`. Prüfe mit einem passenden Profil die Inference-Modelle, Fachsprache und Begrüßung. Für Gesprächslage braucht diese Sprache ein passendes Hormonprofil.

Neue Voice-Profile verwenden Formatversion 2. Der Wizard liest auch bestehende Voice-Profile mit dem bisherigen Feld `knowledge`. Ohne Sprachfeld behalten diese Profile die Sprachauswahl ihrer Modellkennungen und die deutsche Ansprache. Bei `new --from-profile` oder `edit` lassen sich einzelne Module ändern. Für die lokale Prüfung eines individuellen Hormonprofils installiere das im Vorlagenordner mitgelieferte Wheel `voice_hormones-0.3.1-py3-none-any.whl`. Das gewählte individuelle Profil muss zur Gesprächssprache passen. Bei eingeschalteter Gesprächslage enthält der Build dieses Wheel in Version 0.3.1 aus dsactivi-2/voice-hormones (Commit `8fd13d6`).

## Versionierung, Betrieb und Rücknahme

`--root ORDNER` wählt die Projektablage. Der Standard ist `voice-projects/`. Der Wizard legt das bearbeitbare Profil unter `profiles/` und jeden Build unter `builds/ID/INHALTSKENNUNG/` ab. In der Kennung stecken das Profil mit Wissen, die ausgelieferten Python-Module, Dockerfile, Paketliste und bei Bedarf das Wheel. Ein erneuter Bau prüft auch die Unterordner auf Änderungen. Bei deaktiviertem Rückruf fehlt das Callback-Modul im Build. Bei `edit` baut der Wizard vor dem Ersetzen die bisherige Profilfassung. Früher erzeugte Build-Ordner bleiben für die Rückkehr verfügbar.

Frühere Voice-Profile konnten unerfüllte Toolwünsche oder reine Codex-Leseadapter enthalten. `edit --id ID --no-tools` entfernt diese Wünsche auf deine ausdrückliche Auswahl. Falls das alte Profil heute die Prüfung nicht besteht, archiviert der Wizard dessen Originaldatei unter `profiles/history/ID/` und meldet den Grund. Bereits erzeugte Builds dieser Fassung bleiben erhalten.

`check` prüft das Profil lokal. Die Verfügbarkeit von Modell und Stimme lässt sich im Inference-Katalog des Zielprojekts prüfen. Sprachqualität, erreichbare Dienstkonten und eine verbindliche Rückrufquittung benötigen einen gesonderten Test im freigegebenen Zielsystem. [LiveKit-Inference-Katalog](https://docs.livekit.io/agents/models/inference/)

Für den Deploy (die Veröffentlichung des Workers) brauchst du die offizielle LiveKit-CLI `lk` und Zugriff auf das benannte Cloud-Projekt. Richte den Projektalias ein und melde dich bei Bedarf über `python3 automation/agent_wizard.py login` an. `deploy --id empfang --project staging` zeigt zuerst die Vorschau. Nur mit `--apply` führt der Wizard `lk agent create` beziehungsweise bei vorhandener Projektbindung `lk agent deploy` aus. Er übergibt dabei die komplette geprüfte Verzeichnisstruktur einschließlich der Runtime-Module.

Unter `deployments/PROJEKT/ID/` liegen Projektbindung und zuletzt übertragener Build. Sichere die `livekit.toml`. Nach einer unbestätigten Erstanlage fordert der Wizard zur Klärung der Registrierung auf. Für eine Rückkehr kopiere den gewünschten früheren Build mit allen Unterordnern und der passenden `livekit.toml` in einen separaten Arbeitsordner. Von dort lässt er sich erneut mit `lk agent deploy` übertragen. Das Löschen eines lokalen Builds beendet einen laufenden Cloud-Agenten nicht. Für den Betrieb auf einem eigenen Server enthält der Build ein Dockerfile. Fehler und Exitcode erscheinen im Terminal, das private Ereignisprotokoll liegt standardmäßig unter `~/.ds-wizard/events.jsonl`.
