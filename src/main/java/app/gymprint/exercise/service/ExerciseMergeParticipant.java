package app.gymprint.exercise.service;

import java.util.UUID;

/**
 * Zusammenführen vorbereiten (#56, genutzt von der Administration in #57): Jedes Modul, das auf Übungen verweist,
 * hängt seine Verweise von einer Übung auf eine andere um, für alle Personen und in der Transaktion des Aufrufers.
 * Danach bleibt die alte Übung mit Prüfstatus {@code merged} und {@code mergedIntoId} bestehen (FA-EXER-09).
 *
 * <p>Jede Änderung an synchronisierten Daten meldet das Modul über {@code SyncChangeRecorder}, damit die Geräte der
 * betroffenen Personen den neuen Verweis bekommen.
 */
public interface ExerciseMergeParticipant {
    /**
     * Ersetzt alle Verweise auf {@code fromExerciseId} durch {@code toExerciseId}.
     *
     * @return Zahl der geänderten Datensätze, nur für Zählungen im Protokoll
     */
    long reassign(UUID fromExerciseId, UUID toExerciseId);
}
