# ADR 0045: Überspringen, Ersetzen, Hinzufügen und Fortsetzen auf einem anderen Gerät

- Status: angenommen
- Datum: 27.11.2026
- Aufgabe: #72 (Schritt 49 von 115), Epic #9 Aktives Training und Erfassungsarten
- Anforderungen: FA-WORK-11, FA-WORK-13 · FR-16, FR-29 · FA-RES-02
- Bezug: docs/02 §3.3 (ActiveWorkout: ersetzte Übungen, Gerätekennung), §3.6 · docs/04 §5.7, §5.19 · ADR 0023 (Synchronisation) · ADR 0038 (Training) · ADR 0040 (Kennzahlen) · ADR 0044 (Einstellungen)

## Kontext

Im Studio läuft selten alles nach Plan: Ein Gerät ist belegt oder defekt, eine Übung schmerzt, es fehlt Zeit, oder es kommt spontan etwas dazu. Außerdem beginnt man ein Training am Telefon und macht am Tablet weiter. Gründe und Ersetzungen fließen später in Gerätemeldungen (#87) und Programmvorschläge (FR-31) ein. Gleichzeitiges Erfassen auf zwei Geräten soll vermieden werden, ohne dass ein Satz verloren geht, den ein Gerät offline erfasst und noch nicht übertragen hat.

## Entscheidung

### Überspringen, Ersetzen, Hinzufügen

- Im Stand des aktiven Trainings trägt eine Übung `skipped` (Grund, Notiz, Zeitpunkt), `replacedFrom` (Übung aus dem Plan) oder `added`. Die Gründe sind eine feste Liste wie `SkipReason`: `equipment_busy`, `equipment_broken`, `equipment_missing`, `pain`, `no_time`, `no_motivation`, `other` („Einfach überspringen“). Das Sheet `TrainingUeberspringen` zeigt sie als große Schaltflächen, ein Tippen überspringt (docs/04 §5.19); die Notiz darüber ist freiwillig.
- Überspringen: Erfasste Sätze bleiben, offene entfallen; die Übung gilt als erledigt, der Fortschritt zählt ihre offenen Sätze nicht mehr. „Doch trainieren“ nimmt es zurück. Nicht bei AMRAP und EMOM (die Uhr gilt der Gruppe); im Supersatz hält eine übersprungene Übung die Runde nicht auf.
- Ersetzen nur für heute: Vorschläge mit gleichem Bewegungsmuster oder gleicher primärer Muskelgruppe (erste in `muscleGroups`) aus der Bibliothek auf dem Gerät, beides zuerst, höchstens acht (`replacementCandidates`, FR-16); sonst die Übungsauswahl aus #59. Die neue Übung übernimmt die offenen Zielsätze in ihrer Art, ohne Zielgewicht (es gehörte zur anderen Übung; vorbelegt wird aus ihrer Historie), dazu ihre eigenen Übungs- und Geräteeinstellungen. Ohne erfasste Sätze tritt sie an die Stelle der bisherigen (gleiche ID und Gruppe), sonst folgt sie ihr mit den offenen Sätzen. Zurück zur Übung aus dem Plan ist kein Ersatz mehr. Ersetzte und übersprungene Übungen liefern keine Rückfrage „Auch im Plan übernehmen?“ (ADR 0044). Ausführbarkeit im Gym kommt mit #85 und #86 dazu.
- Hinzufügen über die Übungsauswahl: Sätze aus der Übungseinstellung (Art, Satzzahl, Pause), sonst die Standardsätze der Art; die Übung steht am Ende der Einheit, der Plan bleibt unverändert.
- In der Einheit (`session_exercise`, Liquibase workout/0005): `status` (`skipped`, `replaced`, `added`, leer wie geplant), `skip_reason`, `skip_note` (bis 500 Zeichen), `replaced_exercise_id` und `replaced_exercise_name` (Momentaufnahme). Der Server prüft: Grund nur und Pflicht beim Überspringen, ersetzte Übung nur beim Ersetzen. Planerfüllung nach FR-29 in `WorkoutMetrics` bzw. `metrics.ts` (Status gab es dort schon): übersprungene Übungen zählen ihre Zielsätze als nicht erfüllt, ersetzte als erfüllt; hinzugefügte gehen ohne Zielsätze in die Einheit und zählen nicht mit. Beim Zusammenführen von Übungen wird auch `replaced_exercise_id` umgehängt. Das Ergebnis zeigt „Ersetzt: Kniebeuge durch Beinpresse“ und „Übersprungen: …“; die Historie (eigene Aufgabe) liest dieselben Felder.
- „Gerät defekt“ und „Nicht vorhanden“ stehen als Grund an der Einheit; die Gerätemeldung daraus entsteht mit #87.

### Fortsetzen auf einem anderen Gerät

- Jedes Gerät hat eine zufällige Kennung (`DEVICE_ID`, im Browser unter `gp.deviceId`). Das Gerät, das ein Training startet, trägt sie in `active_workout.device_id` ein (das Feld gab es seit #64). Ein Training ohne Kennung (von vor #72) übernimmt das Gerät, das zuerst speichert.
- Zeigt ein Gerät ein Training mit fremder Kennung, ist die Ansicht nur lesend: kein aktiver Satz, keine Timer, keine Benachrichtigung, nichts wird gespeichert. Statt der Hauptaktion steht „Läuft auf einem anderen Gerät“ mit dem Zeitpunkt der letzten Übertragung (`lastUpdatedAt` vom Server) und „Hier fortsetzen“. Das schreibt nur `deviceId`; das erste Gerät sieht die fremde Kennung beim nächsten Abgleich und wechselt in dieselbe Ansicht. Die Rückübernahme geht genauso.
- Restkonflikte löst „neuester gewinnt“ je Satz statt je Stand: Für das Feld `state` überschreibt ein jüngerer Stand den gespeicherten nicht blind, und ein älterer wird nicht ganz verworfen (`ActiveWorkoutStateMerge`, Haken `setNewer`/`mergeOlder` in `EntitySyncHandler`). Der jüngere Stand gewinnt im Ganzen (aktuelle Übung, Pause, Timer, Werte); Sätze und Übungen, die nur der andere kennt, bleiben erhalten, nach Abschlusszeit eingeordnet. Damit ein zurückgenommener oder gelöschter Satz dabei nicht zurückkommt, merkt der Stand ihre IDs in `removedSetIds` (höchstens 500). Ändert ein älterer Stand nichts, ist er wie bisher verworfen (`discardedFields`).

## Alternativen

- **Sperre über den Server** („nur ein Gerät darf schreiben“, Ablehnung fremder Schreibvorgänge): verlangt eine Verbindung zum Übernehmen und verliert Sätze, die das erste Gerät offline erfasst hat. Verworfen (Offline zuerst, TNFA-00).
- **Zusammenführen im Client**: Jedes Gerät müsste den fremden Stand beim Abgleich mit eigenen ausstehenden Änderungen verrechnen; der Server ist der eine Ort, an dem beide Stände ankommen. Verworfen.
- **Jüngerer Stand gewinnt im Ganzen** (bisher): einfach, verliert aber genau die Sätze, die ein Gerät vor der Übernahme noch nicht übertragen hatte. Verworfen.
- **Ersatz mit Zielgewicht der ersetzten Übung**: bei anderer Übung meist falsch (Kurzhantel statt Langhantel). Verworfen; vorbelegt wird aus der Historie der neuen Übung.

## Folgen

- Derselbe Satz auf beiden Geräten erfasst ergibt nach dem Zusammenführen zwei Sätze; die Person löscht einen. Das ist selten, weil das erste Gerät nach der Übernahme nicht mehr erfasst.
- Der Server liest beim Schreiben eines Stands den gespeicherten mit; der Stand ist auf 200 000 Zeichen begrenzt.
- #85/#86 ergänzen die Vorschläge um die Ausführbarkeit im Gym, #87 erzeugt aus den Gründen Gerätemeldungen, FR-31 liest Status und Gründe als Signale.
