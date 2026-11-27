package app.gymprint.gym.domain;

import java.util.Locale;

/**
 * Herkunft der Koordinaten eines Gyms (#81, ADR 0054): vom Gerät übermittelt (Standort oder Auswahl eines
 * Adressvorschlags) oder nachträglich auf dem Server aus der Adresse ermittelt. In API und Datenbank klein.
 */
public enum CoordinatesSource {
    DEVICE,
    ADDRESS;

    public String wire() {
        return name().toLowerCase(Locale.ROOT);
    }
}
