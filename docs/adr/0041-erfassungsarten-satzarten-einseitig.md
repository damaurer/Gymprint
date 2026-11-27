# ADR 0041: Erfassungsarten I – Körpergewicht, Unterstützung, Einseitig, Satzarten, Anstrengung und Notiz

- Status: angenommen
- Datum: 27.11.2026
- Aufgabe: #68 (Schritt 45 von 115), Epic #9 Aktives Training und Erfassungsarten
- Anforderungen: FA-TYPE-00 · FA-TYPE-02 · FA-TYPE-03 · FA-TYPE-07 · FA-TYPE-09 · FA-LOG-04 · FA-LOG-05 · FA-LOG-06 · E-33
- Bezug: docs/04 §5.7 · ADR 0034 (Erfassungsarten im Plan) · ADR 0038 (Training auf dem Server) · ADR 0040 (Kennzahlen)

## Kontext

Bis #67 erfasste das Training jede Art mit denselben Zahlenfeldern, jede Seite einseitiger Übungen als eigenen Satz und jeden Satz als „normal“. Satzart, Anstrengung (RPE) und Notiz kannte der Server schon (`LoggedSet`), das Gerät setzte sie nie. Unterstützte Übungen hatten keine Bestleistung, Körpergewicht mit Zusatzgewicht nur „meiste Wiederholungen“.

## Entscheidung

### Erfassung im Training

- Der aktive Satz bleibt eine Komponente (`gp-active-set`), die sich nach `TRACKING_SPECS` richtet, statt je Art eine eigene Komponente: Körpergewicht zeigt Wiederholungen zuerst und das Zusatzgewicht eingeklappt („+ Zusatzgewicht“), Unterstützung beschriftet das Gewicht als „Unterstützung“ und belegt es mit dem Standard der Art vor. Halten, Intervall und Ausdauer mit eigenen Timern folgen in #69 und können dann eine eigene Eingabe bekommen; die Schnittstelle (Werte, `markChange`, Abschluss im Training) bleibt dieselbe.
- **Satzart** (FA-LOG-05): Chip am aktiven Satz, ein Tippen schaltet normal → Aufwärmen → Drop → bis Versagen. Satzart, Anstrengung und Notiz liegen als `mark` an der Übung des aktiven Trainings und gelten nur für den nächsten Satz (anders als geänderte Werte, die als `carry` weiter gelten). Rückgängig stellt sie wieder ein, die Korrektur im Sheet ändert sie.
- **Aufwärmsätze verbrauchen keinen Zielsatz.** Sie erscheinen in der Einheit und in der Satzliste („Aufwärmen“ ohne Nummer), zählen aber nicht für Fortschritt, Vorbelegung, Planerfüllung, Volumen und Bestleistungen. Die Nummer eines Satzes zählt nur Arbeitssätze.
- **Anstrengung und Notiz** (FA-LOG-04) nur mit den Einstellungen `logEffort` bzw. `logNote` aus #51. Anstrengung ist RPE auf der Skala 6, 7, 7,5, 8, 8,5, 9, 9,5, 10 mit Wiederholungen in Reserve (10 − RPE) als Hinweis; erneutes Tippen nimmt sie zurück. Die Notiz gilt beim Verlassen des Felds (höchstens 500 Zeichen wie `LoggedSet.MAX_NOTE`).
- **Einseitig** (FA-TYPE-07): Die Satzpaare aus dem Plan (ADR 0034) bleiben zwei `LoggedSet` mit `side`. Das Training zeigt „Links“ und „Rechts“ nebeneinander, die aktive Seite hervorgehoben, und bearbeitet sie darunter mit den großen Zahlen; die Felder in voller Breite bleiben auf dem Smartphone bedienbar. Links heißt der Knopf „Seite abschließen“, ohne Pause; rechts „Satz abschließen“ mit der Pause des Paars. Ein Satz gilt erst mit beiden Seiten als fertig. Die Seite des nächsten Satzes folgt aus dem letzten erfassten (nach links kommt rechts), die rechte Seite erbt die Satzart der linken; so bleiben auch Aufwärmsätze Paare.
- **Erfassungsart im Training wechseln** (FA-TYPE-03) über das Sheet aus #60 mit den für die Übung erlaubten Arten und „Einseitig“, nur für dieses Training (die Übernahme als Übungseinstellung folgt mit #71). Eine Übung der Einheit hat genau eine Art: Ohne erfasste Sätze wird sie umgestellt; mit erfassten Sätzen bleiben diese stehen, und die offenen Zielsätze folgen als neue Übung derselben Übung in der neuen Art. Die Rechenregeln führen beide unter derselben Übung (wie eine zweimal trainierte Übung).

### Rechenregeln (Ergänzung zu ADR 0040)

Neue Fälle in `docs/formate/kennzahlen-fixtures.json`, gleich in `WorkoutMetrics` und `metrics.ts`:

- Sätze der Einheit: einseitig zählt ein Paar (rechte Seite direkt nach der linken) als ein Satz. Aktive Zeit und Volumen zählen beide Seiten.
- Bestes Set je Art: Körpergewicht nach Zusatzgewicht (fehlend 0), Unterstützung nach **geringster** Unterstützung (fehlend 0), dann mehr Wiederholungen.
- Neue Bestleistung `least_assistance` (kg, weniger ist besser) je Wiederholungszahl: weniger Unterstützung als alles, was früher mit mindestens so vielen Wiederholungen nötig war (FA-TYPE-09). Körpergewicht bekommt zusätzlich `heaviest_weight` für das Zusatzgewicht, wenn eins da ist. Die Tabelle `personal_record` braucht dafür keine Änderung (Art als Text, Wiederholungen im Schlüssel).
- Übersicht je Übung (`summary` bzw. `exerciseSummary`) ohne Aufwärmsätze: Sätze, Aufwärmsätze, Wiederholungen gesamt, Volumen (nur Wiederholungen mit Gewicht), Arbeitszeit, Distanz, bestes Set und Seitenvergleich (Wiederholungen und Zeit je Seite). Das Ergebnis zeigt sie je Übung; die Historie (#75) und die Statistik (#87) nutzen dieselbe Funktion.
- Der Vergleich mit dem letzten Mal nutzt bei Körpergewicht und Unterstützung das beste Set; bei Unterstützung ist weniger „besser“ (`assistKg`).

## Folgen

- Bestehende Einheiten ändern ihre Satzzahl, sobald sie neu berechnet werden (Korrektur, Import, Zusammenführen): einseitige Paare zählen dann einfach. Es gibt bisher nur Testdaten; eine Migration ist nicht nötig.
- Einen einseitigen Aufwärmsatz links gefolgt von einem Arbeitssatz rechts lässt die Oberfläche nur über die Korrektur zu; die Rechenregeln werten dann jede Seite für sich.
- Neue Eingabekomponenten für Timer-Arten (#69) und Runden-Formate (#70) hängen sich an dieselbe Stelle im Training.
