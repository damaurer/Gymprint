package app.gymprint.workout.event;

import app.gymprint.event.DomainEvent;
import java.time.Instant;
import java.util.UUID;

/** Eine Einheit wurde abgeschlossen und gespeichert (FR-02); Kennzahlen sind schon berechnet. */
public record SessionCompleted(UUID ownerId, UUID sessionId, UUID planId, Instant startedAt, Instant endedAt) implements DomainEvent {}
