# ADR-0004 · Prüfungen und Workflows aus DS-Scripts und my_workflows

**Status** Vorgeschlagen am 31.12.2026. Quellen: `DS-Scripts` Tag `voice-agent-builder-v1.3.5`, `my_workflows` Commit `56f707e`.

## Entscheidung

Dieses Repo übernimmt nur, was hier wirklich etwas prüft. Der Pflichtcheck „Prüfungen (Mac)“ aus `repo-schutz` startet `scripts/pruefen.sh` und alle Tests. Er kostet keine GitHub-Minuten. GitHub Actions ergänzt nur Linux und den Container-Bau.

| Übernommen | Zweck |
|---|---|
| Builder 1.3.5 statt 1.3.0 | Behebt die Fehler, die die Tests im alten Stand finden |
| 12 Python-Testdateien und 2 Node-Testdateien | Planer, Werkzeuge, LiveKit-Laufzeit, Rückruf, Datenbank-Migration, Berichtsvergleich |
| `scripts/pruefen.sh` | Ein Befehl für alle Prüfungen, lokal und automatisch gleich |
| `scripts/container-pruefen.sh` | Beispiel-Agent als Container bauen und ohne Netz starten |
| `linux-pruefung.yml` | Beide Skripte unter Linux. Von Hand startbar, bei Pull Requests mit der Repo-Variable `LINUX_PRUEFUNG=an` |

Entfernt wurden nur Testfälle für Dateien, die es hier nicht gibt: Paketbau, Repo-Wizard, DevOps- und Engineering-Plugin, Inventar und ECC-Vergleich.

## Nicht übernommen

| Workflow | Grund |
|---|---|
| `project-check`, Hub `pr.yml` | Doppelt zu „Prüfungen (Mac)“ |
| `inventory` | Schreibt Dateilisten in `AGENTS.md` und `CLAUDE.md`. Das verlängert die Anweisungen ohne Nutzen |
| `pr-recovery` | Hängt an einem GitHub-Workflow „Projektprüfung“. Reparaturen bietet `repo-schutz` schon an |
| `opencode-review`, `-pr-summary` | Schickt privaten Code an OpenRouter und kostet Geld. Graphify prüft Pull Requests bereits |
| `opencode-doku-check`, `-prompt-review`, `-tool-contract-check`, `-post-merge-doku` | Auf StepSales zugeschnitten: Pfade, Regeln und Paragrafen fehlen hier. Den Werkzeugvertrag prüft `tests/test_voice_callback.py` |
| `opencode-issue-triage`, `label-auto-apply`, `opencode-issue-decompose`, `backlog-status-report` | Brauchen das Label-System von StepSales |
| `prompt-length-monitor`, `test-coverage-comment`, `dashboard-preview` | Suchen in `agent/` und `dashboard/`. Diese Ordner gibt es hier nicht |
| `n8n-drift-check`, `airtable-schema-drift` | Es gibt hier noch keinen aktiven n8n-Workflow und keine Airtable-Struktur zum Vergleichen |
| `commit-message-lint`, `stale-pr-reminder`, `changelog-generator`, `branch-cleanup` | Viele Kommentare oder Pull Requests, wenig Nutzen. Zusammengeführte Branches löscht GitHub per Einstellung |

## Folgen

- Ein Deploy ist nicht enthalten. Das Repo enthält die Vorlage und noch keinen konkreten Agenten.
- Der Container geht zurück von Python 3.15 auf 3.13. Mit 3.15 bricht der Bau ab, weil sich `livekit-plugins-silero` 1.9.7 und `onnxruntime` dafür nicht installieren lassen. `renovate.json` sperrt 3.15 bis dahin.
- Wer LiveKit aktualisiert, ändert `automation/voice_template/requirements.txt` und `pyproject.toml` zusammen und führt `uv lock` aus.
