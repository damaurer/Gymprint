# ADR 0038: Training auf dem Server: Datenmodell, Abschluss und Domänenereignisse

- Status: angenommen
- Datum: 26.11.2026
- Aufgabe: #64 (Schritt 41 von 115), Epic #9 Aktives Training und Erfassungsarten
- Anforderungen: FR-01 · FR-02 · FR-28 · FA-WORK-09 · FA-WORK-10 · FA-WORK-11 · FA-TYPE-00 · FA-PLAN-07 · E-33 · TNFA-05
- Bezug: docs/02 §3.1, §3.3, §3.6, §5 (Kontrahenten) · ADR 0018 (Eigentümerprinzip) · ADR 0023 (Synchronisation auf dem Server) · ADR 0027 (Kontolöschung) · ADR 0031 (eigene Übungen) · ADR 0033 (Trainingspläne)

## Kontext

Trainings entstehen offline auf dem Gerät. Der Server muss das laufende Training (für den Wechsel des Geräts) und die abgeschlossenen Einheiten mit Übungen und Sätzen speichern. Abgeschlossene Einheiten lassen sich danach korrigieren (Satz ändern, ergänzen, löschen, Ende korrigieren). Andere Module (Statistik, Kontrahenten, KI-Trainer, Programme) sollen auf „Training gestartet“, „Einheit abgeschlossen“, „Einheit korrigiert“, „Einheit gelöscht“ und „Bestleistung erzielt“ reagieren, ohne die Repositories des Moduls `workout` zu lesen. Kein Ereignis darf verloren gehen oder doppelt wirken, auch nicht bei einem Neustart zwischen Commit und Zustellung.

## Entscheidung

### Domänenereignisse (Modul `event`)

- Ereignisse implementieren `DomainEvent` (Record mit `ownerId`, nur IDs, Zeitpunkte und Kennzahlen, keine Notizen oder Namen außer dem Plannamen für „Training gestartet“).
- `DomainEvents.publish` schreibt das Ereignis in der laufenden, schreibenden Transaktion in die Tabelle `domain_event` (Outbox; Typ = Klassenname, Inhalt als JSON). Ohne Transaktion wirft es. Rollt die Änderung zurück, gibt es das Ereignis nicht.
- Nach dem Commit stellt `OutboxDispatcher` jedes Ereignis in einer eigenen Transaktion zu: Zeile mit `for update skip locked` sperren, Ereignis synchron an alle Spring-Listener geben, als zugestellt markieren, Commit. Listener schreiben in derselben Transaktion. Scheitert ein Listener, rollt alles zurück, und das Ereignis kommt mit wachsendem Abstand erneut (`gymprint.events.*`: 30 s verdoppelt bis 1 h, nach 20 Versuchen bleibt es mit `failed_at` liegen und erscheint im Fehlerprotokoll mit ID).
- Ereignisse, die nach dem Commit nicht zugestellt wurden (Absturz, Neustart, Fehler), holt `OutboxJobs` beim Start und alle 15 Sekunden nach (`@Scheduled` mit ShedLock). Zugestellte Ereignisse löscht ein nächtlicher Lauf nach 7 Tagen.
- **Genau einmal** gilt damit für alles, was Listener in der Datenbank tun. Listener dürfen nichts außerhalb der Datenbank auslösen (Push, E-Mail, KI-Aufruf); dafür legen sie eigene Aufträge an, die ein eigener Lauf abarbeitet. Listener mit `@TransactionalEventListener` sind nicht vorgesehen.
- `EventDataContributor` (`UserDataOrder.EVENTS`) löscht bei der Kontolöschung die Ereignisse der Person; im Export erscheinen sie nicht (technische Daten).
- Verworfen: Spring Modulith (Event Publication Registry). Es bringt eine weitere Abhängigkeit, stellt erst nach dem Commit in eigener Transaktion zu und garantiert nur „mindestens einmal“. Verworfen: `@TransactionalEventListener(AFTER_COMMIT)` allein, weil ein Neustart zwischen Commit und Zustellung das Ereignis verliert.

### Datenmodell (Modul `workout`)

