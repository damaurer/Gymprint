package app.gymprint.workout.event;

import app.gymprint.event.DomainEvent;
import java.time.Instant;
import java.util.UUID;

/**
 * Ein Training wurde zum ersten Mal gestartet (FR-34): genau einmal je aktivem Training, auch wenn es auf einem
 * anderen Gerät fortgesetzt wird. Für „Training gestartet“ im Kontrahenten-Modus mit Bezeichnung und Übungszahl.
 */
public record WorkoutStarted(UUID ownerId, UUID workoutId, UUID planId, String planName, int exerciseCount, Instant startedAt) implements DomainEvent {}
