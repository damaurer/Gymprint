# ADR 0091: Mitteilungen im Kontrahenten-Modus (Trainingsstart und Bestleistungen)

- Status: angenommen
- Datum: 28.11.2026
- Aufgabe: #118, Epic Kontrahenten-Modus (#19)
- Anforderungen: FR-33, FR-34, FA-RIVAL-08 bis FA-RIVAL-12, FA-RIVAL-17, FA-RIVAL-21, TNFA-05, TNFA-15 · docs/02 §3.8a · docs/04 §5.23
- Bezug: ADR 0088 (Modul, Einwilligung) · ADR 0089 (Verbindungen) · ADR 0064 (Web Push) · ADR 0040 (Kennzahlen und Bestleistungen) · ADR 0023 (Outbox)

## Kontext

Verbundene Kontrahenten sollen sofort erfahren, wenn jemand ein Training startet, und nach kurzer Sammelzeit, wenn jemand eine Bestleistung aufstellt. Bestleistungen rechnete der Server bisher erst beim Abschluss einer Einheit (`SessionCalculator`); eine Mitteilung „im Training“ braucht sie aber schon während des Trainings, und ein Satz kann im Sammelfenster zurückgenommen werden. Zugleich darf nichts doppelt ankommen (TNFA-15), auch wenn mehrere Instanzen laufen, ein Gerät denselben Stand mehrfach sendet oder ein Push-Dienst langsam antwortet.

## Entscheidung

### Entstehen

- **Start:** `RivalEventService.onStarted` hört auf `WorkoutStarted` (Outbox) und legt je Training genau ein Ereignis `started` an (Teilindex `ux_rival_event_started` auf Person und Training). Gespeichert werden nur Planname und Zahl der Übungen; Ende und Dauer eines Trainings verlässt das Modul `workout` nie.
- **Bestleistungen im Training:** `ActiveWorkoutSyncHandler` rechnet bei jedem gespeicherten Stand des aktiven Trainings die aktuellen Bestleistungen über `LiveRecords` (dieselben Regeln `WorkoutMetrics.records` wie beim Abschluss, frühere Sätze aus `WorkoutStore.setsOf`). Ändert sich die Menge (SHA-256 in `active_workout.record_digest`), veröffentlicht er `WorkoutRecordsChanged` mit der **vollständigen** aktuellen Liste. Fehlt ein Satz darin (zurückgenommen über `removedSetIds`, korrigiert, verworfen), fällt er aus dem Sammelereignis.
- **Rückfall offline:** Kam das Training nie als aktives Training an (ganz offline, Abschluss beim Abgleich), meldet `PersonalRecordAchieved` aus dem Abschluss die Bestleistungen. Es trägt jetzt Training, Übungsname, bisherigen Wert, Zahl früherer Trainings und Zeitpunkt des Satzes (`RecordDetail`; ohne Zeitpunkt das Ende der Einheit, damit ein altes Training nicht als frisch gilt). Schon im Training gemeldete Sätze überspringt der Dienst (eindeutig je Person, Satz und Art in `rival_event_record`). Importe erzeugen keine Ereignisse (Entscheidung vom 26.11.), Korrekturen und Neuberechnungen rufen den Rechner ohne Meldung auf.
- **Was mitgeteilt wird:** `RivalEventRules.shareable` (Client `shareableRecord`, gemeinsame Fälle in `docs/formate/kontrahenten-mitteilungen-fixtures.json`): Arten nach FR-33 ohne „geringste Unterstützung“, die Übung kommt in mindestens zwei früheren Trainings vor, der Wert ist plausibel (höchstens das Doppelte des bisherigen Werts, beim Tempo höchstens doppelt so schnell; ohne bisherigen Wert keine Mitteilung). Je Übung und Art zählt der jeweils neueste Satz.
- **Sammeln:** Je Training gibt es höchstens ein Ereignis im Zustand `collecting` (Teilindex). Jede neue Bestleistung (Satz und Art, die noch nicht in der Sammlung stehen) schiebt `due_at` auf jetzt plus 60 Sekunden, damit auch sie ein volles Fenster für ein Rückgängig hat; ein unveränderter Stand verlängert nichts. Der Lauf `RivalEventJobs.dispatch` (alle 5 Sekunden, ShedLock) veröffentlicht fällige Ereignisse mit `FOR UPDATE SKIP LOCKED`. Ein leeres Sammelereignis wird gelöscht; so entfällt eine im Fenster zurückgenommene Mitteilung ganz.
- **Werte:** Mit „Wert bei Bestleistungen mitteilen“ aus (Absender) speichert das Ereignis bei der Veröffentlichung keine Werte, nur Übung und Art.

