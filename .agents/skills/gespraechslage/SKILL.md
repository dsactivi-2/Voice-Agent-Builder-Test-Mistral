---
name: gespraechslage
description: Gesprächssteuerung mit voice-hormones planen, einbauen und getrennt von Kundenwissen testen.
---

Im Bauinterview reichen die Regeln unten. Für einen späteren Einbau nutze die [Profilreferenz](https://github.com/dsactivi-2/voice-hormones/blob/f29234dbfefed66a1cfc71b4f6962caa5906f8e6/docs/PROFIL.md) und die [Adapterreferenz](https://github.com/dsactivi-2/voice-hormones/blob/f29234dbfefed66a1cfc71b4f6962caa5906f8e6/docs/ADAPTER.md) oder die entsprechenden Dateien im lokalen Checkout. Im Schwesterrepo voice-hormones-berater vertiefen die Skills voice-hormones-dosierung, voice-hormones-profil, voice-hormones-anweisungen und voice-hormones-einbau die Auswahl, Schwellen, Texte und Adapter. Der mit DS-Scripts ausgelieferte Wizard enthält das Wheel 0.3.1. Vergleiche den Paketstand vor jeder Übernahme.

Die fünf technischen Zustandswerte cortisol, dopamin, oxytocin, adrenalin und gaba steuern über Grundwerte, Lagen-Deltas, Abklingen, geordnete Regeln und kurze Anweisungen das Gespräch. Sie beschreiben das Verhalten der Software. Leite daraus keine Diagnose oder körperliche Messung ab. Beginne ausgeschaltet, teste ein passendes Referenzprofil und ändere pro Vergleich nur einen Mechanismus. Kopiere Profile vor Änderungen. Prüfe „endgültiges Nein“, schlechte Nachricht, Zeitdruck, Erholung nach Ärger und frischen Zustand beim nächsten Anruf. Speichere diese Werte standardmäßig nur in der jeweiligen Sitzung.

Der vorhandene Wizard baut eine STT–LLM–TTS-Kaskade und unterstützt aus, verkauf, support, recruiting und individuell. Individuelle deutschsprachige TOML-Dateien brauchen die Profilvalidierung des Wheels. Dinkos native Realtime-Strecke ist ein eigener Integrationspfad: ermittle Modell, Adapter, Delegation und Audio-Unterbrechungen am konkreten Einstieg. Der Kaskadentest ersetzt keinen Hörtest.
