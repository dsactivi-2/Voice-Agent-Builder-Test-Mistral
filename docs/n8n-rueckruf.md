# Einen bestätigten Rückruf mit n8n eintragen

Die Builder-Vorlage registriert das LiveKit-Sprachwerkzeug `request_callback` für genau einen Anruf. Nach ausdrücklicher Bestätigung trägt der n8n-Workflow einen Rückrufauftrag in die PostgreSQL-Tabelle `voice_callback.requests` ein. Dort sieht das zuständige Team den zugeordneten Lead, die Auftragskennung und den Eingangszeitpunkt. Einen Rückruf durchführen und seinen Abschluss vermerken kann das Team im anschließenden Arbeitsablauf.

Der Codex Voice Agent Builder 1.3.5 verwendet Version 1 des Toolvertrags. Zum n8n-Workflow `n8n-rueckruf.json` gehören das PostgreSQL-Schema `n8n-rueckruf.sql` und die Aktualisierung `n8n-rueckruf-upgrade.sql` für bestehende Installationen. Im entpackten Builder liegen diese Dateien unter `integrations/`, im DS-Scripts-Checkout unter `plugins/ds-agent-builder/integrations/`.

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

1. Führe bei einer Neuinstallation `n8n-rueckruf.sql` als Schema-Eigentümer in der Testdatenbank aus. Das Skript legt beide Tabellen, ihre Schlüssel und die Regeln für den Zugriff auf einzelne Zeilen in einer Transaktion an. Für eine bestehende Installation gilt der nächste Abschnitt.
2. Lege eine eigene Datenbank-Anmeldung für den Mandanten an. Der Name dieser PostgreSQL-Rolle muss exakt der lokalen Mandantenkennung entsprechen. Verwende separate Anmeldedaten für Verwaltung und Workflow. Hinterlege die Anmeldung in der Secret-Verwaltung und wähle für n8n eine TLS-Verbindung mit Serverprüfung.

```sql
CREATE ROLE "praxis-a" LOGIN NOSUPERUSER NOBYPASSRLS;
GRANT USAGE ON SCHEMA voice_callback TO "praxis-a";
GRANT SELECT ON voice_callback.call_leads, voice_callback.requests TO "praxis-a";
GRANT INSERT (tenant_id, call_id, lead_id, request_id)
    ON voice_callback.requests TO "praxis-a";
```

3. Gib dem Backend einen eigenen Login für die bestätigten Zuordnungen. Lege die Rolle bei Bedarf mit einem zur Rollenverwaltung berechtigten Konto an. Als Tabelleneigentümer gibst du ihr das Eintragsrecht für den jeweiligen Mandanten.

```sql
CREATE ROLE "dispo-praxis-a" LOGIN NOSUPERUSER NOBYPASSRLS;
GRANT USAGE ON SCHEMA voice_callback TO "dispo-praxis-a";
GRANT INSERT (tenant_id, call_id, lead_id) ON voice_callback.call_leads TO "dispo-praxis-a";
CREATE POLICY provision_praxis_a ON voice_callback.call_leads
    FOR INSERT TO "dispo-praxis-a" WITH CHECK (tenant_id = 'praxis-a');
```

4. Hinterlege vor dem Anruf als `dispo-praxis-a` die Zuordnung. Der Primärschlüssel erlaubt pro Mandant und Gespräch genau einen Lead. Für ein Gespräch mit mehreren möglichen Leads lässt das Backend die Zuordnung offen.

```sql
INSERT INTO voice_callback.call_leads (tenant_id, call_id, lead_id)
VALUES ('praxis-a', 'call-3', 'lead-17');
```

Die Workflow-Anmeldung darf Zuordnungen lesen und Rückrufaufträge eintragen. Ein zweiter Mandant erhält einen eigenen Login, eine eigene Webhook-Adresse und eigene Zugangsdaten. Die Zeilenregeln gelten auch für gewöhnliche Tabelleneigentümer. PostgreSQL nimmt Superuser und Rollen mit `BYPASSRLS` davon aus. Verwende für Backend und n8n gewöhnliche Rollen ohne Eigentum oder vererbte Verwaltungsrechte.

## Bestehende Installation aus 1.2.0 oder 1.3.0 aktualisieren

