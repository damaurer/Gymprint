package app.gymprint.workout.event;

import app.gymprint.event.DomainEvent;
import java.util.List;
import java.util.UUID;

/**
 * Die neuen Bestleistungen des laufenden Trainings haben sich geändert (#118, FA-RIVAL-11): ein übertragener Satz setzt
 * eine neue, ein zurückgenommener fällt weg. {@code records} ist immer die vollständige aktuelle Liste (je Übung und
 * Art der beste Satz, Regeln aus {@code WorkoutMetrics}); leer nach dem Rückgängigmachen oder Verwerfen des Trainings.
 * Gemeldet wird nur, wenn sich die Liste geändert hat.
 */
public record WorkoutRecordsChanged(UUID ownerId, UUID workoutId, List<RecordDetail> records) implements DomainEvent {
    public WorkoutRecordsChanged {
        records = records == null ? List.of() : List.copyOf(records);
    }
}
