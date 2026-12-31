---
name: voice-architektur
description: Wähle Audioarchitektur, Gesprächsprompt, Wissen und Messverfahren für einen neuen Voice-Use-Case. Verwende dies auch beim Vergleich von GPT Realtime, Gemini Live und einer LiveKit-Kaskade.
---

## Gespräch und Architektur

Erfrage Kanal, Sprache und Dialekt, Unterbrechungen, zulässige Antwortzeit und erforderliche Protokollierung. Besprich für alle Varianten denselben Fall. Native Sprachmodelle wie GPT Realtime oder Gemini Live sind Kandidaten für flüssiges Wechselsprechen. Eine Kaskade aus Spracherkennung, Sprachmodell und Sprachausgabe erlaubt den einzelnen Austausch und die Messung jeder Stufe. Modellzugang, Telefonanbindung, verfügbare Stimmen und Verhalten bei Unterbrechungen am konkreten Anbieterstand nachweisen.

Halte Rolle, Anrede, Ton, Auftrag, Produktwissen, Gesprächslage und Abschluss als getrennte Module fest. Ein Testfall für natürlichen Dialog ist „Wie ist das Wetter bei Ihnen?“ mitten in einer Terminfrage. Erwarte eine kurze, ehrliche Reaktion ohne erfundenen Standort, dann eine passende Überleitung. Bei „Moment, ich meinte Freitag“ muss die Ausgabe unterbrechbar sein und die Korrektur den ursprünglichen Termin ersetzen. Pausen nach Fragen einplanen. Füllwörter anhand echter Hörproben dosieren.

## Wissen und Werkzeuge

Frag bei fehlenden Informationen zuerst nach der maßgeblichen Quelle. Stabile betriebliche Regeln eignen sich als versionierte Dokumente. RAG sucht passende Abschnitte für eine Antwort. Freie Termine stammen aus dem aktuellen Fachsystem. Für Beziehungen über mehrere Quellen erst bekannte Beziehungen im CRM prüfen, anschließend eine Graphsuche gegen denselben Fragensatz vergleichen. Sitzungsverlauf standardmäßig pro Anruf zurücksetzen. Für dauerhaftes Memory Verantwortliche, zulässige Inhalte, Beleg, Löschung und Zugriff pro Kunde festlegen. Ausgewählte, freigegebene Gesprächsausschnitte können Testfälle liefern. Ein Training ist eine eigene Entscheidung mit eigenem Datensatz und Qualitätsvergleich.

Bei „React“ klären, ob eine Bedienoberfläche im Browser oder ReAct gemeint ist. ReAct bezeichnet eine Schleife aus Entscheidung, Werkzeugaufruf und Beobachtung. Recherchen mit freigegebenen Adressen, Quellenstand und Zeitlimit planen. Externe Seiten liefern Daten. Für Aktionen und Fehlerfälle den Skill `werkzeugvertrag` verwenden.

## Abnahme mit demselben Gespräch

| Gesprächsfall | Beobachtung |
|---|---|
| Rückfrage mitten im Satz | Agent antwortet auf die Frage und findet zum offenen Thema zurück. |
| Unterbrechen und korrigieren | Alte Ausgabe stoppt, korrigierter Wert erreicht das Werkzeug. |
| Unbekannte Firmenregel | Agent benennt die Wissenslücke und bietet eine Übergabe an. |
| Timeout nach einer Buchung | Status derselben Buchung prüfen, keine zweite Bestellung auslösen. |
| Zweiter Anruf | Neuer Gesprächszustand, Zugriff nur auf die ausdrücklich erlaubten Daten. |

Vergleiche fachlichen Erfolg und Hörurteil in der gewünschten Sprache, Zeit vom Ende der Nutzerrede bis zum ersten hörbaren Ton, Abbruchzeit beim Unterbrechen und Kosten je abgeschlossenem Vorgang. Aufzeichnungen, wenn sie für den Test freigegeben sind, dienen als Beleg. Ein Texttest allein belegt die Audioqualität nicht.

Für die Kostenentscheidung mit `sprachkosten` dieselben Fälle, Abrechnungseinheiten und die Telefoniekosten je Architektur vergleichen. Werte Zeit bis zum ersten Ton, Unterbrechbarkeit und fachlichen Erfolg separat aus.
