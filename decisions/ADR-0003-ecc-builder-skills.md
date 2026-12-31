# ADR-0003 · ECC-Fähigkeiten gezielt in den Voice Agent Builder übernehmen

**Status** Angenommen für Builder 1.3.0. ADR-0002 legt das separate Entwicklungsprofil fest.

## Anlass

Das ECC-Manifest meldet auf dem geprüften `main` und im veröffentlichten Paket dieselbe Version. Die tatsächlich geladenen Skills, der Sitzungsstart und der Browserzugang unterscheiden sich. Für einen Voice-Umbau brauchen wir nachvollziehbare Modulfolgen, reproduzierbare Werkzeugkonfigurationen und vergleichbare Betriebskosten.

## Entscheidung

Für eine Übernahme vergleichen wir einen vollständigen Git-Commit mit dem integritätsgeprüften Release. Wir lesen Anleitungen und alle zugehörigen Ressourcen vor der Auswahl. Herkunft, Lizenz und Dateiprüfsummen stehen in `knowledge/ecc-vergleich.json` und beim Skill `werkzeugvertrag`. Das Profil registriert ausschließlich die neun eigenen Builder-Skills. Angepasste Fähigkeiten erhalten eine deutsche Anleitung, einen ausführbaren lokalen Einstieg, definierte Fehlerzustände und Tests.

Die Prüfung einer Moduländerung erzeugt einen Plan der Folgeprüfungen. Bei einer MCP-Anbindung prüfen wir zuerst die lokale Konfiguration. Preise stammen aus den Tarifen für den jeweiligen Einsatz. Reale Gesprächsqualität, Toolrechte und tatsächliche Wirkung prüft der Betreiber anschließend im Testsystem. Für externe Schreibaktionen wird das erwartete Ergebnis vorab benannt und über einen fachlichen Beleg überprüft.

## Folgen und Wiederholung

Der Builder lässt sich aus dem Profil und als registriertes Codex-Plugin verwenden. Die Beispiele laufen mit Python ab 3.11 und Bash. ECC-Hooks, Node-Pakete und der Chrome-MCP gehören nicht zu den Abhängigkeiten dieser drei Prüfwerkzeuge. Eine spätere ECC-Aktualisierung durchläuft denselben Quellenvergleich, die Profiltests und einen neuen versionierten ZIP-Bau. Die Auswahl der Entwicklungs-Skills ändert keine Gesprächslaufzeit.

[Geprüfter ECC-Stand](https://github.com/dsactivi-2/ECC/tree/e6e43109fa6c1226ccdfa479bb968d3fa311b21e/.codex-plugin) · [Veröffentlichtes ECC-Paket](https://www.npmjs.com/package/ecc-universal/v/2.2.3)
