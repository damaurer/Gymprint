package app.gymprint.exercise.service;

import java.util.UUID;

/**
 * Erweiterungspunkt für Module mit persönlichen Daten zu einer Übung, die das Löschen einer eigenen Übung nicht
 * verhindern sollen (z. B. Übungseinstellungen, #71): Sie räumen in derselben Transaktion auf, bevor die Übung
 * gelöscht wird. Verwendungen, die das Löschen verhindern, meldet {@link ExerciseUsage}.
 */
public interface ExerciseDeletionListener {
    /**
     * Die eigene Übung {@code exerciseId} von {@code ownerId} wird gleich gelöscht.
     *
     * @param ownerId Person aus dem Sicherheitskontext
     * @param exerciseId Übung
     */
    void beforeDelete(UUID ownerId, UUID exerciseId);
}
