# Gesprächstraining mit dem Voice Agent Builder

Ein Gesprächsausschnitt liefert eine Übung für das menschliche Team und einen Testfall samt Änderungsvorschlag für den Agenten. Der Builder kann mit gewöhnlichen Sprecherzeilen oder bereits markierten Belegstellen beginnen. Ein eigener Vergleich zeigt anschließend, welche Aufgaben eine neue Agentenversion auf bislang zurückgehaltenen Fällen besser löst und welche Fähigkeiten sie dabei verliert. Das Werkzeug arbeitet mit Python 3.11 oder neuer und der Standardbibliothek auf deinem Rechner. Es liest lokale Text- und JSON-Dateien.

## Das Beispiel ausprobieren

Im DS-Scripts-Checkout wechselst du mit `cd plugins/ds-agent-builder` ins Plugin. Beim entpackten Builder-Profil startest du im Ordner mit `tools/` und `fixtures/`. Führe dort diese Befehle aus.

```bash
tool=tools/gespraechstraining.py
fall=fixtures/gespraechstraining
python3 -B "$tool" ableiten "$fall/lernset.json"
python3 -B "$tool" vergleichen "$fall/lernset.json" "$fall/pruefsatz.json" "$fall/vorher.json" "$fall/nachher.json"
```

Der erste Aufruf erzeugt zwei Einheiten. Bei der Terminübung spielt eine Person den Satz „Moment, ich meinte Donnerstag statt Dienstag.“ Eine zweite bearbeitet die Korrektur. Die Gruppe prüft, ob die Antwort Donnerstag bestätigt. Für den Agenten entsteht ein Entwicklungsfall, der genau dieses Verhalten verlangt. Die zweite Einheit übt den Umgang mit einer fehlenden Versandbestätigung.

Im zweiten Aufruf bestehen beide Versionen jeweils einen von zwei Prüffällen. `werkstatt-b` merkt sich den korrigierten Abholort, überspringt bei der Materialprobe aber die Statusabfrage. Unter `verbesserungen` und `regressionen` findest du beide Änderungen. Unter `faelle` stehen die Bewertungen mit den jeweiligen Belegen. Die synthetischen Audiowerte für das 95. Perzentil der Antwortzeit betragen 720 und 620 Millisekunden bei jeweils zwei Sprecherwechseln. Die einmal erfasste Unterbrechung gelang nach 240 beziehungsweise 160 Millisekunden. Diese Werte veranschaulichen die Auswertung an erfundenen Protokollen.

## Eigene Übungen ableiten

Verwende einen privaten Arbeitsordner für betriebliches Material. Kürze Gesprächsausschnitte auf die für das Lernziel erforderlichen Züge. Ersetze Namen, Kontaktdaten, Kundenkennungen und weitere erkennbare Einzelheiten. Bewahre Eingaben, Übungskarten und Berichte nach den für dieses Material vereinbarten Zugriffs- und Löschregeln auf. Eine Freigabe für die lokale Werkstatt umfasst hier Teamübungen und Agententests im vereinbarten Kreis. Für eine zusätzliche Verwendung, etwa in einem externen Modell, ist deren jeweilige Freigabe erforderlich.

Du kannst mit einer UTF-8-Textdatei beginnen. Jede Sprecherzeile startet mit einem Rollenwort und einem Doppelpunkt, zum Beispiel `Kundin:`, `Team:` oder `Agent:`. Folgezeilen dürfen umgebrochen sein. Rücke unbeschriftete Fortsetzungszeilen mit einem eigenen Doppelpunkt ein. Exportiert dein Programm neutrale Kürzel, kannst du sie mit `--sprecher S1=anruf --sprecher S2=team` zuordnen. Verwende für einen Sprachagenten `agent` als Rolle. Für jeden Zug hält die Sichtung seine erste und letzte Zeilennummer in der Quelldatei fest.

```bash
arbeit=$(mktemp -d)
python3 -B "$tool" vorbereiten "$fall/sprecherzeilen.txt" --ursprung rollenspiel-termin-a --herkunft synthetisch --freigegeben --datenminimiert --ausgabe "$arbeit/sichtung.json"
```

