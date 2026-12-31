# Einen bestätigten Rückruf mit n8n eintragen

Die Builder-Vorlage registriert das LiveKit-Sprachwerkzeug `request_callback` für genau einen Anruf. Nach ausdrücklicher Bestätigung trägt der n8n-Workflow einen Rückrufauftrag in die PostgreSQL-Tabelle `voice_callback.requests` ein. Dort sieht das zuständige Team den zugeordneten Lead, die Auftragskennung und den Eingangszeitpunkt. Einen Rückruf durchführen und seinen Abschluss vermerken kann das Team im anschließenden Arbeitsablauf.

Stand des Toolvertrags ist Version 1 im Codex Voice Agent Builder 1.2.0. Zur Vorlage gehören `integrations/n8n-rueckruf.json` für n8n und `integrations/n8n-rueckruf.sql` für PostgreSQL. Im entpackten Builder liegt `integrations/` direkt im Paketordner, im DS-Scripts-Checkout unter `plugins/ds-agent-builder/`.

## Verhalten im Gespräch

| Letzter Beitrag der anrufenden Person | Wirkung |
|---|---|
| „Ja, ich möchte einen Rückruf.“ oder „Yes, I would like a callback.“ | Das Tool prüft den bisherigen Stand und trägt einen fehlenden Auftrag mit derselben Auftragskennung ein. |
| „Wie ist der Stand meines Rückrufs?“ oder „What is the status of my callback?“ | Das Tool liest den Stand. Eine leere Warteschlange bleibt leer. |
| „Ja“, „Stopp“, eine Frage zur Formulierung oder eine abgebrochene Äußerung | Es folgt keine Zustellung. Eine erneut ausdrücklich bestätigte Anfrage kann das Gespräch fortsetzen. |

Das Tool liest den jüngsten Benutzerbeitrag aus dem Sitzungsverlauf. Großschreibung, Komma nach „Ja“ oder „Yes“, Wortabstände und abschließender Punkt sind flexibel. Ein Fragezeichen hinter dem Bestätigungssatz reicht für einen Schreibauftrag nicht aus. Eine laufende Äußerung oder Unterbrechung sperrt die Eintragung. Unmittelbar vor dem Schreiben prüft das Tool nochmals, ob dieselbe Bestätigung gilt.

| Toolstatus | Bedeutung für die Antwort |
|---|---|
| `recorded` | Der Empfänger hat den gespeicherten Auftrag für genau diese Kennung bestätigt. |
| `not_recorded` | Zum Zeitpunkt des reinen Statusabrufs liegt kein Eintrag vor. |
| `confirmation_required` | Die Einwilligung fehlt oder wurde vor dem Versand unterbrochen. |
| `unavailable` | Zuordnung, Konfiguration oder Zugriffsrecht fehlt. Menschlichen Kontakt anbieten. |
| `unknown` | Der Stand ist offen. Bei Bedarf nach dem Stand fragen oder mit derselben Kennung erneut prüfen lassen. |

Bei `recorded`, `not_recorded` und `unknown` liefert das Tool eine `request_id` für die Nachverfolgung. Auf einen Timeout folgen keine automatischen Schreibversuche. Ein späterer Aufruf liest zuerst den Stand. Hat der Empfänger den ersten Auftrag trotz verlorener Antwort gespeichert, bestätigt er den vorhandenen Eintrag.

## Datenbank für den Testmandanten vorbereiten

Verwende eine getrennte PostgreSQL-Datenbank ab Version 15 und eine n8n-Instanz mit den mitgelieferten Knoten **Webhook**, **Postgres** und **Respond to Webhook**. Die folgenden Werte für Organisation, Gespräch und Lead sind fiktiv.

1. Führe `n8n-rueckruf.sql` einmal als Schema-Eigentümer in der Testdatenbank aus. Das Skript legt beide Tabellen, ihre Schlüssel und die Regeln für den Zugriff auf einzelne Zeilen in einer Transaktion an.
2. Lege eine eigene Datenbank-Anmeldung für den Mandanten an. Der Name dieser PostgreSQL-Rolle muss exakt der lokalen Mandantenkennung entsprechen. Verwende separate Anmeldedaten für Verwaltung und Workflow. Hinterlege die Anmeldung in der Secret-Verwaltung und wähle für n8n eine TLS-Verbindung mit Serverprüfung.

