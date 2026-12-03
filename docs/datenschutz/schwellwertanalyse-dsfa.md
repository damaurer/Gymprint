# Schwellwertanalyse: Datenschutz-Folgenabschätzung für Gymprint (Art. 35 DSGVO)

Entwurf #129, Stand 03.12.2026. Keine Rechtsberatung; die Entscheidung trifft der Verantwortliche.

## Frage

Ist für Gymprint eine Datenschutz-Folgenabschätzung (DSFA) nötig, weil die Verarbeitung voraussichtlich ein hohes Risiko
für die Rechte und Freiheiten der Betroffenen hat?

## Prüfung gegen die Liste der Aufsichtsbehörden (DSK, „Muss-Liste“) und die Kriterien der Artikel-29-Gruppe (WP 248)

| Kriterium | Trifft zu? | Begründung |
|---|---|---|
| 1 Bewertung oder Scoring, Profilbildung | teilweise | Der KI-Trainer und automatische Vorschläge bewerten Trainingsleistung und schlagen Planänderungen vor. Keine Entscheidung mit rechtlicher oder ähnlich erheblicher Wirkung: Vorschläge gelten erst nach Annahme durch die Person, „Automatisch nach Leistung“ ist standardmäßig aus. |
| 2 Automatisierte Entscheidung mit Rechtswirkung | nein | Keine; jede Änderung braucht die Zustimmung der Person. |
| 3 Systematische Überwachung | nein | Keine Überwachung öffentlich zugänglicher Bereiche; Standort nur einmalig und auf Wunsch, nicht gespeichert. |
| 4 Besondere Kategorien (Art. 9) | ja | Gesundheitsangaben (Körperdaten, Einschränkungen) mit ausdrücklicher Einwilligung. |
| 5 Umfangreiche Verarbeitung | nein | Geschlossener Kreis eingeladener Mitglieder (Auslegung docs/03 B2: bis etwa 500 aktive Personen). |
| 6 Zusammenführen von Datensätzen | nein | Keine Verknüpfung mit Daten aus anderen Quellen; Import nur eigener Sicherungen. |
| 7 Schutzbedürftige Betroffene | nein | Erwachsene Mitglieder; kein Beschäftigungsverhältnis, keine Minderjährigen als Zielgruppe [Mindestalter in den Nutzungsbedingungen festlegen]. |
| 8 Innovative Technologie | ja | Einsatz eines großen Sprachmodells (KI-Trainer), Spracherkennung auf dem Gerät. |
| 9 Verarbeitung hindert an Rechtsausübung oder Vertrag | nein | Alle Funktionen außer dem Grundtraining sind freiwillig und einzeln abschaltbar. |

Zwei Kriterien treffen zu (4 und 8), eines teilweise (1). Nach WP 248 ist bei zwei oder mehr Kriterien in der Regel eine
DSFA durchzuführen. Die DSK-Liste nennt unter anderem den Einsatz künstlicher Intelligenz zur Steuerung der Interaktion
mit Betroffenen oder zur Bewertung persönlicher Aspekte als DSFA-pflichtig.

## Risikomindernde Umstände

- Gesundheitsangaben nur mit eigener Einwilligung, nie an Administration oder Kontrahenten, Widerruf mit Schwärzung.
- Das Sprachmodell erhält nur anonymisierte Daten (Platzhalter, Vergröberung, Maskierung freier Texte, Kanarientest
  `AnonymizationIT`, Überwachung im Betrieb). Restrisiko: freie Texte der Person.
- KI-Funktion abschaltbar; keine automatische Änderung ohne Zustimmung.
- Server und Sicherungen in Deutschland, ausgehender Verkehr nur über Freigabeliste, keine Inhalte in Logs.
- Kontrahenten-Modus: eigene Einwilligung, nur persönlich verbundene Personen, Prüfmatrix, kurze Fristen.

## Ergebnis (Empfehlung)

**Eine DSFA wird empfohlen**, beschränkt auf zwei Verarbeitungen:

1. **Gesundheitsangaben im Fitnessprofil und ihre Nutzung durch den KI-Trainer** (V3 mit V5 im Verarbeitungsverzeichnis).
2. **KI-Trainer mit externem Sprachmodell**, insbesondere Restrisiko der Re-Identifizierung über freie Texte und
   Wechsel des Anbieters (V5).

Für die übrigen Verarbeitungen (Training, Ernährung, Gyms, Kontrahenten-Modus, Benachrichtigungen, Betrieb) ergibt die
Schwellwertanalyse kein voraussichtlich hohes Risiko; die Maßnahmen im Verarbeitungsverzeichnis genügen.

Die DSFA kann die vorhandenen Nachweise verwenden: docs/02 §3.7.16 (Anonymisierung), ADR 0070, ADR 0078 (Fitnessprofil),
docs/03 B6 und B8, Tests `AnonymizationIT` und `OnboardingIT`. Sie ist vor der Veröffentlichung (#130) abzuschließen und
bei einem Wechsel des KI-Anbieters oder neuen Gesundheitsfeldern zu wiederholen.

| Entscheidung des Verantwortlichen | |
|---|---|
| DSFA durchführen | [ja / nein, Begründung] |
| Datum, Name | [ ] |