1. Richte zuerst die mandantengebundene Backend-Rolle und ihre Eintragsregel aus Schritt 3 ein. Verwende diese Anmeldung für neue Zuordnungen. Plane für einen vorhandenen Aufbewahrungsprozess auch dessen mandantengebundene Lese- und Löschregeln ein, falls er bislang als Eigentümer arbeitet.
2. Führe als Tabelleneigentümer `psql -X -v ON_ERROR_STOP=1 -f n8n-rueckruf-upgrade.sql` im Ordner der SQL-Datei aus. Das Skript benötigt eine eigene Ausführung mit Autocommit, damit es seine Sperren vor der Bestandsprüfung freigeben kann. Es ergänzt eine fehlende Formatprüfung und erweitert die ursprüngliche UUIDv5-Regel `requests_request_id_check` auf UUIDv4 und UUIDv5. Bereits passende Regeln behalten Namen und Kommentare, auch wenn dieselbe Prüfung unter mehreren Namen vorkommt.
3. Übernimm aus `n8n-rueckruf.json` die aktualisierte Abfrage in **Rückruf eintragen → Query** und **Auftragsstand lesen → Query**. Veröffentliche den konfigurierten Workflow. Danach kann ein Aufrufer eine UUIDv4 für Status und Eintragung verwenden.