```sql
CREATE ROLE "praxis-a" LOGIN NOSUPERUSER NOBYPASSRLS;
GRANT USAGE ON SCHEMA voice_callback TO "praxis-a";
GRANT SELECT ON voice_callback.call_leads, voice_callback.requests TO "praxis-a";
GRANT INSERT (tenant_id, call_id, lead_id, request_id)
    ON voice_callback.requests TO "praxis-a";
```

3. Hinterlege die vom eigenen Backend bestätigte Zuordnung vor dem Anruf mit dem Verwaltungszugang. Der Primärschlüssel erlaubt pro Mandant und Gespräch genau einen Lead. Für ein Gespräch mit mehreren möglichen Leads lässt das Backend die Zuordnung offen.

```sql
INSERT INTO voice_callback.call_leads (tenant_id, call_id, lead_id)
VALUES ('praxis-a', 'call-3', 'lead-17');
```

Die Workflow-Anmeldung darf Zuordnungen lesen und Rückrufaufträge eintragen. Sie erhält weder Eigentum an den Tabellen noch vererbte Verwaltungsrechte. Die Tabellen prüfen den angemeldeten Datenbankbenutzer für jede Zeile. Ein zweiter Mandant erhält einen eigenen Login, eine eigene Webhook-Adresse und eigene Zugangsdaten.

## Workflow und Agent verbinden

1. Öffne in n8n einen neuen Workflow. Klicke im Menü **⋯ → Import from File** und wähle `n8n-rueckruf.json`. Die Vorlage wird inaktiv importiert.
2. Öffne **Eingang → Authentication → Header Auth**. Wähle einen eigenen Credential-Eintrag mit dem Headernamen `Authorization`. Sein Wert besteht aus `Bearer ` und dem geheimen Wert von `N8N_CALLBACK_TOKEN`. Vergib unter **Path** einen eindeutigen Pfad für diesen Mandanten.
3. Wähle in **Rückruf eintragen** und **Auftragsstand lesen** dieselbe mandantengebundene PostgreSQL-Anmeldung. Mit **Eingang → Listen for Test Event → Test URL** kannst du einen einzelnen HTTP-Aufruf prüfen. Der Gesprächstest benötigt zwei aufeinanderfolgende Aufrufe für Status und Eintragung. Veröffentliche dafür den eingerichteten Workflow im Testprojekt und verwende die **Production URL** dieser Testinstanz.
4. Hinterlege `N8N_CALLBACK_URL` und `N8N_CALLBACK_TOKEN` über die Secret-Verwaltung des Workers. Die URL ist ein festes HTTPS-Ziel mit Webhook-Pfad. Anmeldedaten, Suchparameter und Fragmente gehören außerhalb der URL. Der Client verwendet die konfigurierte Proxy- und TLS-Vertrauensumgebung, folgt keiner Weiterleitung und wartet je HTTP-Anfrage höchstens drei Sekunden.
5. Wähle für das Testprofil im Wizard `--tool n8n-callback --tenant-id praxis-a`. Prüfe das Profil und erstelle den Build. Der normale Worker-Einstieg registriert das Werkzeug für dieses Profil.
6. Übergib beim Start dieses Gesprächs die vom Betreiber erzeugten LiveKit-Jobmetadaten. Ein Dispatch ist der serverseitige Auftrag, der den Worker mit seinem Anruf verbindet. Der Dispatcher übernimmt nur vom eigenen Backend verifizierte Kennungen und bindet sie an den einzelnen Gesprächspartner. Bei unklarer Zuordnung lässt er `callback` weg. Halte Raumzugang und Ausstellungsrechte für Dispatch-Aufträge beim Betreiber.

```json
{"callback":{"tenant_id":"praxis-a","lead_id":"lead-17","call_id":"call-3"}}
```

Die Mandantenkennung erlaubt 1 bis 63 Kleinbuchstaben, Ziffern und Bindestriche und beginnt mit Buchstabe oder Ziffer. Gesprächs- und Leadkennung erlauben 1 bis 128 ASCII-Buchstaben, Ziffern, Binde- und Unterstriche und beginnen ebenfalls mit Buchstabe oder Ziffer. Verwende interne Referenzen. Telefonnummern und Gesprächsinhalte bleiben beim führenden System. Bei einem Worker-Neustart verwendet der Dispatcher dieselbe Gesprächskennung.

