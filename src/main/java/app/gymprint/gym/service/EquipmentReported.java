package app.gymprint.gym.service;

import java.util.UUID;

/**
 * Eine Person hat ein Gerät als defekt oder entfernt gemeldet, die Meldung gilt aber noch nicht für alle (#109,
 * docs/02 §3.7.9): Für die meldende Person ist sie sofort wirksam ({@link GymExecutability#executable}), also merkt das
 * Modul {@code program} nur für sie einen Vorschlag vor. Wirksame Meldungen kommen über {@code GymExecutabilityChanged}.
 */
public record EquipmentReported(UUID reporterId, UUID gymId) {}
