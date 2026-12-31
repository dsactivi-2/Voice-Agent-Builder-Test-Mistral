# Codex Voice Agent Builder · 1.3.5

Öffne dieses Profil, wenn du einen Sprachagenten planen, eine Vorlage umbauen oder Gesprächsqualität vergleichen möchtest. Codex übernimmt die Rolle des Builders. Der Ordner enthält seine Instruktionen, neun Skills, ausführbare Werkzeuge, die modularen Vorlagen und eine lokale React-Ansicht.

## In deinem Terminal anfangen

Lade die ZIP dieser Version aus DS-Scripts herunter und entpacke sie. Auf dem Mac genügt ein Doppelklick im Finder. Wenn dein Browser bereits entpackt hat, verwende direkt den neuen Ordner. Öffne darin ein Terminal. Für den Selbsttest brauchst du Python 3.11 oder neuer. Die interaktive Unterhaltung braucht außerdem die Codex CLI und deine Anmeldung.

```bash
bash shell/voice-builder.sh selftest
bash shell/voice-builder.sh start
```

Bei der ersten Anmeldung führe `codex login` aus. Wenn Codex nach dem Projektvertrauen fragt, wähle den entpackten Builder-Ordner. Gib im Chat zum Beispiel ein:

> Nutze den Skill agent-builder. Führe mit mir das Bauinterview für eine Hotelrezeption. Frag, was beim Unterbrechen passieren soll und wie wir freie Zimmer prüfen würden. Zeige mir am Ende den Bauplan. Heute möchte ich nur den Builder testen.

Der erste Befehl prüft die mitgelieferten Dateien und einen echten Aufruf des lokalen Planers. Der zweite öffnet Codex im Profilordner, auch wenn du das Skript von einem anderen Arbeitsordner aufrufst. Die Datei `AGENTS.md` bestimmt seine Rolle. Unter `.agents/skills/` liegen seine neun Fähigkeiten. Beende die Sitzung mit `/exit`. Mehrere Versionen lassen sich in getrennten Ordnern behalten.

### Kurzname im Mac-Terminal

Wenn du den Builder unter `~/AI Agent runs/CodexAgents/` entpackt hast, trage die folgende Zeile in deine zsh-Startdatei `${ZDOTDIR:-$HOME}/.zshrc` ein. Ersetze dort einen vorhandenen Eintrag für `voice-builder`, wenn du auf diese Version umsteigen möchtest.

```zsh
alias voice-builder='bash "$HOME/AI Agent runs/CodexAgents/Codex-Voice-Agent-Builder-1.3.5/shell/voice-builder.sh" start'
```

Übernimm den Eintrag im bereits geöffneten Terminal und starte den Builder. `type voice-builder` zeigt dir zur Kontrolle den hinterlegten Befehl.

```zsh
source "${ZDOTDIR:-$HOME}/.zshrc"
type voice-builder
voice-builder
```

## Wo du was findest

| Bestandteil | Pfad im entpackten Profil | Aufgabe |
|---|---|---|
| Instruktionen des Builders | `AGENTS.md`, `CLAUDE.md` | Bauauftrag klären und Entscheidungen dokumentieren |
| Voice-spezifischer Planungseinstieg | `tools/voice_builder.py` | Audioarchitektur, Module, Wissensbedarf und Anbindungen auswählen |
| Profilgenerator für acht Rollen | `tools/builder.py` | Gemeinsamer Generator für einzelne Codex-Zielprofile, Versionsvergleich und Dinko-Inspektion |
| Shell-Befehle | `shell/voice-builder.sh` | Start, Selbsttest, Plan, Module, Rollen, Connectoren und lokale Prüfwerkzeuge |
| Skills | `.agents/skills/` | Bauinterview, Audioarchitektur, Werkzeugverträge, Gesprächslagen, Dinko-Umbau sowie Gesprächstraining, Modulprüfung, MCP-Prüfung und Sprachkosten |
| Modulprüfung, MCP-Prüfung und Kostenvergleich | `tools/modulpruefung.py`, `tools/mcp_pruefung.py`, `tools/sprachkosten.py` | Änderungen eingrenzen, Abhängigkeiten prüfen und Gesprächskosten berechnen |
| Arbeitsstand und Architekturentscheidungen | `ISSUES.md`, `decisions/ADR-0003-ecc-builder-skills.md`, `docs/ADR-0002-voice-builder.md` | Erledigte Schritte und noch nötige Abnahmen wiederfinden |
| Wissen | `knowledge/` | Fachmethoden, Memory-Auswahl und Planungsoptionen |
| Plugin | `.codex-plugin/plugin.json` | Codex-Plugin mit Anzeigenamen **Codex Voice Agent Builder** und bestehender Kennung `ds-agent-builder` |
| Austauschbare Sprachvorlage | `automation/voice_template/` | `modules.json` ordnet jede Python-Datei ihrer Aufgabe zu. Der Wizard setzt die Auswahl zusammen. |
| Prüfberichte und Werkzeugrechte | `oberflaeche/index.html` | Im Browser öffnen, Module ansehen, zwei lokale JSON-Berichte laden und geänderte Werte vergleichen |