## HTTP-Vertrag und Wiederholschutz

Der Worker sendet einen `POST` an die konfigurierte URL. Der Header `Idempotency-Key` identifiziert denselben Vorgang bei jeder Zustellung. Der Worker leitet seine UUID deterministisch aus Vertragsversion, Mandant und Gesprächskennung ab. Der Aufruf des Sprachmodells hat keine Argumente für Mandant, Lead, Bestätigung oder Zieladresse.

```json
{"operation":"status","tenant_id":"praxis-a","call_id":"call-3","lead_id":"lead-17"}
```

Für den Schreibauftrag lautet die Operation `request`. Der Workflow bindet alle fünf Werte als Datenbankparameter. Er trägt nur bei `request`, passender DB-Anmeldung und passender Zuordnung ein. Der gemeinsame Primärschlüssel auf Mandant und Gespräch und `ON CONFLICT DO NOTHING` greifen auch bei parallelen Zustellungen aus mehreren Workern. Danach liest ein zweiter Datenbankknoten den gespeicherten Stand. Der Workflow antwortet als JSON mit HTTP 200, `status` und der zugehörigen `request_id`. Die möglichen Empfängerwerte sind `recorded`, `absent` und `rejected`. Eine leere Erfolgsantwort oder eine andere Auftragskennung ergibt im Agenten `unknown`.

Die Auftragszeile und ihr Wiederholschutz gehören zusammen. Bewahre die Zeile über das vereinbarte Wiederholfenster auf. Entferne bei Ablauf die Zuordnung zusammen mit dem Auftrag nach der betrieblichen Aufbewahrungsregel. Vergib eine abgelaufene Gesprächskennung dauerhaft nur für dieses Gespräch.

## Abnahme und Rücknahme

Im DS-Scripts-Checkout mit den installierten Abhängigkeiten der Sprachvorlage kannst du die Offline-Abnahme ausführen.

```sh
python -B -m unittest discover -s tests -p test_voice_callback.py -v
```

Die 14 Vertragstests verwenden den Tool-Dispatcher aus LiveKit Agents 1.9.7, einen lokalen Testempfänger und die beiden unveränderten SQL-Abfragen der n8n-Datei. Ein Test startet eine echte lokale `AgentSession` und gibt eine transkribierte Äußerung an den normalen Sitzungsablauf. Parallel zugestellte Aufträge ergeben in der lokalen SQLite-Testdatenbank eine Zeile. Ein weiterer Test speichert zuerst, verwirft die HTTP-Antwort und bestätigt denselben Auftrag bei einer späteren Statusfrage. SQLite bildet dabei die PostgreSQL-Funktionen für die Datenbankrolle und die Musterprüfung nach.

Ein gesonderter lokaler Lauf mit PGlite 0.6.4, einem eingebetteten PostgreSQL 19.0, führte das komplette Schema und beide Workflow-Abfragen mit zwei PostgreSQL-Anmeldungen aus. Geprüft wurden die leere Warteschlange, Erstanlage, Wiederholung, Status nach Antwortverlust sowie fremder Mandant und falscher Lead. Der Import und Betrieb in einer konkreten n8n-Instanz sowie Mikrofon, Spracherkennung und die TLS-Verbindung des Zielsystems stehen für die Betreiberabnahme aus.

Prüfe im Testkonto für `call-3` den Auftragsstand über die Tabellenansicht oder den folgenden Lesezugriff. Bei einem bestätigten Gespräch steht dort genau eine Zeile. Ein zweites Gespräch mit eigener unbestätigter Testzuordnung ergibt für seine Gesprächskennung null Zeilen.

```sql
SELECT request_id, requested_at
FROM voice_callback.requests
WHERE tenant_id = 'praxis-a' AND call_id = 'call-3' AND lead_id = 'lead-17';
```

Zum Abschalten erzeuge für das Profil mit `--no-tools` einen neuen Build. Deaktiviere den Testworkflow in n8n und entziehe seinem Login die Schreibberechtigung. Bereits eingetragene Aufträge bleiben im Rückrufprozess des Teams. Eine nachträgliche Absage klärt das Team anhand der Auftragskennung.