Der Builder schlägt für den korrigierten Termin das Paar `z2-z3` vor und fragt, welcher alte und neue Wert im Anruf stehen und welchen die Antwort verwendet. Weitere Anruferzüge mit einer folgenden Antwort werden ebenfalls als mögliche Belegstellen angeboten. Die `musterfragen` unter `sichtung` geben bei Wendungen wie „ich meinte“ einen fachlichen Lesehinweis. Der Builder erkennt die Wendung auch bei mehrfachen Leerzeichen, Tabulatoren oder geschützten Leerzeichen zwischen den Wörtern. Der gespeicherte Gesprächszug behält die ursprünglichen Abstände innerhalb einer Quellzeile. Die Markierung entsteht erst nach Betrachtung der tatsächlichen Antwort und des Kontexts. Lass dir vom Builder Beobachtung und Abnahmekriterium vorschlagen. Kläre beispielsweise, ob nur die gesprochene Bestätigung oder auch der gespeicherte Termin geprüft werden soll. So entsteht aus einem Satz fachlicher Rückmeldung eine verwendbare Markierung.

```bash
python3 -B "$tool" markieren "$arbeit/sichtung.json" z2-z3 --muster korrektur --beobachtung 'Die Rückmeldung bestätigt weiterhin Dienstag.' --abnahme 'Die Bestätigung und der vorgemerkte Termin nennen Donnerstag.' --ausgabe "$arbeit/auswahl.json"
python3 -B "$tool" ableiten "$arbeit/auswahl.json"
```

Für eine weitere Lernstelle rufst du `markieren` mit der letzten Auswahldatei und einer neuen Ausgabedatei auf. Ein vorbereiteter Auszug mit leerem Feld `markierungen` steht zur fachlichen Sichtung bereit. Die vom Builder gezeigten Zielfragen und die Antworten des Nutzers reichen für die Auswahl. Er kann danach im Rollenspiel den Anruf übernehmen, auf deine Antwort warten und mit dir eine konkrete Stelle anhand des Erfolgskriteriums wiederholen.

Für bereits kuratierte Fälle dient `lernset.json` als Vorlage. Bestätige `freigabe.lokale_lernwerkstatt` und `freigabe.datenminimiert` nur für einen vollständig geprüften Datensatz mit `true`. Trage bei erfundenem Material `herkunft: "synthetisch"` und bei freigegebenen Praxisausschnitten `herkunft: "praxis"` ein. Die Bestätigung stammt von der zuständigen Person. Das Programm prüft die angegebenen Felder. Die fachliche Prüfung der Freigabe und der Datenminimierung erfolgt vor dem Einlesen.

| Eingabe im Lernset | Inhalt |
|---|---|
| `gespraeche` und `ursprung` | Gib jedem Gespräch eine neutrale Kennung. Alle Ausschnitte desselben Anrufs und seine umformulierten Ableitungen erhalten dieselbe Ursprungskennung. Bei Rollenspielen gilt das für Varianten desselben Ausgangsszenarios. |
| `zuege` | Ordne die benötigten Züge zeitlich. Jeder Zug hat eine eindeutige `id`, die `rolle` `anruf`, `team` oder `agent` und den minimierten `text`. |
| `markierungen` | Hinterlege je Lernstelle eine Kennung, den Anlass im Anruf und die spätere Antwort. `anlass` und `antwort` verweisen auf die Zugkennungen. Beschreibe in `beobachtung` eine hör- oder nachlesbare Handlung. |
| `abnahme` | Lege fest, was eine Kollegin oder ein Prüfer beim nächsten Versuch konkret feststellen soll. Eine Angabe wie „liest den Status derselben Bestellung und nennt das Ergebnis“ lässt sich anhand des Gesprächs und eines Werkzeugprotokolls bewerten. |
| `muster` | `korrektur`, `nebenfrage`, `uebergabe` und `werkzeugstatus` liefern je einen Übungsauftrag und einen Änderungsvorschlag. Für `eigenes` gibst du `uebungsauftrag`, `modul` und `vorschlag` selbst an. |
| `rollensatz` | Optional kannst du den Einstieg ins Rollenspiel umformulieren. Sonst erscheint genau der markierte Anruferzug als Ausgangsäußerung in der Übung und im Entwicklungsfall. |
| `ausgangslage` | Optionaler freigegebener Kontext, mit dem Team und Agentenfall beginnen, zum Beispiel ein vorgemerkter Termin vor einer Korrektur. |

