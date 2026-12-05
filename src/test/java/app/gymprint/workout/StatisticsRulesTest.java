package app.gymprint.workout;

import static org.assertj.core.api.Assertions.assertThat;

import app.gymprint.exercise.domain.TrackingType;
import app.gymprint.plan.domain.SetSide;
import app.gymprint.workout.domain.SessionTotals;
import app.gymprint.workout.domain.SetType;
import app.gymprint.workout.service.StatisticsRules;
import app.gymprint.workout.service.WorkoutMetrics;
import java.math.BigDecimal;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.stream.Stream;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.node.JsonNodeFactory;
import tools.jackson.databind.node.ObjectNode;

/**
 * Statistik (#77): Zeiträume und Kennzahlen mit denselben Fällen wie der Client ({@code statistics.spec.ts}); die
 * Wochenwerte aus Einheiten (nur Server) mit eigenen Fällen.
 */
class StatisticsRulesTest {

    private static final JsonMapper JSON = JsonMapper.builder().build();
    private static final JsonNode FIXTURES = read();

    private static JsonNode read() {
        try {
            return JSON.readTree(Files.readString(Path.of("docs/formate/statistik-fixtures.json")));
        } catch (java.io.IOException e) {
            throw new IllegalStateException(e);
        }
    }

    record Named(String name, JsonNode node) {
        @Override
        public String toString() {
            return name;
        }
    }

