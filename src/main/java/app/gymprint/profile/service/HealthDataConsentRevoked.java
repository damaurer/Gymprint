package app.gymprint.profile.service;

import java.time.Instant;
import java.util.UUID;

/**
 * Die Person hat die Einwilligung in Gesundheitsangaben widerrufen (#105, FA-FIT-10). Wird synchron in der Transaktion
 * des Widerrufs veröffentlicht: Module mit gespeicherten Momentaufnahmen früherer Vorschläge (z. B. Werkzeugergebnisse
 * des Trainers, später Programmvorschläge #107) schwärzen darin die Gesundheitsangaben (docs/03 B8).
 */
public record HealthDataConsentRevoked(UUID ownerId, Instant revokedAt) {}
