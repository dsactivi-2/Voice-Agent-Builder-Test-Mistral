---
name: modul-regression
description: Ermittle vor und nach einer Änderung an Python-Modulen eines Sprachagenten, welche Verbraucher und Verhaltenstests betroffen sind. Verwende dies bei Fragen zu Importen, zu den Folgen einer Änderung oder zu einer Regression nach einem Umbau.
---

# Geänderte Sprachmodule prüfen

Eine Regression liegt vor, wenn ein zuvor funktionierender Fall nach einer Änderung fehlschlägt. Plane die Prüfung vom geänderten Modul bis zu seinem letzten bekannten Verbraucher.

1. Halte den geprüften Versionsstand, den relativen Modulpfad und die erwartete Änderung am Gespräch fest. Fehlt im neuen Stand eine umbenannte oder gelöschte Datei, untersuche ihren letzten vorhandenen Stand. Prüfe bei mehreren geänderten Dateien die Vereinigung ihrer Verbraucher.
2. Öffne im entpackten Builder oder im Plugin-Verzeichnis das Terminal. Für eine Änderung am Wissensabruf nutze `python3 -B tools/modulpruefung.py voice_runtime/lookup.py`. Für ein eigenes Projekt gib seine Python-Importwurzel an, etwa `python3 -B tools/modulpruefung.py --quelle /projekt/src hotline/wissen.py`. Die Importwurzel ist der Ordner, in dem Python den ersten Teil eines absoluten Importnamens sucht.
3. Lies `direkt`, `indirekt` und `importbelege`. In der Vorlage lädt `voice_runtime/knowledge.py` die Suche innerhalb einer Funktion. Über das Werkzeugregister erreicht ihre Änderung den Einstieg `agent.py`. Untersuche die Fundstellen unter `ungeklaert` und verfolge bei einem Zyklus die beteiligten Dateien einmal. Ergänze bekannte Wege durch Profilkonfiguration, Vorlagenerzeugung und Werkzeugregistrierung.
4. Ordne jedem geänderten Verhalten einen konkreten Prüffall zu. Beim Wissensabruf müssen Textprofil und Sprachwerkzeug für dieselbe synthetische Frage denselben freigegebenen Quellabsatz nennen. Bei einem Rückruf prüfe Einwilligung und wiederholte Zustellung desselben Auftrags. `pruefort` nennt den Arbeitsordner, `pruefungen` enthält offene Vorschläge. Beim Wert `null` ordnest du den Projekt-Testbefehl zu.
5. Vergleiche nach dem Umbau die tatsächlich veränderten Pfade einschließlich lokaler Änderungen mit dem Plan. Ermittle die Importe erneut, führe die zugeordneten Tests im passenden Projektstand aus und halte je Fall Befehl, Testanzahl, Rückgabecode sowie offene Verbindungen fest. Bei einem Fehlschlag vergleiche denselben Fall mit dem letzten geprüften Stand.

Steht im Bericht `alle_dateien_gelesen: false`, behebe die unter `lesefehler` genannten Quellen und prüfe erneut. Bis dahin können weitere Verbraucher fehlen.

Der Builder übernimmt von ECC die belegte Verbraucherliste, den ausführbaren Abnahmetest und den Vergleich des geplanten mit dem tatsächlichen Änderungsumfang. Die Anpassung arbeitet offline mit den Python-Dateien der gewählten Quelle. Grundlage ist `dsactivi-2/ECC` auf Commit `e6e43109fa6c1226ccdfa479bb968d3fa311b21e`. [Modulregression](https://github.com/dsactivi-2/ECC/blob/e6e43109fa6c1226ccdfa479bb968d3fa311b21e/skills/module-regression/SKILL.md) · [Vorlage für Prüfnachweise](https://github.com/dsactivi-2/ECC/blob/e6e43109fa6c1226ccdfa479bb968d3fa311b21e/skills/module-regression/templates/REGRESSION.example.md) · [Änderungsfolgen](https://github.com/dsactivi-2/ECC/blob/e6e43109fa6c1226ccdfa479bb968d3fa311b21e/skills/change-impact/SKILL.md) · [MIT-Lizenz](../werkzeugvertrag/references/ECC-LICENSE)
