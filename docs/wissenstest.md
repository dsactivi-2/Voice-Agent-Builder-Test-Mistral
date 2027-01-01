# Wissenstest · Voice Agent Builder 1.3.1

Der lokale Pilot vergleicht drei einfache Abrufverfahren an denselben synthetischen Daten. Satz A und B enthalten jeweils 20 Fakten, 20 Fragen über zwei verknüpfte Dokumente, zehn fehlende oder widersprüchliche Angaben sowie zehn Rechte- oder Löschfälle. Jeder Satz umfasst zwei fiktive Mandanten.

```bash
bash shell/voice-builder.sh wissenstest pilot --satz A
bash shell/voice-builder.sh wissenstest pilot --satz B
bash shell/voice-builder.sh wissenstest fragen --satz A
```

Die Dateisuche ordnet einzelne Datensätze nach Wortüberschneidungen. Die zweite Suche ergänzt Zeichenfolgen und betrachtet ebenfalls die besten fünf Treffer. Bei Beziehungsfragen führen alle drei Verfahren zwei Abrufe aus. Die Textsuchen verwenden im zweiten Abruf das im ersten Treffer gefundene Team. Der lokale Graph folgt derselben Leitung und ihrer belegten Vertretung. Für eine korrekte Antwort müssen beide Quellen stimmen. Alle drei filtern nach Mandant und aktiven Dokumenten. Der eingegrenzte Pilot verwendet strukturierte Namen und bekannte Fragetypen. Eine höhere Trefferzahl für den lokalen Graphen bei Zweischrittfragen ist kein Leistungsnachweis für Cognee oder ein Sprachmodell.

Zum Vergleich eines echten Adapters exportiert `fragen` dieselben Dokumente und nur die Eingabefelder der Fragen. Gib pro ID genau ein Objekt mit den Feldern `id`, `antwort` und `belege` als JSON-Liste zurück. Bei Enthaltung ist die Antwort `null` und die Belegliste leer. Optional enthält `ms` die gemessene Dauer. Mit `vergleich --satz A --antworten datei.json` prüft der Builder die Antworten. Er zählt korrekte Antworten mit Beleg, korrekte Enthaltungen, Belegfehler und fremde oder gelöschte Belege. Die 95. Perzentile der gemessenen Laufzeiten wird nur bei vollständigen Messdaten ausgegeben. Für eine Kaufentscheidung die Kosten des Testkontos pro Lauf ergänzen und unabhängige echte Fragen fachlich bewerten.
