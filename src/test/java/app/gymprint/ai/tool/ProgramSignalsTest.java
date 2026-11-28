package app.gymprint.ai.tool;

import static org.assertj.core.api.Assertions.assertThat;

import app.gymprint.workout.service.WorkoutHistoryService;
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import tools.jackson.databind.json.JsonMapper;

/** Signale der nächtlichen Auswertung (#109, FR-31): deterministisch, ohne Signal kein Modellaufruf. */
class ProgramSignalsTest {

    private static final JsonMapper JSON = JsonMapper.builder().build();
    private static final Instant NOW = Instant.parse("2026-11-20T02:00:00Z");
    private static final UUID PRESS = UUID.randomUUID();
    private static final UUID ROW = UUID.randomUUID();
    private static final UUID DAY = UUID.randomUUID();

    @Test
    void withoutDataThereIsNoSignal() {
        List<ProgramSignals.Signal> signals = compute(List.of(), NOW.minus(Duration.ofDays(3)), 0, Optional.empty());
        assertThat(signals).isEmpty();
        assertThat(ProgramSignals.anyTrigger(signals)).isFalse();
    }

    @Test
    void lowAcceptanceAloneDoesNotTriggerAModelCall() {
        List<ProgramSignals.Signal> signals = compute(List.of(), NOW.minus(Duration.ofDays(3)), 0, Optional.of(0.25));
        assertThat(ProgramSignals.keys(signals)).containsExactly(ProgramSignals.LOW_ACCEPTANCE);
        assertThat(ProgramSignals.anyTrigger(signals)).isFalse();
    }

    @Test
    void exceededTargetsAndLowRatingAreSignals() {
        List<WorkoutHistoryService.ProgramHistorySession> sessions = new ArrayList<>();
        for (int i = 0; i < 3; i++) {
            sessions.add(session(NOW.minus(Duration.ofDays(9 - 3L * i)), 2, exercise(PRESS, "done", 60, 13), exercise(ROW, "done", 50, 12)));
        }
        List<ProgramSignals.Signal> signals = compute(sessions, NOW.minus(Duration.ofDays(10)), 0, Optional.empty());
        assertThat(ProgramSignals.keys(signals)).contains(ProgramSignals.EXCEEDED_TARGETS, ProgramSignals.LOW_RATING).doesNotContain(ProgramSignals.LOW_ACCEPTANCE);
        assertThat(ProgramSignals.anyTrigger(signals)).isTrue();
    }

    @Test
    void adherenceMovesAndAgeOfTheVersion() {
        List<WorkoutHistoryService.ProgramHistorySession> sessions = List.of(session(NOW.minus(Duration.ofDays(20)), null, exercise(PRESS, "done", 60, 8)));
        List<ProgramSignals.Signal> signals = compute(sessions, NOW.minus(Duration.ofDays(9 * 7)), 3, Optional.empty());
        assertThat(ProgramSignals.keys(signals)).contains(ProgramSignals.LOW_ADHERENCE, ProgramSignals.LONG_UNCHANGED, ProgramSignals.FREQUENT_MOVES);
    }

    @Test
    void oftenReplacedAndLowFulfilment() {
        List<WorkoutHistoryService.ProgramHistorySession> sessions = new ArrayList<>();
        for (int i = 0; i < 3; i++) {
            sessions.add(session(NOW.minus(Duration.ofDays(9 - 3L * i)), null, exercise(PRESS, "replaced", null, null), exercise(ROW, "done", 50, 8)));
        }
        List<ProgramSignals.Signal> signals = compute(sessions, NOW.minus(Duration.ofDays(10)), 0, Optional.empty());
        assertThat(ProgramSignals.keys(signals)).contains(ProgramSignals.OFTEN_REPLACED, ProgramSignals.LOW_FULFILMENT);
    }

