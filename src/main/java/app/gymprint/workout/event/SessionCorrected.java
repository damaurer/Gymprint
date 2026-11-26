package app.gymprint.workout.event;

import app.gymprint.event.DomainEvent;
import java.util.UUID;

/** Eine abgeschlossene Einheit wurde nachträglich geändert (Satz, Ende, Bewertung, Notiz, Gym); Kennzahlen neu berechnet. */
public record SessionCorrected(UUID ownerId, UUID sessionId) implements DomainEvent {}
