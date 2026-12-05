package app.gymprint.workout.event;

import app.gymprint.event.DomainEvent;
import java.util.UUID;

/** Eine Einheit wurde gelöscht; abhängige Auswertungen (Statistik, Bestleistungen) rechnen neu. */
public record SessionDeleted(UUID ownerId, UUID sessionId) implements DomainEvent {}
