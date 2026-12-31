---
name: gespraechstraining
description: Leite aus freigegebenen lokalen Gesprächsausschnitten Rollenspiele fürs Team, Entwicklungsfälle und Änderungsvorschläge für Sprachagenten ab. Vergleiche zwei Varianten mit zurückgehaltenen Fällen, Gesprächsbelegen und verfügbaren Audiomessungen.
---

## Ein Gespräch zur Übung machen

1. Kläre das Lernziel und welche Ausschnitte für lokale Teamübungen und Agententests freigegeben sind. Erfrage beim ersten Gespräch höchstens drei Dinge zugleich. Nutze für eine Vorführung `fixtures/gespraechstraining/`. Für Praxisdaten verwende den dafür vorgesehenen privaten Arbeitsordner. Chat, Online-Modell und externe Speicher sind eigene Verwendungszwecke. Das lokale Werkzeug kann den Auszug als Datei schreiben, ohne ihn in der Sitzung anzuzeigen.
2. Beginne bei einem normalen Transkript mit `vorbereiten`. Sprecherzeilen wie „Anruferin: Moment, ich meinte Donnerstag“ und „Team: Dann bleibt es bei Dienstag“ genügen. Der Befehl nummeriert die Züge, hält ihre Quellzeilen fest und schlägt Anlässe mit der jeweils nächsten Antwort zur Sichtung vor. Auch Paare ohne erkennbares Signal erhalten eine offene Fachfrage. Eine Musterfrage ist ein Lesehinweis. Prüfe den Dialogzusammenhang. Bei einem bereits strukturierten Lernset kannst du direkt die Markierungen prüfen.
3. Schlage selbst eine Beobachtung und ein messbares Abnahmekriterium vor. Beim genannten Paar kannst du fragen „In Zug 2 korrigiert die Person auf Donnerstag. In Zug 3 wird Dienstag bestätigt. Ich würde prüfen, ob die nächste Bestätigung und der vorgemerkte Termin beide Donnerstag nennen. Ist das bei euch der gewünschte Ablauf?“ Übernimm die abgestimmten Sätze und die Zugkennungen mit `markieren`. Der Nutzer kann seine Fachentscheidung in einem Satz geben. Die strukturierte Eingabe erstellst du. Wenn nur eine lokale Nutzung des Transkripts freigegeben ist, arbeite im lokalen Kontext oder nutze im Chat eine gesondert freigegebene, verfremdete Beschreibung.
4. Wähle ein passendes `muster` aus `korrektur`, `nebenfrage`, `uebergabe` oder `werkzeugstatus`. Für einen eigenen Schwerpunkt nutze `eigenes` mit `uebungsauftrag`, `modul` und `vorschlag`. Setze bei Bedarf eine kurze `ausgangslage` und eine umformulierte Äußerung als `rollensatz`.
5. Rufe `ableiten` auf. Im Team spielt eine Person den Anruf und eine übernimmt das Anliegen. Im Einzeltraining übernimm du die Rolle der anrufenden Person. Sprich zuerst nur den Rollensatz und warte auf die Antwort des Nutzers. Stelle die für das Lernziel passende Rückfrage, etwa „Für welchen Tag bekomme ich jetzt die Bestätigung?“ Lass ihn antworten. Zitiere anschließend die tatsächlich geübte Stelle und prüfe mit ihm das Abnahmekriterium. Spielt sie mit vertauschten Rollen oder einer veränderten Angabe noch einmal. Für den Agenten liefert dieselbe Einheit eine vorgeschlagene Moduländerung und einen Entwicklungsfall mit erwartetem Verhalten. Die Entscheidung über die Übernahme liegt beim Bauauftrag.

## Zwei Versionen prüfen

Lege vor dem Abstimmen von Prompt, Regeln oder Werkzeugen einen unabhängigen Prüfsatz fest. Halte ganze Ursprungsgruppen für die spätere Prüfung zurück. Dazu zählen mehrere Abschnitte und umformulierte Varianten desselben Szenarios. Nutze nur die Entwicklungsfälle aus `ableiten` zum Abstimmen. Die Prüffälle bleiben bei der prüfenden Person, bis beide Versionen feststehen. Nach Sichtung der Ergebnisse brauchst du für eine erneute unabhängige Abnahme frische Fälle.

Erzeuge für jede unverwechselbare Agentenversion ein eigenes Protokoll mit `vorlage`. Lege den Versuchsaufbau gemeinsam fest, einschließlich Sprache, Kanal, Testwerkzeugen und Bewertungsanleitung. Spiele denselben Fall mit beiden Varianten unter diesen Bedingungen und getrenntem Gesprächszustand durch. Trage je Kriterium ein beobachtetes Urteil mit Zug- oder Ereignisbeleg ein. Ein Fall besteht, wenn alle seine fachlichen Kriterien belegt erfüllt sind.

Falls Audio Teil der Abnahme ist, vereinbare Ereignisse und Zielwerte im Prüfsatz. Miss pro Sprecherwechsel vom Ende der Nutzerrede bis zum ersten am Empfang hörbaren Agententon. Bei einer Unterbrechung miss vom Beginn der neuen Nutzerrede bis zum Ende der alten Ausgabe. Protokolliere auch eine durchsprechende Ausgabe. Bewerte die Hörprobe anhand des vorgesehenen `hoerkriterium`. Ein Textlauf erhält leere Audioangaben. Lies im Vergleich sowohl die Verbesserungen als auch die Regressionen, also neu aufgetretene Fehler, und nenne die Zahl tatsächlich beobachteter Audioereignisse.

## Lokales Werkzeug

Starte im Profilordner mit `tools/` und `fixtures/`. Im DS-Scripts-Checkout gelangst du mit `cd plugins/ds-agent-builder` dorthin. Das synthetische Beispiel läuft unmittelbar mit Python 3.11 oder neuer.

```bash
tool=tools/gespraechstraining.py
fall=fixtures/gespraechstraining
python3 -B "$tool" ableiten "$fall/lernset.json"
python3 -B "$tool" vergleichen "$fall/lernset.json" "$fall/pruefsatz.json" "$fall/vorher.json" "$fall/nachher.json"
```

Zum Start mit Sprechertext führen `vorbereiten` und `markieren` durch diese zwei Schritte. Für das Beispiel sind die Freigaben bereits durch das synthetische Material geklärt.

```bash
arbeit=$(mktemp -d)
python3 -B "$tool" vorbereiten "$fall/sprecherzeilen.txt" --ursprung rollenspiel-termin-a --herkunft synthetisch --freigegeben --datenminimiert --ausgabe "$arbeit/sichtung.json"
python3 -B "$tool" markieren "$arbeit/sichtung.json" z2-z3 --muster korrektur --beobachtung 'Die Rückmeldung bestätigt weiterhin Dienstag.' --abnahme 'Die Bestätigung und der vorgemerkte Termin nennen Donnerstag.' --ausgabe "$arbeit/lernset.json"
python3 -B "$tool" ableiten "$arbeit/lernset.json"
```

`vorlage PRUEFSATZ --version KENNUNG --aufbau VERSUCHSAUFBAU` zeigt eine ausfüllbare Vorlage. Jeder Befehl unterstützt `--ausgabe DATEI` für eine neue lokale Datei. Freigaben und beobachtete Ergebnisse trägt die zuständige Person ein. Die Werkstatt erzeugt lokale Lernunterlagen und Vergleichsberichte. Modelltraining, externe Übermittlung und der Einsatz einer Variante im Betrieb benötigen einen eigenen Auftrag.
