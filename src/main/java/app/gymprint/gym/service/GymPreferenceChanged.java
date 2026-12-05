package app.gymprint.gym.service;

import java.util.UUID;

/**
 * Festes Gym oder Anbieter einer Person gewechselt (#109, FA-PROG-08, docs/02 §3.7.9 „Gymänderung“), innerhalb der
 * Transaktion der Änderung. Das Modul {@code program} merkt damit einen Vorschlag für das neue Gym vor.
 */
public record GymPreferenceChanged(UUID ownerId) {}
