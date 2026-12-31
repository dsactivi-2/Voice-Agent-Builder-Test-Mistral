---
name: sprachkosten
description: Vergleiche im Bauinterview die Kosten einer nativen Echtzeit-Sprachverbindung und einer Kaskade aus Spracherkennung, Sprachmodell und Sprachausgabe. Nutze den Skill bei Fragen zu Telefonkosten, Kosten pro Versuch oder Kosten pro erfolgreich erledigtem Gespräch.
---

# Was kostet ein erfolgreicher Anruf?

1. Vereinbare, was fachlich als Erfolg zählt. Für einen Rückruf könnten der einmalig eingetragene Rückrufwunsch und die gesprochene Bestätigung zusammen erforderlich sein. Verwende dieselbe Fallgruppe (Kohorte), Sprache, Telefonstrecke und Anzahl geplanter Anrufversuche für beide Architekturen. Halte je Variante Versuche, belegte Erfolge, Messdatum und Quelle fest.
2. Ermittle den abgerechneten Verbrauch **aller** Versuche, einschließlich Abbrüchen. Bei nativer Echtzeitsprache können eingehende und ausgehende Audiodaten verschiedene Preise haben. Für die Kaskade erhebe die Spracherkennung (STT), das Sprachmodell (LLM) und die Sprachausgabe (TTS) einzeln. Ergänze in beiden Läufen die Telefonie. Technische Wiederholungen zählen zum Verbrauch des jeweiligen Anrufs. Bei einem Rabatt für wiederverwendete Eingaben erfasse deren Menge zum zugehörigen Tarif und ziehe sie von den regulär abgerechneten Eingaben ab.
3. Übertrage die Angaben in eine Arbeitskopie von `fixtures/sprachkosten/vergleich.json`. Ein Tarif braucht seinen Preis, die Bezugsmenge, die Einheit, die Währung, eine datierte Fassung und eine nachprüfbare Quelle. Eine brauchbare Rückfrage ist „Wie viele **abgerechnete** Telefonminuten gab es einschließlich der abgebrochenen Gespräche, und welcher Tarif galt dafür?“ Fehlt ein Beleg, halte die Position bis zur Klärung offen. Für eine Vorführung verwende das mitgelieferte synthetische Beispiel.
4. Starte im entpackten Profilordner oder im Checkout unter `plugins/ds-agent-builder/`. Der Rechner verwendet Python ab 3.11 und liest die angegebene Datei lokal.

   ```bash
   python3 -B tools/sprachkosten.py fixtures/sprachkosten/vergleich.json
   ```

5. Nenne für jede Variante Telefonie, Modell- bzw. Stufenkosten, Versuche und Erfolge, anschließend Kosten je Versuch und je Erfolg. Bei null Erfolgen erhält die letzte Kennzahl `null`. Im Beispiel ist die Kaskade mit 0,0865 EUR je Versuch günstiger. Zwei von vier Erfolgen ergeben 0,173 EUR je Erfolg. Die native Verbindung schließt vier von vier Versuchen für je 0,092 EUR ab. Für die Architekturentscheidung ziehe auch das fachliche Ergebnis und die Hörprobe der betreffenden Fallgruppe heran.

Die Auswertung gehört in den Builder. Das Eingabeformat und die Behandlung von Pauschalen und Taktung stehen in `docs/sprachkosten.md`. Die Anpassung greift die Verbrauchserfassung je Kostenposition aus ECC auf. [ECC-Quelltext am geprüften Commit](https://github.com/dsactivi-2/ECC/blob/e6e43109fa6c1226ccdfa479bb968d3fa311b21e/skills/cost-aware-llm-pipeline/SKILL.md) · [MIT-Lizenz](../werkzeugvertrag/references/ECC-LICENSE)
