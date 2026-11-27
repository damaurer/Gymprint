package app.gymprint.gym.service;

import java.util.UUID;
import java.util.function.Supplier;

/**
 * Kennzeichnet Gym-Änderungen, die die Moderation ausführt (#90, ADR 0063). Rückgängig, Sperren und Zusammenführen
 * laufen über dieselben Dienste wie die Pflege der Mitglieder; innerhalb von {@link #run} gilt für den Aufruf:
 * kein Tageslimit und kein Ausschluss ({@link GymWriteGuard}), Einträge im Verlauf tragen „von der Administration“
 * ({@code by_admin}) und zählen nicht für die Auffälligkeitserkennung. Gilt nur für den aktuellen Thread und nur so
 * lange wie {@link #run}; die Rolle prüft vorher die Sicherheitskonfiguration ({@code /api/admin/**}).
 */
public final class GymModerationScope {

    private static final ThreadLocal<UUID> ADMIN = new ThreadLocal<>();

    private GymModerationScope() {}

    /** Führt {@code action} als Moderation durch {@code adminId} aus. */
    public static <T> T run(UUID adminId, Supplier<T> action) {
        UUID previous = ADMIN.get();
        ADMIN.set(adminId);
        try {
            return action.get();
        } finally {
            if (previous == null) {
                ADMIN.remove();
            } else {
                ADMIN.set(previous);
            }
        }
    }

    /** Läuft der Aufruf gerade als Moderation? */
    public static boolean active() {
        return ADMIN.get() != null;
    }
}