`ableiten` liefert je Markierung eine `teamuebung` mit Rollenauftrag, Abnahmekriterium und Nachbesprechung, eine `agentenaenderung` mit betroffenem Modul und einen `entwicklungsfall`. Die gemeinsame Belegstelle verweist auf Gespräch, Anlass und Antwort. Die Übungen beziehen sich auf die markierte Handlung. Die Zuordnung des Musters und das Urteil über den Verlauf liegen bei der fachkundigen Person.

Nutze für private Ergebnisse `--ausgabe PFAD`. Die Ausgabe landet dann direkt in einer neuen Datei im gewählten vorhandenen Ordner. Ein belegter Dateiname führt zu einer Fehlermeldung. Bei einer Vorführung im Chat eignen sich die mitgelieferten synthetischen Daten.

## Vorher und Nachher vergleichen

1. Stelle **vor dem Abstimmen beider Varianten** einen Prüfsatz aus anderen Anrufen oder unabhängigen Rollenspielen zusammen. Dieser reservierte Teil heißt *Holdout*. Hinterlege in `pruefsatz.json` pro Fall `ursprung`, `vorgabe` und benannte, beobachtbare `kriterien`. Kennzeichne den festgelegten Stand mit `vor_abstimmung_fixiert: true`. Die prüfende Person verwahrt die Fälle. Das Entwicklungsteam erhält nach Abschluss beider Läufe den Bericht.
2. Stimme die Varianten mit den Entwicklungsfällen ab. Halte die beiden fertigen Agentenstände mit unterschiedlichen Kennungen fest, etwa Commit und Konfigurationsstand. Dokumentiere in einem gemeinsamen `aufbau` Kanal, Sprache, Modell- und Werkzeugbedingungen sowie Bewertungsanleitung. Jeder Durchlauf beginnt mit zurückgesetztem Gesprächs- und Werkzeugzustand.
3. Erzeuge zwei leere Laufprotokolle aus dem fixierten Prüfsatz. Die folgende Variante verwendet einen neuen temporären Ordner für das synthetische Beispiel. Für eigene Prüfungen kannst du einen bestehenden privaten Ordner einsetzen.

   ```bash
   arbeit=$(mktemp -d)
   python3 -B "$tool" vorlage "$fall/pruefsatz.json" --version entwurf-a --aufbau telefon-de-1 --ausgabe "$arbeit/vorher.json"
   python3 -B "$tool" vorlage "$fall/pruefsatz.json" --version entwurf-b --aufbau telefon-de-1 --ausgabe "$arbeit/nachher.json"
   ```

4. Spiele die Vorgaben in identischem Wortlaut oder mit denselben freigegebenen Aufnahmen ab. Fülle jede vorbereitete Datei aus. Trage bei `herkunft` für einen beobachteten Lauf `protokolliert` und für erfundene Ergebnisse `synthetisch` ein. Setze die beiden Freigabefelder nach der Prüfung. Jedes fachliche Kriterium braucht `erfuellt` mit `true` oder `false` und einen kurzen `beleg` aus dem konkreten Zug oder Werkzeugereignis. Die Fallvorgabe, Kriterien und vorgesehenen Audioereignisse stehen im Prüfsatz.
5. Führe `vergleichen LERNSET PRUEFSATZ VORHER NACHHER` aus. Der Befehl prüft gemeinsame Ursprünge zwischen Lern- und Prüfdaten, wiederverwendete Ausgangsäußerungen, Fall- und Kriterienkennungen, Versionskennungen und gleichen Aufbau. Die von `vorlage` eingesetzte Prüfsumme bindet jedes Ergebnis an genau diesen Prüfsatz. Verwende für einen geänderten Fall neue Protokolle und neue Läufe. Eine echte fachliche Trennung ähnlich formulierter Fälle hängt von der sorgfältigen Vergabe der Ursprungskennungen ab.

