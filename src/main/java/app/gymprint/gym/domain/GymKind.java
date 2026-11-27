package app.gymprint.gym.domain;

import java.util.Locale;

/** Art eines Gyms (docs/02 §3.3): öffentlich für alle Angemeldeten oder Homegym (#89). In API und Datenbank klein. */
public enum GymKind {
    PUBLIC,
    HOME;

    public String wire() {
        return name().toLowerCase(Locale.ROOT);
    }
}
