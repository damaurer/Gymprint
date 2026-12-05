package app.gymprint.rival.service;

/**
 * Wirksamer Zustand des Modus für eine Person (#115). Nur {@link #ACTIVE} sendet und empfängt Mitteilungen; mit
 * {@link #PAUSED} bleiben Verlauf und Verbindungen lesbar.
 */
public enum RivalStatus {
    /** Keine Einwilligung: nie eingeschaltet oder widerrufen. */
    NONE,
    /** Einwilligung in einer älteren Fassung: Der Modus ruht bis zur neuen Zustimmung. */
    OUTDATED,
    /** Von der Administration ausgeschlossen. */
    EXCLUDED,
    /** Einwilligung gültig, Modus ausgeschaltet. */
    PAUSED,
    ACTIVE;

    /** Gültige Einwilligung ohne Ausschluss: Verlauf, Verbindungen und Einstellungen sind zugänglich. */
    public boolean consented() {
        return this == PAUSED || this == ACTIVE;
    }

    public String wire() {
        return name().toLowerCase(java.util.Locale.ROOT);
    }
}
