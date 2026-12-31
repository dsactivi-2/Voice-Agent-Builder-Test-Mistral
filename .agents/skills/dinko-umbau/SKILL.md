---
name: dinko-umbau
description: Dinkos bestehenden LiveKit-Agenten für einen anderen Use Case analysieren, kopieren, anpassen und gegen den Originalfall testen.
---

Fordere lokalen Repo-Pfad, neuen Use Case, Sprache, unverzichtbare Aktionen und zwei Beispielgespräche an. Beginne lesend mit git status und git rev-parse HEAD. Unterscheide dinko_v2_livekit.py und dinko_kampagne_livekit.py. Ermittle beim gewählten Einstieg die importierten Module, AgentSession, Modell, Sprache, Prompt, Kampagnenzustand, Abschlussaktion und externe Tools. In dinko_kampagne/ liegen u. a. prompts.py, dialog.py, hormones.toml, airtable.py und ishod.py. Prüfe ihre tatsächliche Verwendung am gewählten Commit.

Lege eine Zuordnung Quelle → Ziel → Test vor. Entferne Kampagnenannahmen wie Verkaufsabschluss, Kontaktstatus und Pflichtfragen aus der neuen Rolle. Ersetze Produktwissen, Einwilligung, Gesprächsende und Übergabe bewusst. Prüfe eingebettete Begrüßungen, Toolbeschreibungen, Locale und Fallback-Texte auf Reste der Ausgangssprache. Wähle den zum konkreten Modell passenden Hormone-Adapter. Gib keine Ziel-IDs oder Credentials aus der Ausgangskampagne weiter.

Nach dem Bauauftrag in separatem Branch arbeiten. Ausgangstests ausführen, neue Fälle hinzufügen und ausschließlich simulierte Geschäftssysteme bis zur gezielten Freigabe verwenden. Prüfe fachfremde Rückfrage, Korrektur, Gesprächsabbruch, Verbindungsende, doppelte Zustellung und falschen Mandanten. Wiederverwendung erst bestätigen, wenn der neue Test keine Aktionen im ursprünglichen Konto auslöst.

Wende vor einem Modulwechsel zusätzlich `modul-regression` auf den Checkout der betreffenden Dinko-Version an. Leite einen Prüffall für die geänderte Rolle und einen für das weiterverwendete Verhalten ab.
