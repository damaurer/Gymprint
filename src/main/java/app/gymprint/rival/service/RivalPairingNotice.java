package app.gymprint.rival.service;

import java.time.Instant;
import java.util.UUID;

/**
 * Ereignis eines Kopplungsvorgangs für eine beteiligte Person (#116), veröffentlicht nach dem Commit und über den
 * Ereignisstrom {@code GET /api/rivals/pairing/events} zugestellt. Andere Module hören nicht darauf.
 *
 * @param recipient Person, die das Ereignis erhält
 * @param type {@code scanned} (an die zeigende Person: jemand hat eingelöst), {@code confirmed} (die Gegenseite hat
 *     bestätigt), {@code connected} oder {@code not-connected} (abgelehnt, abgebrochen, Frist vorbei, nicht möglich)
 * @param pairingId Vorgang
 * @param name Name der Gegenseite, nur bei {@code scanned}
 * @param confirmDeadline Frist zum Bestätigen, nur bei {@code scanned}
 */
public record RivalPairingNotice(UUID recipient, String type, UUID pairingId, String name, Instant confirmDeadline) {
    public static final String SCANNED = "scanned";
    public static final String CONFIRMED = "confirmed";
    public static final String CONNECTED = "connected";
    public static final String NOT_CONNECTED = "not-connected";
}
