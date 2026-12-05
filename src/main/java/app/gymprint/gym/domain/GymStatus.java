package app.gymprint.gym.domain;

import java.util.Locale;

/**
 * Status eines Gyms (docs/02 §3.3): aktiv, gesperrt (bleibt auffindbar mit Kennzeichen, Moderation in #90) oder
 * zusammengeführt in ein anderes Gym (Abfragen leiten auf das Ziel um). In API und Datenbank klein.
 */
public enum GymStatus {
    ACTIVE,
    BLOCKED,
    MERGED;

    public String wire() {
        return name().toLowerCase(Locale.ROOT);
    }
}
