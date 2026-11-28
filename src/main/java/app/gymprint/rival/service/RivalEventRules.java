package app.gymprint.rival.service;

import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalTime;
import java.util.Set;

/**
 * Regeln für Mitteilungen im Kontrahenten-Modus (#118, ADR 0091), ohne Zustand. Der Client prüft „wird deinen
 * Kontrahenten mitgeteilt“ mit denselben Regeln ({@code frontend/src/app/core/rivals/rival-events.ts}); beide Seiten
 * prüfen die gemeinsamen Fälle in {@code docs/formate/kontrahenten-mitteilungen-fixtures.json}.
 */
public final class RivalEventRules {

    /**
     * Arten nach FR-33: bestes Gewicht, geschätztes Maximum, meiste Wiederholungen, längste Haltezeit, größte Distanz
     * bzw. bestes Tempo, meiste Runden (Intervall und AMRAP). Nicht die geringste Unterstützung, nie Körperdaten.
     */
    public static final Set<String> SHARED_KINDS = Set.of(
        "heaviest_weight",
        "estimated_max",
        "most_reps",
        "longest_hold",
        "longest_distance",
        "fastest_pace",
        "most_rounds",
        "amrap_rounds"
    );

    /** Die Übung kam vorher in so vielen Trainings vor; die ersten Einträge einer neuen Übung zählen nicht (FR-33). */
    public static final int MIN_PRIOR_SESSIONS = 2;

    /** Beim Tempo ist weniger besser; alle anderen Arten steigen. */
    private static final String LOWER_IS_BETTER = "fastest_pace";

    private RivalEventRules() {}

    /** Wird diese Bestleistung mitgeteilt (FR-33)? */
    public static boolean shareable(String kind, BigDecimal value, BigDecimal previous, Integer priorSessions) {
        return (
            kind != null &&
            SHARED_KINDS.contains(kind) &&
            priorSessions != null &&
            priorSessions >= MIN_PRIOR_SESSIONS &&
            plausible(kind, value, previous)
        );
    }

    /**
     * Plausibel wie FA-VOICE-04: höchstens das Doppelte des bisherigen Werts („800 statt 80 kg“), beim Tempo höchstens
     * doppelt so schnell. Ohne bisherigen Wert lässt sich das nicht prüfen; dann nicht.
     */
    static boolean plausible(String kind, BigDecimal value, BigDecimal previous) {
        if (value == null || previous == null || value.signum() <= 0 || previous.signum() <= 0) {
            return false;
        }
        BigDecimal twice = (LOWER_IS_BETTER.equals(kind) ? value : previous).multiply(BigDecimal.TWO);
        return (LOWER_IS_BETTER.equals(kind) ? previous : value).compareTo(twice) <= 0;
    }

    /** Liegt die Ortszeit in der Ruhezeit {@code from} bis {@code to} (Ende ausgeschlossen, über Mitternacht möglich)? */
    public static boolean quiet(LocalTime from, LocalTime to, LocalTime time) {
        if (from == null || to == null || from.equals(to)) {
            return false;
        }
        if (from.isBefore(to)) {
            return !time.isBefore(from) && time.isBefore(to);
        }
        return !time.isBefore(from) || time.isBefore(to);
    }

    /** Kommt ein Ereignis von {@code at} um {@code now} zu spät für einen Push (FA-RIVAL-21)? Ohne Zeitpunkt nicht. */
    public static boolean late(Instant at, Instant now, Duration window) {
        return at != null && Duration.between(at, now).compareTo(window) > 0;
    }
}
