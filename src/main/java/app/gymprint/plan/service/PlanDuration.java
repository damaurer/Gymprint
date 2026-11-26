package app.gymprint.plan.service;

import java.util.List;

/**
 * Geschätzte Dauer eines Plans (FR-04, FA-PLAN-06): Summe aller Pausen plus eine feste Ausführungszeit je Satz.
 * Dieselbe Rechnung steht im Client ({@code frontend/src/app/core/plans/plan-duration.ts}); beide prüfen dieselben
 * Fälle aus {@code src/test/resources/plan/duration-cases.json}.
 *
 * <p>Ergänzung für Zeitvorgaben (ADR 0033): Hat ein Satz eine Dauer (Halten, Ausdauer, Intervall), zählt sie statt der
 * festen Ausführungszeit. Runden wiederholen Ausführung und Pause (Intervall: Arbeits- und Pausenphase je Runde, #60).
 */
public final class PlanDuration {

    /** Startwert der Ausführungszeit je Satz in Sekunden (FR-04). */
    public static final int SECONDS_PER_SET = 45;

    private PlanDuration() {}

    public static int estimate(List<PlanExerciseData> exercises, int secondsPerSet) {
        long total = 0;
        for (PlanExerciseData exercise : exercises) {
            for (SetTemplateData set : exercise.sets()) {
                long work = set.durationSeconds() != null ? set.durationSeconds() : secondsPerSet;
                long rounds = set.rounds() != null && set.rounds() > 0 ? set.rounds() : 1;
                total += (work + (set.restSeconds() != null ? set.restSeconds() : 0)) * rounds;
            }
        }
        return (int) Math.min(Integer.MAX_VALUE, total);
    }
}
