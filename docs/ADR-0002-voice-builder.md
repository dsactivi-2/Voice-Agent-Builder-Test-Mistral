# ADR-0002 · Codex Voice Agent Builder als eigenes Entwicklungsprofil

**Status** Angenommen für Version 1.2.0

Das allgemeine GitHub-Arbeitsprofil gilt für die Wartung mehrerer Repositorys. Für Sprachprojekte braucht der Benutzer zusätzlich einen erkennbaren Einstieg mit Bauinterview, Vorlagen und wiederholbaren lokalen Tests.

Der Voice Agent Builder wird als eigenständiger, versionierter Projektordner ausgeliefert. Projekt-Skills, Shell, Planer und Prüfwerkzeuge laufen im Entwicklungsprofil. Eine optionale Codex-Pluginregistrierung macht die Skills auch in anderen Arbeitsordnern verfügbar. Der gemeinsame Profilgenerator für acht Rollen behält seinen Pfad für vorhandene Aufrufer.

Die Sprachvorlage lädt eigene Module für die Aufgaben eines Anrufs. Ihr Versionsstand schließt diese Module ein. In der Laufzeit sind nur die fachlich ausgewählten Werkzeuge verfügbar. Für die Verbesserung nach Gesprächen verwendet der Builder freigegebene Beispiele, dokumentierte Bewertungen und einen separaten Prüfsatz. Ein technischer Profiltest, eine erfolgreiche Ausführung am Fachsystem und eine akustische Freigabe sind unterschiedliche Nachweise.

Fremde Builder-Anleitungen werden in einem benannten Stand mit Herkunft und Lizenz eingebunden. Für ECC 2.2.3 wird die einzelne Anleitung zum Werkzeugdesign verwendet. Eine neue Version erhält ein eigenes Archiv und eine Prüfsumme. Im bisherigen Ordner und Archiv bleibt der frühere Stand nachvollziehbar.
