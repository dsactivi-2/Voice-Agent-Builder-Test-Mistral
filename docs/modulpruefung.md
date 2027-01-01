# Modulprüfung · Voice Agent Builder 1.3.0

Mit der Modulprüfung ermittelst du, welche Python-Dateien von der Änderung an einem Sprachmodul betroffen sein können. Sie liest den Syntaxbaum, also die von Python erkannte Struktur des Quelltexts. Daraus gewinnt sie Importstellen mit Dateinamen und Zeilennummern. Der Bericht enthält die Verbraucher und einen Plan für Verhaltenstests.

## Voraussetzung und Aufruf

Für die Analyse reichen Python 3.11 oder neuer und die Standardbibliothek. Im entpackten Builder und im installierten Plugin startest du sie aus dessen Ordner. Die mitgelieferte Sprachvorlage wird anhand des Builder-Standorts geöffnet. Der native Plugin-Cache hält sie in einem Archiv, das der Builder zur Analyse in einem temporären Verzeichnis öffnet.

```bash
python3 -B tools/modulpruefung.py voice_runtime/lookup.py
```

Im DS-Scripts-Checkout funktioniert derselbe Aufruf über den Plugin-Pfad.

```bash
python3 -B plugins/ds-agent-builder/tools/modulpruefung.py voice_runtime/callback.py
```

Für eigene Projekte gib die Importwurzel an. Wenn deine Anwendung `hotline.wissen` aus `/projekt/src/hotline/wissen.py` importiert, verwende folgenden Aufruf. Liegen Quellmodule und Tests im selben Importbaum, schließt die Analyse auch dessen Testdateien ein.

```bash
python3 -B tools/modulpruefung.py --quelle /projekt/src hotline/wissen.py
```

## Ergebnis lesen

| Feld im JSON-Bericht | Bedeutung |
|---|---|
| `quelle`, `modul` | Untersuchte Vorlage oder gewählter Quellordner und die geänderte Datei |
| `direkt` | Dateien mit mindestens einer Importstelle zum geänderten Modul |
| `indirekt` | Weitere Dateien, die über eine Kette lokaler Importe erreicht werden. Jede Datei erscheint einmal. |
| `importbelege` | Betroffene Paare von Importeur und importierter Datei mit einsbasierter Quellzeile |
| `zyklusbeispiel` | Bei gegenseitigen Abhängigkeiten ein geschlossener Importpfad im betroffenen Teil des Projekts |
| `ungeklaert` | Offene Importstellen im gesamten untersuchten Baum. Ein dynamischer Import in einer weiteren Datei könnte ebenfalls auf das geänderte Modul zeigen. |
| `pruefort`, `pruefungen` | Arbeitsordner, fachliche Prüffälle, gegebenenfalls ausführbare Befehle und der Status „noch auszuführen“ |

Für `voice_runtime/lookup.py` erscheint `voice_runtime/knowledge.py` als direkter Verbraucher. Die Suche wird beim Bau des Sprachwerkzeugs in einer Funktion importiert. Über weitere Module erreicht sie unter anderem `agent.py`. Der Plan nennt den Test für den Quellabsatz im Textprofil und den Laufzeittest für den erzeugten Worker. Letzterer prüft mit demselben synthetischen Hoteldokument auch das registrierte Sprachwerkzeug. Für `voice_runtime/callback.py` kommt der Vertragstest für den Rückruf hinzu.

Führe die Vorlagentests im DS-Scripts-Checkout derselben Version mit der eingerichteten Projekt-Testumgebung aus. Dazu gehören die Abhängigkeiten der Sprachvorlage und das mitgelieferte Paket `voice_hormones`. Die Installationsbefehle stehen im Checkout unter `docs/projektpruefung.md`.

Im eigenen Projekt zeigt der Scanner betroffene Dateien mit den Namensmustern `test_*.py` oder `*_test.py`. Für direkt von `unittest.TestCase` oder `unittest.IsolatedAsyncioTestCase` abgeleitete Testklassen erzeugt er einen gezielten Standardbibliothek-Befehl. Bei anderen Testläufern oder fehlenden Testdateien steht `befehl` auf `null`. Ordne dann den passenden Projekt-Testbefehl zu. Prüfe im Ergebnis die Zahl der tatsächlich gelaufenen Tests, ihre fachlichen Aussagen und den Rückgabecode.

## Abdeckung und Grenzen

Die Analyse läuft lesend und wertet auch bedingte oder in Funktionen geschriebene Importe aus. Sie löst absolute Namen anhand der Quellwurzel und relative Namen anhand des jeweiligen Pakets auf. Bei `from paket import modul` berücksichtigt sie das passende Untermodul und vorhandene Paketinitialisierer (`__init__.py`). Auch Verzeichnisse ohne Initialisierer können Teile eines Importnamens bilden.

Bei `importlib.import_module("paket.modul")` und `__import__("paket.modul")` wird ein einzelner fester absoluter Modulname verfolgt. Für zur Laufzeit gebildete Namen, relative dynamische Aufrufe, unklare Paketexporte und fehlende Ziele nennt der Bericht die Fundstelle. Namen aus der Standardbibliothek werden als bekannt behandelt, sofern kein lokales Modul dieses Namens vorliegt. Starte eine manuelle Prüfung insbesondere bei Importpfadänderungen, zur Laufzeit neu belegten Aliasen, ausgeführten Zeichenketten oder Plugins aus Paketmetadaten. Solche Lademechanismen, Aufrufbeziehungen, registrierte Werkzeuge und externe Dienste erfordern eigene Belege.

Untersucht werden reguläre `.py`-Dateien unterhalb einer Importwurzel. Symbolische Links, verborgene Einträge, `__pycache__`, `venv`, `site-packages` und `node_modules` werden übersprungen. Bei einem `src`-Layout mit Tests neben `src` ordnest du die betreffenden Tests zusätzlich aus dem übergeordneten Projekt zu. Bei verschobenen oder gelöschten Dateien kannst du denselben Aufruf am vorherigen Quellstand wiederholen.

Exit-Code 0 bedeutet, dass der Plan erstellt wurde. Ein ungültiges oder unlesbares Zielmodul und mehrdeutige Modulnamen führen zum Abbruch. Unlesbare oder syntaktisch fehlerhafte Nachbardateien stehen unter `lesefehler`. Bei `alle_dateien_gelesen: false` kann der Bericht weitere Verbraucher übersehen. Prüfe die genannten Dateien und wiederhole die Analyse. Die Analyse endet mit dem Bericht auf der Standardausgabe. Die vorgeschlagenen Tests starten mit einem eigenen Aufruf. Zur Rücknahme genügt es, eine selbst gespeicherte Berichtskopie zu entfernen.

Die Arbeitsweise und der Herkunftsnachweis für die ausgewählten Texte aus ECC stehen im mitgelieferten Skill `modul-regression`. Dessen relativer Lizenzlink funktioniert auch offline.
