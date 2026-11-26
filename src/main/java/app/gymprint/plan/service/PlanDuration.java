package app.gymprint.plan.service;

import app.gymprint.plan.domain.PlanGroupType;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

/**
 * Geschätzte Dauer eines Plans (FR-04, FA-PLAN-06): Summe aller Pausen plus eine feste Ausführungszeit je Satz.
 * Dieselbe Rechnung steht im Client ({@code frontend/src/app/core/plans/plan-duration.ts}); beide prüfen dieselben
 * Fälle aus {@code src/test/resources/plan/duration-cases.json}.
 *
 * <p>Ergänzung für Zeitvorgaben (ADR 0033): Hat ein Satz eine Dauer (Halten, Ausdauer, Intervall), zählt sie statt der
 * festen Ausführungszeit. Runden wiederholen Ausführung und Pause (Intervall: Arbeits- und Pausenphase je Runde, #60).
 *
 * <p>Gruppen (#61, ADR 0035): AMRAP zählt das Zeitfenster, EMOM die Minuten, jeweils plus die Pause nach der Gruppe.
 * Supersatz und Zirkel zählen je Runde die Ausführung von Satz Nummer „Runde“ jeder Übung (fehlt er, der letzte
 * Satz; ein Satzpaar links/rechts zählt als ein Satz) plus die Pause nach der Runde; die Pausen der Sätze entfallen,
 * nur die Pausenphasen von Sätzen mit Runden (Intervall) zählen weiter.
 */
public final class PlanDuration {

    /** Startwert der Ausführungszeit je Satz in Sekunden (FR-04). */
    public static final int SECONDS_PER_SET = 45;

    private PlanDuration() {}

    public static int estimate(List<PlanExerciseData> exercises, int secondsPerSet) {
        long total = 0;
        int i = 0;
        while (i < exercises.size()) {
            PlanExerciseData exercise = exercises.get(i);
            UUID group = exercise.groupId();
            if (group == null) {
                for (SetTemplateData set : exercise.sets()) {
                    long work = set.durationSeconds() != null ? set.durationSeconds() : secondsPerSet;
                    long rounds = set.rounds() != null && set.rounds() > 0 ? set.rounds() : 1;
                    total += (work + (set.restSeconds() != null ? set.restSeconds() : 0)) * rounds;
                }
                i++;
                continue;
            }
            int end = i;
            while (end < exercises.size() && group.equals(exercises.get(end).groupId())) {
                end++;
            }
            total += group(exercises.subList(i, end), secondsPerSet);
            i = end;
        }
        return (int) Math.min(Integer.MAX_VALUE, total);
    }

    private static long group(List<PlanExerciseData> members, int secondsPerSet) {
        PlanExerciseData first = members.getFirst();
        String params = first.groupParams();
        long restAfter = PlanGroups.param(params, PlanGroups.REST_AFTER);
        PlanGroupType type = PlanGroups.type(first.groupType());
        return switch (type) {
            case AMRAP -> PlanGroups.param(params, PlanGroups.TIME_CAP) + restAfter;
            case EMOM -> PlanGroups.param(params, PlanGroups.MINUTES) * 60L + restAfter;
            case SUPERSET, CIRCUIT -> {
                int rounds = PlanGroups.param(params, PlanGroups.ROUNDS);
                List<List<List<SetTemplateData>>> rows = members.stream().map(member -> rows(member.sets())).toList();
                long sum = 0;
                for (int round = 0; round < rounds; round++) {
                    for (List<List<SetTemplateData>> memberRows : rows) {
                        if (memberRows.isEmpty()) {
                            continue;
                        }
                        for (SetTemplateData set : memberRows.get(Math.min(round, memberRows.size() - 1))) {
                            sum += execution(set, secondsPerSet);
                        }
                    }
                    sum += restAfter;
                }
                yield sum;
            }
        };
    }

    /** Ausführung eines Satzes in der Gruppe: ohne seine Pause, außer bei Runden (Pausenphase des Intervalls). */
    private static long execution(SetTemplateData set, int secondsPerSet) {
        long work = set.durationSeconds() != null ? set.durationSeconds() : secondsPerSet;
        if (set.rounds() == null) {
            return work;
        }
        return (work + (set.restSeconds() != null ? set.restSeconds() : 0)) * set.rounds();
    }

    /** Sätze als Zeilen: ein Paar links, rechts ist eine Zeile, sonst jeder Satz für sich. */
    private static List<List<SetTemplateData>> rows(List<SetTemplateData> sets) {
        List<List<SetTemplateData>> rows = new ArrayList<>();
        for (int i = 0; i < sets.size(); i++) {
            SetTemplateData set = sets.get(i);
            if ("left".equals(set.side()) && i + 1 < sets.size() && "right".equals(sets.get(i + 1).side())) {
                rows.add(List.of(set, sets.get(i + 1)));
                i++;
            } else {
                rows.add(List.of(set));
            }
        }
        return rows;
    }
}
