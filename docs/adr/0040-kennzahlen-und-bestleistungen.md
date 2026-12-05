# ADR 0040: Kennzahlen, Bestleistungen und Ergebnis

- Status: angenommen
- Datum: 27.11.2026
- Aufgabe: #67 (Schritt 44 von 115), Epic #9 Aktives Training und Erfassungsarten
- Anforderungen: FR-05 · FR-25 · FR-28 · FR-29 · FR-30 · FA-RES-02 · FA-RES-03 · FA-RES-04 · E-38 · Abnahmekriterium 22 (Teil 1)
- Bezug: docs/02 §4.4 · ADR 0025 (Abgleich) · ADR 0034 (Erfassungsarten) · ADR 0038 (Training auf dem Server)

## Kontext

Nach dem Training zeigt das Ergebnis Dauer, aktive Zeit, Pausen, Sätze, Volumen, Arbeitszeit, Distanz, Planerfüllung, Bestleistungen und den Vergleich mit dem letzten Mal. Offline muss das Gerät selbst rechnen, maßgeblich ist der Server (ADR 0038). Beide müssen also nach denselben Regeln zu denselben Zahlen kommen. Bestleistungen hängen von früheren Einheiten ab; sie ändern sich, wenn eine Einheit korrigiert, gelöscht, importiert oder beim Zusammenführen von Übungen umgehängt wird. In #64 waren sie vorläufig.

## Entscheidung

### Gemeinsame Rechenregeln

- Die Regeln stehen zweimal: `WorkoutMetrics` (Java) und `core/workout/metrics.ts` (TypeScript). Beide Testsuiten laufen gegen dieselbe Datei `docs/formate/kennzahlen-fixtures.json`. Eine Regeländerung beginnt mit einem Fall in dieser Datei.
- Gerechnet wird in ganzen Zehnteln, damit Rundung in beiden Sprachen gleich ist:
  - Epley nur bis 12 Wiederholungen: `floor((2·W₁₀·(30+r)+30)/60)/10`, bei einer Wiederholung das Gewicht selbst (E-38).
  - Tempo in s/km: `floor((2·10000·d + D₁₀)/(2·D₁₀))`.
  - Planerfüllung: `floor((200·erledigt + geplant)/(2·geplant))` Prozent, ohne geplante Sätze `null`.
- Volumen ohne Aufwärmsätze (FR-25). Bester Satz nach FR-05.
- Aktive Zeit je Satz: Abschluss minus Beginn, sonst Arbeitsdauer, sonst 45 s; die Summe höchstens die Gesamtdauer. Pause = Gesamtdauer minus aktive Zeit (FR-28).
- Intervall: `durationSeconds` ist die Arbeitszeit einer Runde; Arbeitszeit = Dauer × Runden.
- Planerfüllung (FR-29): Ziele des Plans kommen als Momentaufnahme `targets` an der Übung der Einheit mit. Ein Ziel gilt als erfüllt ab 90 % seines Wertes. Ersetzte Übungen zählen als erledigt, übersprungene nicht (Status kommt mit #72).

### Bestleistungen

- Arten in fester Reihenfolge: schwerstes Gewicht (je Wiederholungszahl), geschätztes Maximum, meiste Wiederholungen (nur Körpergewicht), längste Haltezeit, größte Distanz (Ausdauer, Gewicht mit Strecke), schnellstes Tempo (nur Ausdauer, kleiner ist besser), meiste Runden (Intervall). Unterstützte Übungen haben keine.
- Schwerstes Gewicht bei n Wiederholungen schlägt das schwerste frühere Gewicht mit mindestens n Wiederholungen; 100 kg × 6 macht 100 kg × 5 nicht erneut zur Bestleistung.
- Ohne früheren Wert keine Bestleistung; das erste Training ist der Ausgangswert.
- Höchstens eine Bestleistung je Übung und Art in einer Einheit (der beste Satz), auch wenn die Übung zweimal vorkommt.
- Zwei Ebenen:
  - Die Einheit speichert ihre Bestleistungen als Momentaufnahme gegen alle früher begonnenen Einheiten (`workout_session.personal_records`). Das Ergebnis und das Ereignis `PersonalRecordAchieved` beruhen darauf.
  - Die Tabelle `personal_record` hält die aktuellen Bestwerte je Person, Übung, Erfassungsart, Art und Wiederholungszahl (0, wenn nicht zutreffend). Sie wird für die betroffenen Übungen bei Abschluss, Korrektur und Löschung neu berechnet; der erste Satz, der einen Wert erreicht, gewinnt. Nach dem Löschen der Einheit ist ihre Bestleistung weg.
- Import und Zusammenführen erzeugen keine Domänenereignisse (Entscheidung Maurer, 26.11.2026). Danach rechnet `WorkoutRecalculation` alle Einheiten der Person einmal in zeitlicher Reihenfolge neu, speichert nur geänderte und baut `personal_record` neu auf. Statistik (`WeeklyStats`, #87) und Kontrahenten (#94) hängen sich dort ein.

### Gerät und Server

- Das Gerät sendet beim Abschluss seine Werte als `clientMetrics` mit (nur beim Anlegen, nicht gespeichert). Der Server rechnet selbst, übernimmt nur seine Werte und zählt Übereinstimmung bzw. Abweichung von acht Kennzahlen in `gymprint.workout.metrics` (Tag `result` = `match` | `mismatch`), ohne Inhalte zu protokollieren.
- Das Ergebnis zeigt bis zum Abgleich die Gerätewerte mit Hinweis, danach die des Servers.
- Im Training erscheint eine Bestleistung sofort im Bestätigungsband und am Satz (Vergleich mit den früheren Einheiten auf dem Gerät).

### Ergebnis-Bildschirm

- Eigene Route `/result/:id` im Vollbild; nach dem Speichern und aus der Mitteilung „Training gespeichert“ geht es dorthin. Die Detailansicht im Verlauf (#75) bleibt davon getrennt.
- Bewertung als fünf große Flächen (erneutes Antippen nimmt sie zurück) und Notiz, beide lokal über `LocalStore.write` an der Einheit (FA-RES-03). Plätze für die Karten aus #87 und #71 sind vorgesehen. „Fertig“ steht fest unten.
- Vergleich mit der letzten Einheit desselben Programmtags, sonst desselben Plans; ohne sie ein Hinweis, dass der Vergleich beim nächsten Mal erscheint.

## Folgen

- Jede neue Kennzahl oder Bestleistungsart braucht beide Umsetzungen und einen Fall in der Fixture-Datei.
- Kommt eine früher begonnene Einheit erst später an (zweites Gerät, Nachtrag, Abgleich in umgekehrter Zeitfolge), wird eine korrigiert oder gelöscht, rechnet der Server die Momentaufnahmen späterer Einheiten mit denselben Übungen neu (`WorkoutSessionSyncHandler.recalculateLater`, Prüfung #79 am 27.11.2026): neue Version und Meldung an die Änderungsfolge, Wochenwerte folgen, aber kein Ereignis und kein Korrekturzeitpunkt. Vorher blieben sie stehen, und die Kachel „Bestleistungen“ der Statistik zeigte 0, obwohl `personal_record` Einträge hatte. Im Normalfall (neue Einheit ist die jüngste) gibt es keine späteren Einheiten und keine Mehrarbeit.
- Die Neuberechnung liest alle Einheiten einer Person; bei sehr großen Verläufen ist sie teuer, läuft aber nur nach Import und Zusammenführen.