Zum Wiederfinden auf GitHub liegen der gemeinsame Generator und der spezialisierte Voice-Einstieg auf derselben Ebene unter `plugins/ds-agent-builder/tools/`. Jede erzeugte Profilversion hat ihren eigenen Ausgabeordner. Der Generator selbst führt keine Sammlung deiner persönlichen Profile.

## Was du ausprobieren kannst

```bash
bash shell/voice-builder.sh hilfe
bash shell/voice-builder.sh module
bash shell/voice-builder.sh plan --role hotel --channel telefon --wissen dokumente --prioritaet sprechfluss --integration n8n-callback --training
bash shell/voice-builder.sh training ableiten fixtures/gespraechstraining/lernset.json
bash shell/voice-builder.sh wizard --help
bash shell/voice-builder.sh wissenstest pilot --satz A
```

Der Planer gibt seine Entscheidungen im Terminal aus. Für eine Beratung, einen Verkauf oder eine Umfrage lassen sich Rolle, Wissen, Anrede, Stimme und Werkzeuge unabhängig planen. Die LiveKit-Kaskade ist als Vorlage vorhanden. Native Realtime-Varianten mit GPT oder Gemini sind Vergleichskandidaten. Die Qualität entscheidet sich im Hörtest mit deinem Kanal, deiner Sprache und deinem Testkonto.

Mit `wissen-nachschlagen` verwenden das generierte Textprofil und die Sprachvorlage dieselbe lokale Suchfunktion. Sie liefert zum Beispiel zur Frage nach dem Frühstück einen Absatz und seine Quelldatei. Beim Import eines bestehenden Fachprofils meldet der Voice-Wizard ausdrücklich angefragte Werkzeuge, für die ihm eine passende Sprachfunktion fehlt. `n8n-callback` ist die gezielte Anbindung für einen bestätigten Rückruf.

Für die Browseransicht kannst du auch `bash shell/voice-builder.sh ansicht` ausführen und die angezeigte lokale Adresse öffnen. Unter **Prüfwerkzeuge** findest du die ausführbaren Prüfbeispiele. Weitere Ansichten zeigen **Module**, **Anbindungen** und **Prüfberichte**. Der Vergleich liest die ausgewählten Berichte im Browser. Strg+C beendet die Ansicht.

Öffne unter **Prüfberichte** zwei JSON-Dateien mit jeweils höchstens 1 MiB. Wählst du während des Ladens eine andere Datei, erscheint in diesem Feld der zuletzt gewählte Bericht. Lesefehler stehen beim betroffenen Dateifeld. Jede Tabellenzeile zeigt den Pfad zu ihrem Wert. `$["a.b"].c` bezeichnet das Feld `c` unter dem Schlüssel `a.b`, während `$.a.b.c` durch drei verschachtelte Felder führt. Bei Listen steht der Index in eckigen Klammern, etwa `$.faelle[0]`. Mit **Gleiche Werte anzeigen** siehst du auch die übereinstimmenden Berichtsfelder.

## Die drei neuen Prüfungen ausprobieren

Im entpackten Profil funktionieren die folgenden Befehle sofort. Für ein eigenes Projekt ersetzt du anschließend die mitgelieferten Beispieldaten durch freigegebene lokale Daten.

```bash
bash shell/voice-builder.sh modulpruefung voice_runtime/lookup.py
bash shell/voice-builder.sh mcp-pruefung fixtures/mcp-pruefung/beispiel.json
bash shell/voice-builder.sh sprachkosten fixtures/sprachkosten/vergleich.json
```

| Dein Auftrag | Was du anpasst | Was du erhältst |
|---|---|---|
| „Welche Tests braucht mein Dinko-Umbau?“ | Übergib einen Modulpfad. Mit `--quelle` wählst du deinen eigenen Python-Quellordner. | Direkte und nachgelagerte Folgen, offene Prüffälle und Grenzen der statischen Analyse. |
| „Kann ich diese MCP-Anbindung einrichten?“ | Übergib die ausgewählte JSON-Datei oder Codex-TOML. Das gemischte Beispiel liefert absichtlich Exitcode 1. | Befunde zu den angegebenen Abhängigkeiten. Berechtigungen und Wirkung prüfst du anschließend am Dienst. |
| „Was kostet ein erfolgreicher Anruf?“ | Trage vergleichbare Fälle, Verbrauch, aktuelle Tarife, Einheiten, Quellen und Telefonie in eine Kopie des Beispiels ein. | Kosten je Versuch und je erfolgreichem Gespräch für Realtime und Kaskade. |

