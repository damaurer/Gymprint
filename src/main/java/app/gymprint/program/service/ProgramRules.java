package app.gymprint.program.service;

import java.time.LocalTime;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Regeln der Planaktualisierung (#110, FA-ADM-09, docs/03 A13): Signale der nächtlichen Einzelfallentscheidung (an
 * oder aus, Schwellen), Zeitfenster der Nachtläufe, Höchstzahl manueller Anforderungen je Tag, Gültigkeit offener
 * Vorschläge, höchster Anteil auszutauschender Übungen und Schwelle der Akzeptanzquote. Gepflegt in der Administration
 * über {@link ProgramRulesService}, wirksam ab dem nächsten Nachtlauf bzw. der nächsten Anforderung.
 *
 * @param nightStart Beginn des Zeitfensters in der Ortszeit der Person
 * @param nightEnd Ende des Zeitfensters (spätestens 7 Uhr, TNFA-11: fertig bis zum Morgen)
 * @param manualLimit Anforderungen durch die Person je Tag (FR-32)
 * @param validityDays Gültigkeit eines offenen Vorschlags in Tagen (FA-PROG-15)
 * @param maxExchangePercent höchster Anteil auszutauschender Übungen in Prozent (FR-13; 34 % ergibt bis 150 Übungen
 *     genau ein Drittel, abgerundet)
 * @param acceptancePercent unter dieser Akzeptanzquote der letzten Vorschläge weniger und vorsichtigere Änderungen
 *     (FR-18, FA-PROG-14)
 * @param signals Signal an ({@code true}) oder aus, Schlüssel aus {@link #SIGNALS}
 * @param thresholds Schwellen der Signale
 */
public record ProgramRules(
    LocalTime nightStart,
    LocalTime nightEnd,
    int manualLimit,
    int validityDays,
    int maxExchangePercent,
    int acceptancePercent,
    Map<String, Boolean> signals,
    Thresholds thresholds
) {
    /** Signale, die eine Einzelfallentscheidung auslösen können (ohne die Akzeptanz, die nur Begleitumstand ist). */
    public static final List<String> SIGNALS = List.of(
        "stagnation",
        "exceeded_targets",
        "low_fulfilment",
        "often_skipped",
        "often_replaced",
        "low_adherence",
        "frequent_moves",
        "long_unchanged",
        "low_rating"
    );

    /**
     * Schwellen (FR-31): Stagnation nach FR-14 bei mindestens {@code stagnatingExercises} Übungen; Zielwerte deutlich
     * übertroffen, wenn bei mindestens {@code exceedingExercises} Übungen die letzten {@code exceedSessions} Einheiten je
     * {@code exceedReps} Wiederholungen über dem Ziel lagen; Trainingstreue unter {@code minAdherencePercent} (ab
     * {@code adherenceWeeks} Wochen); Planerfüllung unter {@code minFulfilmentPercent}; eine Übung wenigstens
     * {@code replacedTimes}-mal ersetzt; mindestens {@code moves} Verschiebungen in 28 Tagen; Version älter als
     * {@code unchangedWeeks} Wochen; Bewertung der letzten drei Einheiten im Schnitt höchstens {@code maxRating}.
     */
    public record Thresholds(
        int stagnatingExercises,
        int exceedingExercises,
        int exceedSessions,
        int exceedReps,
        int minAdherencePercent,
        int adherenceWeeks,
        int minFulfilmentPercent,
        int replacedTimes,
        int moves,
        int unchangedWeeks,
        double maxRating
    ) {
        public static final Thresholds DEFAULTS = new Thresholds(2, 2, 2, 3, 60, 2, 70, 3, 3, 8, 2.0);
    }

    public static final ProgramRules DEFAULTS = new ProgramRules(LocalTime.of(1, 0), LocalTime.of(5, 0), 10, 14, 34, 50, allSignals(), Thresholds.DEFAULTS);

    public ProgramRules {
        Map<String, Boolean> complete = new LinkedHashMap<>();
        for (String key : SIGNALS) {
            Boolean enabled = signals == null ? null : signals.get(key);
            complete.put(key, enabled == null || enabled);
        }
        signals = java.util.Collections.unmodifiableMap(complete);
        if (thresholds == null) {
            thresholds = Thresholds.DEFAULTS;
        }
    }

    /** Signal eingeschaltet? Unbekannte Schlüssel (z. B. die Akzeptanz) sind immer an. */
    public boolean enabled(String signal) {
        return signals.getOrDefault(signal, true);
    }

    /** Höchstens so viele reguläre Austausche bei {@code exercises} Übungen im Programm, mindestens einer. */
    public int maxExchanges(int exercises) {
        return Math.max(1, (int) Math.floor(exercises * maxExchangePercent / 100.0));
    }

    /** Akzeptanz unter der Schwelle (Anteil 0 bis 1)? */
    public boolean lowAcceptance(double rate) {
        return rate * 100 < acceptancePercent;
    }

    private static Map<String, Boolean> allSignals() {
        Map<String, Boolean> all = new LinkedHashMap<>();
        SIGNALS.forEach(key -> all.put(key, true));
        return all;
    }
}