Ein fachlicher Fall gilt als bestanden, wenn alle seine Kriterien erfüllt sind. Die Liste `regressionen` nennt jedes vormals erfüllte Kriterium, das nun fehlschlägt, sowie beobachtete Rückschritte bei Unterbrechung, Hörurteil oder vereinbarten Audiozielen. Ein vollständiger Bericht hat Exitcode 0, auch wenn er Rückschritte enthält. Bei ungültigen oder widersprüchlichen Eingaben meldet der Befehl die betroffene Stelle mit Exitcode 2. Besprich die Änderung samt Beleg. Sobald du die Variante anhand dieser Ergebnisse überarbeitest, gehören die eingesehenen Fälle zum Entwicklungsmaterial. Reserviere für den nächsten unabhängigen Vergleich neue Fälle.

## Audiowerte lesen

Definiere im `audioplan` des Falls die Kennungen für die geplanten Sprecherwechsel (`antworten`) und Unterbrechungen (`unterbrechungen`). Ergänze bei Bedarf ein `hoerkriterium`. Eine prüfende Person oder ein Messgerät erhebt die Werte im vereinbarten Testaufbau. `vergleichen` wertet das bereitgestellte Protokoll aus.

| Angabe im Laufprotokoll | Messung und Auswertung |
|---|---|
| `audio.erstes_audio_ms` | Zeit vom Ende der Nutzerrede bis zum ersten hörbaren Agententon am Empfang, je geplanter Antwort in Millisekunden. `p95_ms` ist der Messwert an der aufgerundeten Position `0,95 × n` der aufsteigend sortierten Werte. Bei kleinen Stichproben liegt diese Position oft beim Maximum. |
| `audio.unterbrechungen` | Pro geplanter Unterbrechung nennt `gestoppt` den Erfolg. Bei `true` misst `abbruch_ms` vom Beginn der neuen Nutzerrede bis zum letzten hörbaren Ton der unterbrochenen Ausgabe. `false` zählt als fehlgeschlagener Versuch. Das Perzentil der Abbruchzeit enthält die erfolgreichen Stopps. Die Erfolgsquote nutzt alle beobachteten Versuche. |
| `audio.hoerurteil` | Bewerte das vorab beschriebene Hörkriterium mit `erfuellt` und einem konkreten `beleg` aus der Hörprobe. |
| `audioziele` im Prüfsatz | Optional vereinbarte Obergrenzen für `erstes_audio_p95_max_ms` und `abbruch_p95_max_ms` und eine Untergrenze `unterbrechung_min_prozent`. `zielpruefung` bewertet die Grenze erst bei vollständig beobachteten geplanten Ereignissen und einem verfügbaren Messwert. Die Beispielgrenzen gelten für das mitgelieferte Rollenspiel. |

Für rein textliche Prüfungen lasse `audio` weg. Einzelne ausstehende Ereignisse können als `null` im Protokoll stehen. Der Bericht nennt dann die vorhandene Stichprobe und offene Zielprüfungen. Fehlen alle Messwerte und Hörurteile, lautet der Stand „keine Audioprüfung“. Unterschiede zwischen den Perzentilen erscheinen nur bei denselben tatsächlich erfassten Ereignissen beider Versionen. Für die Abbruchzeit müssen dies beidseitig erfolgreiche Stopps sein. Positive Zeitdifferenzen bedeuten zusätzliche Wartezeit.

## Stand und Rücknahme

Formatstand 1. Die Werkstatt erstellt Übungsunterlagen, Protokollvorlagen und Berichte. Eine gewünschte Änderung an einem Agenten geht mit dem Entwicklungsfall an einen gesonderten Bauauftrag. Auch ein Modelltraining oder ein Einsatz im Betrieb benötigt eine eigene Entscheidung. Erzeugte Dateien lassen sich im gewählten Arbeitsordner gemäß Aufbewahrungsvereinbarung entfernen. Aus dem DS-Scripts-Stamm prüft `python3 -B -m unittest discover -s tests -p test_gespraechstraining.py -v` die Werkstatt über die regulären Terminalbefehle.