### Zustellung

- Je Empfänger eine Zeile `rival_delivery` (eindeutig je Ereignis und Empfänger) mit Status `pending`, `sending`, `sent`, `quiet`, `muted`, `overview` oder `failed`. Sie ist zugleich der Verlauf des Empfängers: Ein pausierter Empfänger bekommt keine Zeile und sieht das Ereignis nie; der Zustand zählt beim Entstehen.
- Reihenfolge der Prüfung (`RivalDispatcher.statusFor`): stummgeschaltet → `muted`; verspätet (Start über 15 Minuten, Bestleistung über 24 Stunden nach dem Satz) → `overview`; schon drei Bestleistungs-Pushes in diesem Training an diese Person → `overview`; Ruhezeit in der Zeitzone des Empfängers (ohne gemeldete Zone `Europe/Berlin`) → `quiet`; sonst `pending`.
- Gesendet wird nach dem Commit: Starts sofort (`sendNow` im `afterCommit`, in einem eigenen virtuellen Thread, damit weder die Übertragung des Geräts noch die Outbox auf die Push-Dienste wartet), alles andere und Nachzügler über den Lauf. Zeilen werden mit `UPDATE … RETURNING … SKIP LOCKED` auf `sending` gesetzt (`claimed_at`), so sendet keine Instanz dieselbe Zeile zweimal; hängengebliebene gehen nach 10 Minuten auf `failed`, nie zurück auf `pending` (lieber ein fehlender als ein doppelter Push). Ohne registriertes Gerät steht die Mitteilung nur im Verlauf (`overview`).
- Push über `PushDispatcher.send` mit `RIVAL_STARTED` bzw. `RIVAL_RECORD`, Topic und Tag je Absender, Ziel `/rivals?event=<id>`. Texte erzeugt `RivalTexts` in Sprache und Gewichtseinheit des Empfängers (`i18n/rival*.properties`); mit „Details verbergen“ lautet der Push „Gymprint“ / „Neues von einem Kontrahenten“. Mehrere Bestleistungen: drei mit Wert, dann „und n weitere“.
- Messwerte ohne Personenbezug: `gymprint.rival.deliveries` (je Status), `gymprint.rival.push.latency` (p95, Ziel 10 s), `gymprint.rival.duplicates`.

### Lesen, Aufbewahren, Löschen

- `GET /api/rivals/events?language=` liefert die letzten 100 Einträge des Verlaufs, nur von Personen, die `RivalAccessPolicy.canRead` erlaubt. Bis zur Übersicht (#120) zeigt `/rivals` diese Liste (`RivalFeed`, nur online).
- Abweichung von docs/02 §3.8a: `rival_delivery` hält 90 Tage mit ihrem Ereignis statt 7 Tagen, weil sie den Verlauf des Empfängers bildet; ohne sie wüsste der Server nicht, wer ein Ereignis sehen darf (pausierte Empfänger). Ein nächtlicher Lauf löscht Ereignisse samt Zustellungen nach 90 Tagen.
- Widerruf und Kontolöschung löschen eigene Ereignisse und alle eigenen Zustellungen (`RivalDataEraser`, `RivalEventStore.deleteAll`). Der Export enthält eigene Mitteilungen (`rivalEvent`), nie die anderer.

### Client

- Beim Start eines Trainings mit eingeschaltetem Modus: Hinweis „Deine Kontrahenten wissen Bescheid“, offline „wird nachgemeldet“. Ob gerade Kontrahenten verbunden sind, weiß das Gerät nicht; der Hinweis kommt deshalb bei eingeschaltetem Modus.
- Im Band einer neuen Bestleistung zusätzlich „Wird deinen Kontrahenten mitgeteilt“, wenn `shareableRecord` mit lokalen Daten zutrifft (`WorkoutHistory.sessionCountsBefore`, `previousBest`). Der Client sendet nie selbst Mitteilungen.

## Folgen

- Das aktive Training wird bei jedem Stand einmal zusätzlich gegen die Historie gerechnet; die Abfrage ist dieselbe wie beim Abschluss und auf die Übungen des Trainings beschränkt.
- Zwischen zwei Ständen eines Geräts entstehen Bestleistungen höchstens mit der Verzögerung der Warteschlange; das Sammelfenster beginnt mit dem Eingang auf dem Server.
- Reaktionen (#119) hängen sich an dieselben Ereignisse und Zustellungen; die Übersicht (#120) ersetzt die einfache Liste.