    static Stream<Named> cases() {
        List<Named> result = new ArrayList<>();
        FIXTURES.get("cases").forEach(node -> result.add(new Named(node.get("name").asString(), node)));
        return result.stream();
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("cases")
    void matchesTheSharedCases(Named named) {
        JsonNode node = named.node();
        StatisticsRules.Period period = StatisticsRules.Period.parse(node.get("period").asString()).orElseThrow();
        LocalDate today = LocalDate.parse(node.get("today").asString());
        int weekStart = node.get("weekStart").asInt();
        int target = node.get("defaultTarget").asInt();
        List<StatisticsRules.Week> weeks = new ArrayList<>();
        node.get("weeks").forEach(week -> weeks.add(JSON.treeToValue(week, StatisticsRules.Week.class)));
        LocalDate first = weeks.isEmpty() ? null : weeks.getFirst().weekStart();
        LocalDate currentWeek = app.gymprint.workout.service.DashboardRules.weekStart(today, weekStart);

        StatisticsRules.Range range = StatisticsRules.range(period, today, weekStart, first);
        StatisticsRules.Range previous = StatisticsRules.previous(period, range);
        List<StatisticsRules.SeriesWeek> series = StatisticsRules.series(weeks, range, target);
        StatisticsRules.Kpis kpis = StatisticsRules.kpis(series, currentWeek, first);
        List<StatisticsRules.SeriesWeek> previousSeries = previous == null ? null : StatisticsRules.series(weeks, previous, target);
        StatisticsRules.Kpis previousKpis = previousSeries == null ? null : StatisticsRules.kpis(previousSeries, currentWeek, first);

        ObjectNode actual = JsonNodeFactory.instance.objectNode();
        actual.set("range", JSON.valueToTree(range));
        actual.set("previousRange", JSON.valueToTree(previous));
        actual.set("kpis", JSON.valueToTree(kpis));
        actual.set("previousKpis", JSON.valueToTree(previousKpis));
        actual.set("change", JSON.valueToTree(previousKpis == null ? null : StatisticsRules.change(kpis, previousKpis)));
        actual.set("streak", JSON.valueToTree(StatisticsRules.streak(weeks, currentWeek, target)));
        actual.set("weeks", JSON.valueToTree(series));
        actual.set("muscles", JSON.valueToTree(StatisticsRules.muscles(series, previousSeries)));
        assertThat(normalized(actual)).isEqualTo(normalized(node.get("expected")));
    }

    /** Zahlen ohne Unterschied zwischen 0 und 0.0, damit Server und Datei gleich aussehen. */
    private static Object normalized(JsonNode node) {
        if (node == null || node.isNull()) {
            return null;
        }
        if (node.isNumber()) {
            return node.decimalValue().stripTrailingZeros();
        }
        if (node.isArray()) {
            List<Object> list = new ArrayList<>();
            node.forEach(item -> list.add(normalized(item)));
            return list;
        }
        if (node.isObject()) {
            Map<String, Object> map = new java.util.TreeMap<>();
            node.properties().forEach(entry -> map.put(entry.getKey(), normalized(entry.getValue())));
            return map;
        }
        return node.isString() ? node.asString() : node.toString();
    }

    // --- Wochenwerte aus Einheiten ---

    private static WorkoutMetrics.Set set(SetType type, String weight, Integer reps, Integer seconds, SetSide side) {
        return new WorkoutMetrics.Set("s", type, weight == null ? null : new BigDecimal(weight), reps, seconds, null, null, null, null, side);
    }

    private static SessionTotals totals(int duration, int active, int sets, String volume, Integer fulfillment, int records) {
        return new SessionTotals(duration, active, duration - active, sets, new BigDecimal(volume), 0, new BigDecimal("0.0"), fulfillment, records);
    }

    @Test
    void splitsTheDurationByActiveTimeAndCountsWorkSetsAtTheMainMuscleGroup() {
        WorkoutMetrics.Exercise bench = new WorkoutMetrics.Exercise(
            "bench",
            TrackingType.REPS_WEIGHT,
            null,
            List.of(),
            List.of(
                set(SetType.WARMUP, "40", 10, null, null),
                set(SetType.NORMAL, "100", 5, null, null),
                set(SetType.NORMAL, "100", 5, null, null)
            )
        );
        WorkoutMetrics.Exercise lunge = new WorkoutMetrics.Exercise(
            "lunge",
            TrackingType.REPS_WEIGHT,
            null,
            List.of(),
            List.of(set(SetType.NORMAL, "20", 8, null, SetSide.LEFT), set(SetType.NORMAL, "20", 8, null, SetSide.RIGHT))
        );
        WorkoutMetrics.Exercise intervals = new WorkoutMetrics.Exercise(
            "bike",
            TrackingType.INTERVAL,
            null,
            List.of(),
            List.of(new WorkoutMetrics.Set("i", SetType.NORMAL, null, null, 30, null, 6, null, null, null))
        );
        // Aktiv: 5 Sätze Kraft × 45 s = 225 s, Intervall 30 s × 6 Runden = 180 s; 3600 s Dauer im Verhältnis
        StatisticsRules.SessionInput session = new StatisticsRules.SessionInput(
            Instant.parse("2026-11-24T18:00:00Z"),
            totals(3600, 405, 6, "1320.0", 80, 2),
            List.of(bench, lunge, intervals)
        );
        StatisticsRules.Week week = StatisticsRules.week(LocalDate.parse("2026-11-23"), List.of(session), Map.of("bench", "chest", "lunge", "quads"));

        assertThat(week.sessionCount()).isEqualTo(1);
        assertThat(week.intervalSeconds()).isEqualTo(1600);
        assertThat(week.enduranceSeconds()).isZero();
        assertThat(week.strengthSeconds()).isEqualTo(2000);
        assertThat(week.durationSeconds()).isEqualTo(3600);
        assertThat(week.planFulfillmentSum()).isEqualTo(80);
        assertThat(week.planFulfillmentCount()).isEqualTo(1);
        assertThat(week.personalRecordCount()).isEqualTo(2);
        assertThat(week.muscleGroups())
            .containsExactly(
                new StatisticsRules.MuscleGroupValues("chest", 2, new BigDecimal("1000.0")),
                // Links und rechts zusammen sind ein Satz (FA-TYPE-07)
                new StatisticsRules.MuscleGroupValues("quads", 1, new BigDecimal("320.0"))
            );
    }

    @Test
    void withoutSetsTheWholeDurationIsStrength() {
        StatisticsRules.SessionInput session = new StatisticsRules.SessionInput(Instant.parse("2026-11-24T18:00:00Z"), totals(600, 0, 0, "0.0", null, 0), List.of());
        StatisticsRules.Week week = StatisticsRules.week(LocalDate.parse("2026-11-23"), List.of(session), Map.of());
        assertThat(week.strengthSeconds()).isEqualTo(600);
        assertThat(week.planFulfillmentCount()).isZero();
        assertThat(week.muscleGroups()).isEmpty();
    }

    @Test
    void weeksFollowTheTimeZoneOfThePersonAroundMidnight() {
        // Sonntag 23:30 und Montag 00:30 in Berlin; in UTC liegen beide am Sonntag
        Instant beforeMidnight = Instant.parse("2026-11-08T22:30:00Z");
        Instant afterMidnight = Instant.parse("2026-11-08T23:30:00Z");
        ZoneId berlin = ZoneId.of("Europe/Berlin");
        assertThat(StatisticsRules.weekOf(beforeMidnight, berlin, 1)).isEqualTo(LocalDate.parse("2026-11-02"));
        assertThat(StatisticsRules.weekOf(afterMidnight, berlin, 1)).isEqualTo(LocalDate.parse("2026-11-09"));
        assertThat(StatisticsRules.weekOf(beforeMidnight, ZoneId.of("UTC"), 1)).isEqualTo(LocalDate.parse("2026-11-02"));
        assertThat(StatisticsRules.weekOf(afterMidnight, ZoneId.of("UTC"), 1)).isEqualTo(LocalDate.parse("2026-11-02"));
        // Wochenbeginn Sonntag: Montag 00:30 Berlin gehört zur Woche ab Sonntag, dem 8.
        assertThat(StatisticsRules.weekOf(afterMidnight, berlin, 7)).isEqualTo(LocalDate.parse("2026-11-08"));
        assertThat(StatisticsRules.weekOf(beforeMidnight, berlin, 7)).isEqualTo(LocalDate.parse("2026-11-08"));
    }

    @Test
    void parsesOnlyTheFivePeriods() {
        assertThat(Stream.of("4w", "3m", "6m", "1y", "all").map(StatisticsRules.Period::parse).allMatch(java.util.Optional::isPresent)).isTrue();
        assertThat(StatisticsRules.Period.parse("2w")).isEmpty();
    }
}
