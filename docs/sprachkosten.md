# Gesprächskosten im Voice Agent Builder 1.3.0

Mit `sprachkosten.py` kannst du berechnen, was ein Anrufversuch und ein fachlich erfolgreich abgeschlossenes Gespräch kosten. Die native Echtzeitverbindung verarbeitet gesprochene Eingaben und erzeugt gesprochene Antworten. Die Kaskade teilt diese Arbeit in Spracherkennung (STT), Sprachmodell (LLM) und Sprachausgabe (TTS). Der Vergleich umfasst bei beiden Varianten die Telefonie.

## Beispiel ausführen

Im Repository liegt das Werkzeug unter `plugins/ds-agent-builder/`. Wechsle mit `cd plugins/ds-agent-builder` dorthin. Im entpackten Profil startest du im Ordner mit `tools/` und `fixtures/`. Python 3.11 oder neuer mit seiner Standardbibliothek genügt.

```bash
python3 -B tools/sprachkosten.py fixtures/sprachkosten/vergleich.json
```

Die Datei verwendet eine **erfundene Tarifkarte vom 10. Februar 2025** und zwei **synthetische Messreihen vom 11. Februar 2025**. In jeder Reihe geht es um dieselben vier deutschen Rückruffälle. Als Erfolg zählt ein einmalig für den vereinbarten Zeitraum vorgemerkter und im Gespräch bestätigter Rückruf.

| Variante | Versuche | Erfolge | Telefonie | Gesamt | Je Versuch | Je Erfolg |
|---|---:|---:|---:|---:|---:|---:|
| Native Echtzeitsprache | 4 | 4 | 0,200 EUR | 0,368 EUR | 0,092 EUR | 0,092 EUR |
| STT/LLM/TTS-Kaskade | 4 | 2 | 0,250 EUR | 0,346 EUR | 0,0865 EUR | 0,173 EUR |

Pro Versuch spart die Kaskade im Beispiel 0,0055 EUR. Je erfolgreichem Rückruf kostet sie 0,081 EUR mehr. Das Ergebnis hängt hier daran, dass zwei ihrer vier Versuche das Erfolgskriterium verfehlen.

## Eigene Messung eintragen

Erstelle eine Kopie von `fixtures/sprachkosten/vergleich.json`. Verwende zusammengefasste Verbrauchsdaten und Belegkennungen. Ein Sprechertext oder eine Aufnahme ist für die Kostenrechnung entbehrlich.

| Feld | Was du einträgst |
|---|---|
| `herkunft`, `waehrung`, `erfolgskriterium` | Verwende `synthetisch` für Beispiele und `praxis` für betriebliche Daten. Lege einen dreistelligen Währungscode wie `EUR` und ein gemeinsames beobachtbares Erfolgskriterium fest. |
| `tarife.<kennung>` | Pro Tarifkennung eine Kostenstufe, die Einheit, den Preis und seine Bezugsmenge. `preis: "0.015"` und `pro: 1000` bedeuten beispielsweise 0,015 Währungseinheiten pro 1000 abgerechnete Zeichen. Trage auch `waehrung`, `stand` als `JJJJ-MM-TT` und eine konkrete `quelle` ein, etwa Vertragsfassung und Positionsnummer. |
| `varianten.realtime`, `varianten.kaskade` | Hinterlege je Lauf die `kohorte` als Kennung derselben Fallgruppe, `stand` als Messdatum, `quelle` als Beleg der Messung sowie die ganzzahligen `versuche` und `erfolge`. Jeder Lauf braucht mindestens einen Versuch. Wiederhole dieselben vorgesehenen Fälle einschließlich der Fehlschläge und Abbrüche. |
| `verbrauch.<kennung>` | Gib pro abgerechneter Position die Gesamtmenge über **alle** Anrufe dieses Laufs als `menge` und die abgelesene `einheit` an. Die Kennung verweist auf den gleichnamigen Tarif. Zahlen sind als JSON-Zahl oder als Zeichenkette mit Dezimalpunkt zulässig. |

Native Sprache benötigt Positionen für die Stufen `realtime` und `telefonie`, die Kaskade für `stt`, `llm`, `tts` und `telefonie`. Eine Stufe kann mehrere Tarife haben, etwa für eingehende und erzeugte Audio-Token. Ein Token ist eine Abrechnungseinheit des jeweiligen Modells. Für Zusatzkosten wie einen berechneten Verbindungsaufbau kannst du eine weitere Tarifkennung der Stufe `telefonie` anlegen. Andere zuordenbare Positionen, etwa die anteilige Raumnutzung, können die Stufe `weitere` verwenden.

Ein abgerechneter Verbrauch von null erhält ausdrücklich `menge: 0`. Bei einem belegten Inklusivtarif kannst du die enthaltene Stufe mit `preis: 0` erfassen und die Pauschale einmal an der gebührenpflichtigen Position ansetzen. Bei Taktung pro Anruf addierst du die **je Anruf** auf Abrechnungstakte gerundeten Mengen. Berechne auch die vom Anbieter angesetzten Wiederholungen, Cache-Rabatte, Mindestgebühren oder Preisstaffeln anhand seiner Abrechnung und verteile sie auf die jeweiligen Tarifpositionen.

## Ergebnis lesen

Das Werkzeug multipliziert je Position die Menge mit dem Preis und teilt durch die Bezugsmenge. Unter `stufenkosten` siehst du die Summen je Stufe. Aus der Summe aller Stufen entstehen die beiden Kennzahlen.

- `je_versuch` teilt die Gesamtkosten durch alle Anrufversuche.
- `je_erfolg` teilt dieselben Gesamtkosten durch die erfolgreichen Gespräche. Bei null Erfolgen stehen hier `null` und ein Hinweis. Die Gesamtkosten und die Kosten je Versuch bleiben ablesbar.
- `differenz_kaskade_minus_realtime` zieht die native Kennzahl von der Kennzahl der Kaskade ab. Ein positiver Betrag bedeutet höhere Kosten der Kaskade. Fehlt einer Seite die Kennzahl je Erfolg, erhält auch ihre Differenz `null`.

Python rechnet mit Dezimalzahlen (`Decimal`) und 34 signifikanten Stellen. Die JSON-Ausgabe enthält Beträge als Dezimalzeichenketten. Dadurch bleiben beispielsweise kleine Bruchteile eines Cents erhalten. Bei Divisionen wie einem Drittel rundet der Rechner auf die verfügbare Präzision.

## Grenzen und Rücknahme

Der Vergleich prüft die gleiche Fallgruppenkennung und Versuchszahl, die Währung aller Tarife sowie die jeweilige Mengeneinheit. Bei widersprüchlichen Einheiten, fehlenden Quellen, unvollständigen Kostenstufen, negativen Beträgen oder einer Bezugsmenge von null beendet sich das Programm mit einem Fehler. Für die Zusammenführung verschiedener Währungen oder Einheiten bereite vergleichbare Werte mit dokumentiertem Kurs bzw. Umrechnungsfaktor vor. Die tatsächliche Übereinstimmung von Testfällen, Nutzungsbelegen, Tarifgültigkeit und Erfolgskriterien prüfst du anhand der Quellen. Ob die Gesprächsqualität genügt, beurteilst du im Hörtest.

Die Rechnung läuft offline auf der angegebenen Datei und schreibt den Bericht in die Terminalausgabe. Eine selbst gespeicherte Berichtskopie kannst du verwerfen und mit neuen Messwerten neu erzeugen. Stand dieses Formats ist Voice Agent Builder 1.3.0. Die Herkunft der Methode und die MIT-Lizenz sind beim Skill `sprachkosten` angegeben.