Im ersten Schritt prüft das Skript die vorhandenen Regeln. Zum Ändern der Zeilenregeln oder der UUID-Regel benötigt es kurz `ACCESS EXCLUSIVE`. Diese Tabellensperre kann auf laufende Transaktionen warten und hält Lese- und Schreibzugriffe während der Änderung zurück. Das Skript legt neue UUID-Regeln mit `NOT VALID` an. Mit dem Commit schützt die Regel neue und geänderte Zeilen. Die bestehenden Daten prüft PostgreSQL anschließend in einer eigenen Transaktion mit `VALIDATE CONSTRAINT`. Während dieses Scans erlaubt die Sperre `SHARE UPDATE EXCLUSIVE` gewöhnliche Lese- und Schreibzugriffe. Weitere Upgrades und konkurrierende Schemaänderungen warten. [PostgreSQL-Sperrmodi](https://www.postgresql.org/docs/16/explicit-locking.html#LOCKING-TABLES)

Eine äußere Transaktion, etwa bei `psql --single-transaction` oder einem Migrationstool mit automatischem `BEGIN`, verhindert den benötigten Commit. PostgreSQL meldet dafür `2D000`. Rolle die äußere Transaktion mit `ROLLBACK` zurück. Die bisherigen Daten und Regeln bleiben erhalten. Wiederhole den Aufruf in einer eigenen Autocommit-Verbindung wie in Schritt 2.

Wird die Bestandsprüfung unterbrochen oder enthält eine alte Zeile eine unzulässige Kennung, bleiben die Zeilenregeln und die neue UUID-Regel aktiv. Die Bestandsprüfung bleibt offen. PostgreSQL meldet bei einem Datenfehler den Regelnamen und den Fehlercode `23514`. Prüfe die Kennung mit dem zuständigen Team, bevor du einen bestehenden Rückruf korrigierst. Führe anschließend denselben Upgrade-Befehl erneut aus. Er prüft den Bestand für die offene Regel von vorn, erhält deren Kommentar und überspringt fertige Regeln.

Bei einer anders benannten UUIDv5-Regel zeigt das Upgrade Namen und Definition an. Prüfe, ob du diese Regel auf UUIDv4 erweitern möchtest. Für einen einzelnen Namen kannst du die exakte Bezeichnung in der Sitzung setzen. Dieses Beispiel läuft im Ordner der SQL-Datei mit der eingerichteten Testverbindung.

```sh
psql -X -v ON_ERROR_STOP=1 \
  -c "SET voice_callback.legacy_uuid_constraints = 'requests_request_id_check_v5'" \
  -f n8n-rueckruf-upgrade.sql
```

Für mehrere Namen verwende ein eindimensionales PostgreSQL-Textarray. Das gilt auch für einen einzelnen Namen, dessen erstes Zeichen nach führendem Leerraum `{` oder `[` ist. Diese Zeichen leiten das Arrayformat ein. Im folgenden Beispiel ist `{Ruf,West}` ein einziger Regelname.

```sh
psql -X -v ON_ERROR_STOP=1 \
  -c "SELECT set_config('voice_callback.legacy_uuid_constraints', ARRAY['Alte UUID-Regel','{Ruf,West}']::text, false)" \
  -f n8n-rueckruf-upgrade.sql
```

Bei Einzelnamen zählen Großschreibung, Leerzeichen und Kommas zum Namen. Ein leerer Wert oder ein leeres Array gibt keine Regel frei. Jede Listenposition muss einen Namen enthalten. Das Upgrade wertet die Einstellung erst bei einer anders benannten ursprünglichen UUIDv5-Regel aus. Fehlt die benötigte Freigabe oder ist ihr Format ungültig, meldet das Skript ein Beispiel und nimmt alle Änderungen des ersten Schritts zurück. Die freigegebenen Regeln behalten Namen und Kommentare. Bei einer anderen Prüfung auf `request_id` oder einem anderweitig belegten Standardnamen meldet PostgreSQL deren Definition. Gleiche diese Betreiberregel vor einer angepassten Migration mit den benötigten UUID-Formaten ab.

Prüfe die wirksamen Zeilenregeln als gewöhnlicher Tabelleneigentümer. Beide Spalten müssen nach dem Upgrade `true` ergeben.

```sql
SELECT row_security_active('voice_callback.call_leads') AS call_leads,
       row_security_active('voice_callback.requests') AS requests;
```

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

Der Worker sendet einen `POST` an die konfigurierte URL. Der Header `Idempotency-Key` enthält die UUID, eine standardisierte 128-Bit-Kennung für den Auftrag. Der Worker berechnet dieselbe UUIDv5 aus dem Namensraum `NAMESPACE_URL` und dem Namen `urn:ds-voice:callback:v1:<tenant_id>:<call_id>`. Andere Aufrufer können für eigene Aufträge einmalig eine zufällige UUIDv4 erzeugen und speichern. Für Status, Eintragung und Wiederholung desselben Auftrags senden alle Beteiligten dieselbe Kennung in Kleinbuchstaben und mit Bindestrichen. Der Aufruf des Sprachmodells hat keine Argumente für Mandant, Lead, Bestätigung oder Zieladresse.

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

Die 16 Vertragstests verwenden den Tool-Dispatcher aus LiveKit Agents 1.9.7, einen lokalen Testempfänger und die beiden SQL-Abfragen aus der n8n-Datei. Ein Test startet eine lokale `AgentSession` und gibt eine transkribierte Äußerung an den normalen Sitzungsablauf. Parallel zugestellte Aufträge ergeben in der SQLite-Testdatenbank eine Zeile. Ein weiterer Test speichert zuerst, verwirft die HTTP-Antwort und bestätigt denselben Auftrag bei einer späteren Statusfrage. Geprüft wird auch die wiederholte Zustellung mit einer UUIDv4. SQLite bildet die PostgreSQL-Funktionen für die Datenbankrolle und die Musterprüfung nach.

Die Migrationstests verwenden eine PostgreSQL-Datenbank im Arbeitsspeicher. Der folgende Aufruf im DS-Scripts-Checkout entspricht dem GitHub-Prüfschritt **PostgreSQL-Rückrufmigration prüfen**. npm installiert die festgelegte PGlite-Version anhand der Prüfsumme aus `tests/package-lock.json`. Der anschließende Test läuft offline.

```sh
cd tests
npm ci --ignore-scripts --no-audit --no-fund
npm run test:callback
```

In PostgreSQL 19.0 (PGlite 0.6.4) liefen die Neuinstallation und die Aktualisierung des bisherigen Schemas mit beiden SQL-Abfragen. Für zwei Mandanten trug jeweils der Backend-Login die Zuordnung ein. Der Workflow-Login konnte einen Auftrag mit UUIDv4 beziehungsweise UUIDv5 erfassen und mehrfach bestätigen. Die Zeilenregeln galten auf beiden Tabellen auch für den gewöhnlichen Eigentümer. Beim Upgrade blieben Kennung und Zeitstempel des bestehenden Auftrags erhalten. Den Import in die eigene n8n-Instanz, die TLS-Verbindung und die Audioeingabe prüft der Betreiber im Testkonto.

Prüfe im Testkonto für `call-3` den Auftragsstand über die Tabellenansicht oder den folgenden Lesezugriff. Bei einem bestätigten Gespräch steht dort genau eine Zeile. Ein zweites Gespräch mit eigener unbestätigter Testzuordnung ergibt für seine Gesprächskennung null Zeilen.

```sql
SELECT request_id, requested_at
FROM voice_callback.requests
WHERE tenant_id = 'praxis-a' AND call_id = 'call-3' AND lead_id = 'lead-17';
```

Zum Abschalten erzeuge für das Profil mit `--no-tools` einen neuen Build. Deaktiviere den Testworkflow in n8n und entziehe seinem Login die Schreibberechtigung. Bereits eingetragene Aufträge bleiben im Rückrufprozess des Teams. Eine nachträgliche Absage klärt das Team anhand der Auftragskennung.