Für das Bauinterview kannst du auch `plan --role support --channel telefon --modulaenderung --mcp-pruefung --kostenvergleich` an die Shell übergeben. `--dinko` wählt die Modulprüfung mit aus. `--integration livekit-docs` wählt die MCP-Prüfung mit aus. Die Anleitungen im Paket heißen `docs/modulpruefung.md`, `docs/mcp-pruefung.md` und `docs/sprachkosten.md`.

## Nach einem Gespräch weiterarbeiten

1. Freigegebene, minimierte Ausschnitte mit der betroffenen Stelle und einer fachlich erwarteten Reaktion vorbereiten. Synthetische Beispiele sind mitgeliefert.
2. Mit dem Trainingstool eine Übung für Mitarbeitende und einen Regressionstest für den Voice-Agenten ableiten. Eine Regression liegt vor, wenn ein zuvor erfolgreicher Fall nach einer Änderung schlechter wird.
3. Ein Modul ändern. Bisherige und neue Version an denselben zurückgehaltenen Fällen bewerten. Erhobene Audiozeiten und Hörurteile separat erfassen.
4. Im lokalen Berichtsvergleich die geänderten Ergebnisse prüfen. Für eine Veröffentlichung die fachliche und akustische Abnahme sowie die Testanbindung belegen.

Die weiteren Anleitungen liegen im Paket unter `docs/`, darunter `gespraechstraining.md`, `n8n-rueckruf.md`, `wissenstest.md`, `agent-wizard.md` und `ecc-im-voice-builder.md`.

Du kannst auch direkt mit gewöhnlichen Sprecherzeilen starten. `training vorbereiten` vergibt Zugnummern. Im Gespräch mit dem Builder prüfst du die vorgeschlagene Stelle und legst fest, wie eine gute Antwort erkennbar wäre. Das Beispiel kommt ohne eigene Kundendaten aus.

```bash
bash shell/voice-builder.sh training vorbereiten fixtures/gespraechstraining/sprecherzeilen.txt --ursprung rollenspiel-termin-a --herkunft synthetisch --freigegeben --datenminimiert
```

## Mit deinem Arbeitsprofil Codex Cloud_GH verwenden

Entpacke die ZIP neben der `AGENTS.md` deines Cloud-Workspace. Im Builder-Ordner liegen seine eigene `AGENTS.md`, die Anleitung für Claude, die Entscheidung zur ECC-Auswahl und der Issue-Tracker. Dein GitHub-Arbeitsprofil kann auf `Codex-Voice-Agent-Builder-1.3.5/AGENTS.md` verweisen. So lässt sich dieselbe Profilversion auf einem weiteren Computer starten. Auf diesem Cloud-PC ist der Einstieg `/workspace/Codex-Voice-Agent-Builder-1.3.5`. Für eine frühere Version verwendest du deren eigenen Ordner.

## Optional als Plugin in weiteren Codex-Projekten

Der Einstieg über `start` arbeitet mit projektlokalen Skills. Möchtest du dieselben Fähigkeiten auch aus anderen Arbeitsordnern aufrufen, registriere das mitgelieferte Plugin einmal aus dem entpackten Ordner. Verwende eine Codex-Version mit `codex plugin add`.

```bash
codex plugin marketplace add .
codex plugin add ds-agent-builder@ds-voice-builder-local
codex plugin list --json
```

Starte anschließend eine neue Codex-Sitzung. Im Eintrag **Codex Voice Agent Builder** findest du die Skills. Die AGENTS.md als Standardrolle erhältst du beim Start im Profilordner. Eine optionale Plugin-Installation kannst du mit `codex plugin remove ds-agent-builder@ds-voice-builder-local` zurücknehmen.

## Archiv neu erzeugen

Für die Pflege im DS-Scripts-Checkout erzeugt `python3 scripts/package_voice_builder.py` das Archiv aus dem Git-Inventar und den dazugehörigen Dateien des Arbeitsbaums. `--check` vergleicht den Neubau byteweise mit der ausgelieferten ZIP. Neue Inhalte bekommen eine neue Version. Die Prüfsumme jeder veröffentlichten ZIP steht in `downloads/SHA256SUMS`. Zur Pflege der optionalen Browseransicht im Ordner `plugins/ds-agent-builder/oberflaeche` mit `npm ci --ignore-scripts` und `npm run build` das lokale Bundle bauen. Das fertige Paket enthält die Browseranwendung für den Offlinebetrieb. Auf Dateisystemen ohne Hardlinks schreibt der Paketbauer die ZIP zunächst vollständig in ein temporäres Verzeichnis auf demselben Laufwerk. Parallele Aufrufe erhalten denselben fertigen Versionsstand.

Der Git-Katalog kopiert beim Installieren nur den Plugin-Ordner in den Codex-Cache. Dafür erzeugt derselbe Paketbefehl mit `--plugin-resources` ein eigenes Vorlagenarchiv. Die Shell öffnet über `tools/template_source.py` die passenden Dateien aus Checkout, Profil oder Plugin-Cache. Mit `--plugin-resources --check` prüft die Projektprüfung die Identität dieser Vorlagen.