    @Test
    void rulesFromTheAdministrationSwitchSignalsOffAndMoveThresholds() {
        // #110: ausgeschaltete Signale fallen weg, Schwellen und Akzeptanz kommen aus den Regeln
        List<WorkoutHistoryService.ProgramHistorySession> sessions = List.of(session(NOW.minus(Duration.ofDays(20)), null, exercise(PRESS, "done", 60, 8)));
        Map<String, Boolean> switches = new java.util.LinkedHashMap<>();
        switches.put("long_unchanged", false);
        app.gymprint.program.service.ProgramRules rules = new app.gymprint.program.service.ProgramRules(
            java.time.LocalTime.of(1, 0),
            java.time.LocalTime.of(5, 0),
            10,
            14,
            34,
            20,
            switches,
            new app.gymprint.program.service.ProgramRules.Thresholds(2, 2, 2, 3, 60, 2, 70, 3, 4, 8, 2.0)
        );
        ProgramSignals.Thresholds thresholds = ProgramSignals.Thresholds.of(rules);
        assertThat(thresholds.minAdherence()).isEqualTo(0.6);
        assertThat(thresholds.minAcceptance()).isEqualTo(0.2);
        assertThat(thresholds.disabled()).containsExactly(ProgramSignals.LONG_UNCHANGED);
        List<ProgramSignals.Signal> signals = ProgramSignals.compute(
            new ProgramSignals.Input(Map.of(PRESS, 8, ROW, 8), 3, NOW.minus(Duration.ofDays(9 * 7)), 3, Optional.of(0.25), List.of(), sessions),
            NOW,
            thresholds
        );
        // drei Verschiebungen unter der Schwelle 4, Akzeptanz 25 % über 20 %, „lange unverändert“ aus
        assertThat(ProgramSignals.keys(signals)).contains(ProgramSignals.LOW_ADHERENCE).doesNotContain(ProgramSignals.LONG_UNCHANGED, ProgramSignals.FREQUENT_MOVES, ProgramSignals.LOW_ACCEPTANCE);
    }

    @Test
    void promptNamesTheFactsAndTheAnswerIsParsed() {
        List<ProgramSignals.Signal> signals = List.of(new ProgramSignals.Signal(ProgramSignals.STAGNATION, Map.of("exercises", 2)), new ProgramSignals.Signal(ProgramSignals.LOW_ACCEPTANCE, Map.of("percent", 30)));
        String prompt = ProgramSignals.prompt(signals, List.of("too_much_change"), "de");
        assertThat(prompt).contains("2 Übungen beim besten Satz").contains("Akzeptanz der letzten Vorschläge: 30 %").contains("too_much_change");
        assertThat(ProgramSignals.prompt(signals, List.of(), "en")).contains("2 exercises without progress");

        assertThat(ProgramSignals.parse("{\"propose\":true,\"kind\":\"intensity\",\"reason\":\"Zwei Übungen stagnieren.\"}", JSON)).contains(new ProgramSignals.Decision(true, "intensity", "Zwei Übungen stagnieren."));
        assertThat(ProgramSignals.parse("{\"propose\":false,\"kind\":\"x\",\"reason\":\"Noch zu früh.\"}", JSON)).contains(new ProgramSignals.Decision(false, "rebuild", "Noch zu früh."));
        assertThat(ProgramSignals.parse("{\"propose\":true,\"kind\":\"rebuild\",\"reason\":\"\"}", JSON)).isEmpty();
        assertThat(ProgramSignals.parse("kein JSON", JSON)).isEmpty();
        assertThat(JSON.readTree(ProgramSignals.schema(JSON)).at("/required")).hasSize(3);
    }

    private static List<ProgramSignals.Signal> compute(List<WorkoutHistoryService.ProgramHistorySession> sessions, Instant started, int moves, Optional<Double> acceptance) {
        return ProgramSignals.compute(new ProgramSignals.Input(Map.of(PRESS, 8, ROW, 8), 3, started, moves, acceptance, List.of(), sessions), NOW, ProgramSignals.Thresholds.DEFAULTS);
    }

    private static WorkoutHistoryService.ProgramHistorySession session(Instant endedAt, Integer rating, WorkoutHistoryService.HistoryExercise... exercises) {
        return new WorkoutHistoryService.ProgramHistorySession(endedAt, UUID.randomUUID(), DAY, List.of(exercises), rating);
    }

    private static WorkoutHistoryService.HistoryExercise exercise(UUID id, String status, Integer weight, Integer reps) {
        return new WorkoutHistoryService.HistoryExercise(id, "Übung", "weight_reps", status, 3, BigDecimal.ZERO, weight == null ? null : BigDecimal.valueOf(weight), reps, null, null);
    }
}