- `ActiveWorkout` (Tabelle `active_workout`, höchstens eins je Person über `ux_active_workout_owner_id`): Start, Plan (nullbar) und Planname, Stand als JSON-Text (Übungen, Zielsätze, protokollierte Sätze, ersetzte Übungen; höchstens 200.000 Zeichen), aufgeklappte Übung, Gerät, Gym, „ohne Gym“.
- `WorkoutSession` mit `SessionExercise` und `LoggedSet`: Plan (nullbar) und Planname als Momentaufnahme, Start, Ende, „Ende korrigiert“, Bewertung 1 bis 5, Notiz, Programmtag, geplant für, Gym und Art der Gym-Bestimmung sowie die berechneten Kennzahlen (Dauer, aktive Zeit, Pause, Sätze, Volumen, Arbeitszeit, Distanz, Anzahl Bestleistungen). Übungen tragen Übungsname (Momentaufnahme), Erfassungsart, Parameter und Gruppe aus dem Plan (ADR 0034, 0035). Sätze tragen alle Felder der Erfassungsarten, Satzart (`normal`, `warmup`, `drop`, `failure`), Anstrengung, Notiz, Eingabeweg (`tap`, `voice`, `notification`), Start und Ende.
- Plan und Übung sind Fremdschlüssel. Der Plan wird beim Löschen mit `on delete set null` geleert (FA-PLAN-07); die Einheit behält den Plannamen. Die Datenbank leert den Verweis ohne Eintrag in der Änderungsfolge: Geräte behalten die alte Plan-ID, finden den Plan aber nicht mehr und zeigen den Plannamen. `gymId` und `programDayId` haben noch keinen Fremdschlüssel; er kommt mit den Modulen `gym` (#80 ff.) und `program` (#100 ff.).
- Kennzahlen berechnet nur der Server (`SessionCalculator`): Dauer aus Start und Ende, Arbeitszeit aus den Satzzeiten, sonst 45 Sekunden je Satz (FR-28), Volumen nur für Gewicht × Wiederholungen ohne Aufwärmsätze.
- **Bestleistungen vorläufig:** je Erfassungsart ein Wert (schwerstes Gewicht, meiste Wiederholungen, längste Haltezeit, längste Distanz, meiste Runden; unterstützte Übungen ohne Bestleistung), verglichen mit allen früheren Einheiten der Person; die erste Einheit einer Übung setzt nur die Grundlage. Die endgültigen Regeln (Wiederholungsbereiche, geschätztes Maximum, Tempo) und die Planerfüllung kommen mit #67 und ersetzen diese Rechnung an einer Stelle.

### Synchronisation

- Entität `active-workout` (`FIELD_LATEST_WINS`): Anlegen nur, wenn die Person kein aktives Training hat, sonst 409 `workout-already-active` (FR-01). Ein fremder Plan wird nicht übernommen (Plan-ID leer). Übungen im Stand müssen für die Person verwendbar sein; zusammengeführte Übungen ersetzt der Server durch ihr Ziel. Neues aktives Training meldet `WorkoutStarted`. Löschen ohne Einheit ist der Abbruch (FR-02): es entsteht keine Einheit und kein Ereignis außer „gestartet“.
- Entität `workout-session` (`FIELD_LATEST_WINS`): Das Gerät legt die Einheit beim Beenden als Ganzes an (Übungen und Sätze in `exercises`, Verweis `activeWorkoutId`). In derselben Transaktion löscht der Server das aktive Training (Löschmeldung in der Änderungsfolge), berechnet Kennzahlen und Bestleistungen und meldet `SessionCompleted` und je Bestleistung `PersonalRecordAchieved`. Ein wiederholtes Anlegen derselben Einheit ändert nichts. Nur `endedAt`, `endCorrected`, `rating`, `note`, `gymId` und `gymSource` sind danach änderbar; übrige Felder sind nur beim Anlegen erlaubt (`operation-not-allowed`). Jede Änderung meldet `SessionCorrected`, Löschen `SessionDeleted`.
- Entität `logged-set` (`FIELD_LATEST_WINS`) für Korrekturen einzelner Sätze: Felder je Satz „neuester gewinnt“, neue Sätze mit `sessionExerciseId` hängen sich hinten an (nach der größten Position, auch nach einer Löschung; eine mitgeschickte `position` gilt), Löschen entfernt den Satz. Kennzahlen werden neu berechnet, die Einheit bekommt eine Änderungsmeldung und `SessionCorrected`. Sätze erscheinen im Snapshot und in der Änderungsfolge nur als Teil ihrer Einheit.
- `ConflictRule.APPEND_ONLY` bleibt ungenutzt; Einheiten sind wegen der Korrekturen nicht nur anhängend.
- Zeitpunkte vom Gerät werden auf Millisekunden gekürzt und höchstens bis „jetzt + erlaubte Uhrabweichung“ angenommen.

### Verweise, Datenauskunft und Löschung

- `WorkoutExerciseUsage` meldet Einheiten und aktive Trainings als Verwendung einer Übung (Löschschutz, Prüfliste) und hängt sie beim Zusammenführen um.
- `WorkoutDataContributor` (`UserDataOrder.WORKOUTS` = 60, nach den Plänen): Export im Abschnitt `workouts` (`activeWorkout`, `session` mit Übungen und Sätzen). Der Import legt Einheiten mit neuen IDs an, überschreibt nichts und meldet keine Ereignisse; ein aktives Training wird nicht importiert. Die Kontolöschung entfernt aktive Trainings, Einheiten, Übungen und Sätze.

### Architekturregel

- Neue ArchUnit-Regel `MODULES_USE_ONLY_OWN_REPOSITORIES`: Klassen eines Fachmoduls verwenden keine Repositories eines anderen Moduls. Andere Module lesen über öffentliche Dienste (z. B. `PlanReferences`) oder reagieren auf Domänenereignisse (docs/02 §3.1, Kontrahenten).

## Konsequenzen

- Statistik (#67), Kontrahenten, Programme und KI-Trainer hängen sich als Listener an und brauchen keine Abfragen auf Trainingstabellen.
- Die Oberfläche des Trainings (#65 ff.) speichert den Stand über `active-workout` und schließt über `workout-session` ab.
- Ein Listener, der dauerhaft scheitert, hält die Ereignisse auf, an denen er scheitert, und zwar für alle Listener, weil sie in einer gemeinsamen Transaktion laufen; die Änderung selbst ist gespeichert.
- Die Reihenfolge ist nur im Nachhol-Lauf garantiert: Ein neues Ereignis wird sofort nach dem Commit zugestellt und kann ein älteres überholen, das noch auf seine Wiederholung wartet (z. B. `SessionCorrected` oder `SessionDeleted` vor `SessionCompleted`). Listener verlassen sich deshalb nicht auf die Reihenfolge, sondern lesen bei Bedarf den aktuellen Stand über einen Dienst.
- Mehrere Instanzen sind möglich, weil die Zustellung über Zeilensperren läuft.
