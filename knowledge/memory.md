# Entscheidungshilfe für Wissen, Rechte und Memory

## Was die Quellen belegen

Die veröffentlichten Paketbeschreibungen wurden für diesen Vergleich abgerufen. Cognee 1.6.21 beschreibt die Verarbeitung von Text zu durchsuchbaren Abschnitten, Entitäten und Beziehungen, datensatzbezogene Speicherung und Löschoperationen. Das macht Cognee zu einem prüfbaren Kandidaten für Zusammenhänge zwischen Dokumenten. Eine extrahierte Beziehung kann falsch sein. Datensätze allein belegen keine durchgesetzte Mandantentrennung. [Cognee](https://pypi.org/project/cognee/1.6.21/)

Microsoft beschreibt GraphRAG 3.3.0 als Forschungsprojekt, überwiegend im Wartungsmodus. Als Vergleichsmethode für übergreifende Fragen ist es interessant. Prüfe Wartung, Indexaufwand und Antwortzeiten vor einer Betriebsentscheidung. Mem0 beschreibt langfristiges Agentengedächtnis. Persönliche Vorlieben benötigen einen anderen Lebenszyklus als versionierte API-Dokumente. [GraphRAG](https://pypi.org/project/graphrag/3.3.0/) · [Mem0](https://pypi.org/project/mem0ai/2.2.1/)

Qdrant liefert eine Vektorsuche, die semantisch verwandte Dokumentabschnitte finden kann. Bei exakten Modell-IDs, Produktcodes und Fehlertexten zusätzlich Wortsuche testen. Amazon Cognito unterstützt Identität und Anmeldung über Benutzerpools. Identität, Toolberechtigung und Wissenssuche sind drei getrennte Entscheidungen. [Qdrant](https://pypi.org/project/qdrant-client/1.21.0/) · [AWS Cognito](https://pypi.org/project/aws-cdk.aws-cognito/)

## Welcher Zugriff gehört wohin?

| Frage | Quelle / Verhalten |
|---|---|
| Welche Schnittstelle hat die installierte LiveKit-Version? | Builder liest SDK-Pin, passende Doku über Docs-MCP oder CLI und prüft die Verwendung mit einem kleinen Test. Doku-Cache mit Quelle, Version und Datum versehen. Einen kompletten Spiegel erst bei Offlinebedarf oder wiederholbaren historischen Builds pflegen. |
| Welche Bedingungen gelten für einen Hotelgast? | Vom Betreiber freigegebene Bedingungen mit Gültigkeitsdatum und Quelle. Bei vielen Dokumenten hybride Suche nach Text und Bedeutung. |
| Ist das Zimmer jetzt verfügbar? | Hotelverwaltung live abfragen. Gelesenen Stand und verbindliche Reservierung als verschiedene Ergebnisse behandeln. |
| Was wollte der Anrufer vor der Unterbrechung? | Kurzlebiger Zustand des laufenden Gesprächs. |
| Wer betreut den Standort, welche Richtlinie gilt dort und wer vertritt die zuständige Person? | Zuerst vorhandene strukturierte CRM-Beziehungen abfragen. Bei verstreuten Dokumenten denselben Fall mit Cognee testen. Jede Kante auf einen zugänglichen Beleg zurückführen. |
| Darf sich der Agent meine Sprache dauerhaft merken? | Nur freigegebene Präferenz an authentifizierte Identität binden. Herkunft, Änderungszeit, Löschung und Widerspruch behandeln. |

## Vergleich vor einer Investition

Erstelle mit der Fachperson einen festen Fragensatz mit erwarteten Antworten und Belegstellen: direkte Fakten, Beziehungen über mehrere Dokumente, unbeantwortbare Fragen, widersprüchliche Fassungen und fremde Kundendaten. Führe ihn erst mit Dateisuche, danach hybrid und erst anschließend mit Graph aus. Gleiche Modelle, Daten und Fragen verwenden. Miss richtige Antwort mit richtigem Beleg, richtige Enthaltung, Antwortzeit am 95. Perzentil, Indexkosten und Aktualisierungsdauer. Prüfe Löschung auch im Suchindex, Graph und Cache. Fremde Daten dürfen in keinem Ergebnis erscheinen. Für Voice zusätzlich die Zeit bis zur ersten hörbaren Reaktion und das Verhalten bei langsamem Tool messen.

Für einen ersten Builder genügen Checkout, Codex, Python und Quellenzugriff. Für Sprachtests kommen Mikrofon, LiveKit-Testprojekt und freigegebene Sprachmodelle hinzu. CRM, Kalender, PMS, Knowledge-Dienst und Memory erhalten getrennte Leserechte und erst bei Bedarf spezifische Schreibrechte. Ein MCP-Server vermittelt Tools, ersetzt aber weder fachliche Berechtigungen noch die Freigabe der angeschlossenen Daten. Ein öffentlicher Docs-Adapter braucht keine Produktionsschlüssel. [LiveKit Agents](https://pypi.org/project/livekit-agents/) · [LiveKit Docs-MCP](https://docs.livekit.io/mcp)

Diese Recherche prüft Funktionsbeschreibungen. Eine Genauigkeits-, Audio- oder Latenzmessung der Anbieter steht aus.
