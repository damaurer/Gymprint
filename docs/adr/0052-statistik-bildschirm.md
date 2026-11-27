# ADR 0052: Statistik-Bildschirm und Fortschritt je Übung

- Status: angenommen
- Datum: 27.11.2026
- Aufgabe: #79 (Schritt 56 von 115), Epic #10 Historie, Dashboard und Statistik
- Anforderungen: FA-STAT-01, FA-STAT-02, FA-STAT-13, FA-STAT-14 · FA-HIST-04 · Abnahmekriterium 22 (Teil 2)
- Bezug: docs/04 §5.8b · ADR 0050 (Wochenwerte, Endpunkte) · ADR 0051 (Diagrammbausteine) · Klärung #23 Punkte 6 und 10

## Kontext

Die Statistik soll alle Kennzahlen und Diagramme für einen Zeitraum zeigen, offline den zuletzt geladenen Stand mit Datum, und eine neue Einheit ohne Neuladen übernehmen. Der Fortschritt je Übung soll als eine Komponente auch in `UebungDetail` und in der Desktop-Spalte der Historie stehen.

## Entscheidung

- **Daten (`core/statistics/statistics.service.ts`):** Kennzahlen und Wochenreihen rechnet `StatisticsService.summary` mit `core/statistics/statistics.ts` aus dem Spiegel `weekly-stat`, sobald die Erstbefüllung abgeschlossen ist (sonst `GET /api/statistics`). Damit sind Kacheln und Wochendiagramme offline aktuell; „Stand vom …“ ist der letzte Abgleich (`syncState.at`).
- Kalender, Verlauf je Übung und Bestleistungen kommen vom Server über `StatisticsService.query`: jede Antwort liegt im `readCache` (Schlüssel `statistics:<art>:…`, 90 Tage) mit Abrufzeit. Beim Wechsel erscheint zuerst der Cache, online folgt der Abruf; offline ohne Cache zeigt die Karte einen Hinweis statt eines leeren Diagramms.
- **Neu laden:** Alle offenen Abfragen hängen an `revision`, der Fassung der gespiegelten Wochenwerte. Sie ändert sich genau dann, wenn der Server eine Woche neu berechnet hat (Einheit gespeichert, korrigiert oder gelöscht). Abfragen beim lokalen Speichern vor dem Abgleich lieferten noch den alten Stand.
- **Zeitraum in der URL** als `?period=3m` (englischer Parametername wie die übrigen Routen, statt `?zeitraum=` aus dem Issue), ohne eigenen Verlaufseintrag je Wechsel (`replaceUrl`).
- **Karten** (`gp-stat-card`: Überschrift, Kernaussage, Diagramm aus #78): Häufigkeit, Trainingszeit, Volumen (Umschalter Gesamt/Nach Muskelgruppe; gestapelt die zwei volumenstärksten Hauptmuskelgruppen und „Weitere“, weil es drei Töne gibt), Muskelgruppen, Fortschritt, Kalender, Bestleistungen. Kernaussagen rechnen aus derselben Reihe wie das Diagramm. Fortschritt, Kalender und Bestleistungen stehen in `@defer (on viewport)`, laden also erst sichtbar.
- **Kennzahlen:** Trainings, Trainingszeit, Ø Dauer, Volumen, Trainingstreue, aktueller Streak (Klärung #23 Punkt 10, ohne Vergleich), längste Streak, Bestleistungen; Veränderung als Text mit Pfeil, Trainingstreue in Prozentpunkten, „kein Vergleich“ ohne Vorwert, für „Gesamt“ keine.
- **Fortschritt je Übung** (`features/statistics/exercise-progress.ts`, `gp-exercise-progress`): Kennzahl je Erfassungsart über `PROGRESS_KINDS` (Kraft: schwerstes Gewicht/geschätztes Maximum; Körpergewicht: Wiederholungen; Halten: Zeit; Ausdauer: Tempo/Distanz; Intervall: Runden), Bestleistungen hervorgehoben, Programmwechsel aus `markers` (#106). `full` mit Suche und zuletzt trainierten Übungen (aus den lokalen Einheiten), ab Desktop als Seitenspalte; `compact` mit „Zuletzt“ und „Bestwert“ in `UebungDetail` (Zeitraum 1 Jahr) und in der Historie nur ab Desktop (dort ist die Spalte sichtbar). Bereiche `exercises` und `history` melden dafür die Texte `statistics` an.
- **Kalender:** Smartphone ein Monat mit Blättern im Zeitraum, ab 600 px das Jahresraster (höchstens 53 Wochen); Antippen öffnet die letzte Einheit des Tages.
- **Leerzustand:** ohne Training `gp-empty-state`; mit weniger als zwei Wochen mit Training ein Hinweis und die Werte je Woche als Tabelle.
- Ernährung (FA-STAT-12) und Körperdaten (FA-STAT-10) haben noch keine Karte; sie kommen mit #93 bzw. #105 und erscheinen nur mit Daten.

## Folgen

- Neue Statistik-Abfragen nur über `StatisticsService.query` (Cache, Offline, Neu laden).
- E2E-Hilfen für Einheiten liegen in `frontend/e2e/sessions.ts` (aus `history.e2e.ts`).
