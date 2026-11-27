package app.gymprint.workout;

import static org.assertj.core.api.Assertions.assertThat;

import app.gymprint.exercise.domain.TrackingType;
import app.gymprint.exercise.domain.WireValue;
import app.gymprint.plan.domain.SetSide;
import app.gymprint.workout.domain.SetType;
import app.gymprint.workout.service.WorkoutMetrics;
import java.math.BigDecimal;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Kennzahlen und Bestleistungen (#67, Runden-Formate #70) mit denselben Fällen wie der Client ({@code metrics.spec.ts}): Ändert sich eine
 * Regel, ändern sich {@link WorkoutMetrics}, {@code metrics.ts} und {@code docs/formate/kennzahlen-fixtures.json}
 * gemeinsam.
 */
class WorkoutMetricsTest {

    private static final JsonNode FIXTURES = read();

    private static JsonNode read() {
        try {
            return JsonMapper.builder().build().readTree(Files.readString(Path.of("docs/formate/kennzahlen-fixtures.json")));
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

    static Stream<Named> sessions() {
        List<Named> result = new ArrayList<>();
        FIXTURES.get("sessions").forEach(node -> result.add(new Named(node.get("name").asString(), node)));
        return result.stream();
    }

    static Stream<Named> estimatedMax() {
        List<Named> result = new ArrayList<>();
        FIXTURES.get("estimatedMax").forEach(node -> result.add(new Named(node.toString(), node)));
        return result.stream();
    }

    static Stream<Named> pace() {
        List<Named> result = new ArrayList<>();
        FIXTURES.get("pace").forEach(node -> result.add(new Named(node.toString(), node)));
        return result.stream();
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("sessions")
    void sessionsMatchTheSharedCases(Named named) {
        JsonNode node = named.node();
        List<WorkoutMetrics.Exercise> exercises = exercises(node.get("exercises"));
        WorkoutMetrics.Totals totals = WorkoutMetrics.totals(Instant.parse(node.get("startedAt").asString()), Instant.parse(node.get("endedAt").asString()), exercises);
        JsonNode expected = node.get("expected").get("totals");
        assertThat(totals.durationSeconds()).as("durationSeconds").isEqualTo(expected.get("durationSeconds").asInt());
        assertThat(totals.activeSeconds()).as("activeSeconds").isEqualTo(expected.get("activeSeconds").asInt());
        assertThat(totals.pauseSeconds()).as("pauseSeconds").isEqualTo(expected.get("pauseSeconds").asInt());
        assertThat(totals.setCount()).as("setCount").isEqualTo(expected.get("setCount").asInt());
        assertThat(totals.volumeKg()).as("volumeKg").isEqualByComparingTo(expected.get("volumeKg").decimalValue());
        assertThat(totals.workSeconds()).as("workSeconds").isEqualTo(expected.get("workSeconds").asInt());
        assertThat(totals.distanceMeters()).as("distanceMeters").isEqualByComparingTo(expected.get("distanceMeters").decimalValue());
        JsonNode fulfillment = expected.get("planFulfillmentPercent");
        assertThat(totals.planFulfillmentPercent()).as("planFulfillmentPercent").isEqualTo(fulfillment.isNull() ? null : fulfillment.asInt());

        List<String> bestSets = exercises.stream().map(exercise -> {
            WorkoutMetrics.Set best = WorkoutMetrics.bestSet(exercise.trackingType(), exercise.sets());
            return best == null ? null : best.id();
        }).toList();
        List<String> expectedBest = new ArrayList<>();
        node.get("expected").get("bestSets").forEach(id -> expectedBest.add(id.isNull() ? null : id.asString()));
        assertThat(bestSets).as("bestSets").isEqualTo(expectedBest);

        JsonNode summaries = node.get("expected").get("summaries");
        if (summaries != null) {
            assertThat(summaries.size()).as("summaries").isEqualTo(exercises.size());
            for (int i = 0; i < exercises.size(); i++) {
                WorkoutMetrics.Summary summary = WorkoutMetrics.summary(exercises.get(i).trackingType(), exercises.get(i).sets());
                JsonNode want = summaries.get(i);
                String label = "summary " + i;
                assertThat(summary.setCount()).as(label + " setCount").isEqualTo(want.get("setCount").asInt());
                assertThat(summary.warmupCount()).as(label + " warmupCount").isEqualTo(want.get("warmupCount").asInt());
                assertThat(summary.repsTotal()).as(label + " repsTotal").isEqualTo(integer(want, "repsTotal"));
                assertThat(summary.volumeKg() == null ? null : summary.volumeKg().stripTrailingZeros())
                    .as(label + " volumeKg")
                    .isEqualTo(decimal(want, "volumeKg") == null ? null : decimal(want, "volumeKg").stripTrailingZeros());
                assertThat(summary.workSeconds()).as(label + " workSeconds").isEqualTo(want.get("workSeconds").asInt());
                assertThat(summary.distanceMeters()).as(label + " distanceMeters").isEqualByComparingTo(want.get("distanceMeters").decimalValue());
                assertThat(summary.bestSetId()).as(label + " bestSetId").isEqualTo(want.get("bestSetId").isNull() ? null : want.get("bestSetId").asString());
                assertThat(summary.longestSeconds()).as(label + " longestSeconds").isEqualTo(integer(want, "longestSeconds"));
                assertThat(summary.roundsTotal()).as(label + " roundsTotal").isEqualTo(integer(want, "roundsTotal"));
                assertThat(summary.paceSecondsPerKm()).as(label + " paceSecondsPerKm").isEqualTo(integer(want, "paceSecondsPerKm"));
                assertThat(summary.loadDistanceMeters() == null ? null : summary.loadDistanceMeters().stripTrailingZeros())
                    .as(label + " loadDistanceMeters")
                    .isEqualTo(decimal(want, "loadDistanceMeters") == null ? null : decimal(want, "loadDistanceMeters").stripTrailingZeros());
                JsonNode sides = want.get("sides");
                if (sides == null || sides.isNull()) {
                    assertThat(summary.left()).as(label + " sides").isNull();
                } else {
                    assertThat(summary.left()).as(label + " left").isEqualTo(new WorkoutMetrics.SideTotals(sides.get("left").get("reps").asInt(), sides.get("left").get("durationSeconds").asInt()));
                    assertThat(summary.right()).as(label + " right").isEqualTo(new WorkoutMetrics.SideTotals(sides.get("right").get("reps").asInt(), sides.get("right").get("durationSeconds").asInt()));
                }
            }
        }

        JsonNode groups = node.get("expected").get("groups");
        if (groups != null) {
            List<WorkoutMetrics.GroupSummary> want = new ArrayList<>();
            groups.forEach(group ->
                want.add(
                    new WorkoutMetrics.GroupSummary(
                        group.get("id").asString(),
                        group.get("type").asString(),
                        group.get("rounds").asInt(),
                        group.get("partialReps").asInt(),
                        group.get("seconds").asInt()
                    )
                )
            );
            assertThat(WorkoutMetrics.groupSummaries(exercises)).as("groups").isEqualTo(want);
        }

        List<WorkoutMetrics.Record> records = WorkoutMetrics.records(exercises, WorkoutMetrics.bests(exercises(node.get("previous"))));
        JsonNode expectedRecords = node.get("expected").get("records");
        assertThat(records).as("records").hasSize(expectedRecords.size());
        for (int i = 0; i < records.size(); i++) {
            WorkoutMetrics.Record record = records.get(i);
            JsonNode want = expectedRecords.get(i);
            assertThat(record.key()).isEqualTo(want.get("key").asString());
            assertThat(record.setId()).isEqualTo(want.get("setId").asString());
            assertThat(record.kind().wire()).isEqualTo(want.get("kind").asString());
            assertThat(record.reps()).isEqualTo(want.has("reps") ? want.get("reps").asInt() : null);
            assertThat(record.value()).isEqualByComparingTo(want.get("value").decimalValue());
        }
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("estimatedMax")
    void estimatedMaxMatchesTheSharedCases(Named named) {
        JsonNode node = named.node();
        BigDecimal value = WorkoutMetrics.estimatedMax(node.get("weightKg").decimalValue(), node.get("reps").asInt());
        if (node.get("expected").isNull()) {
            assertThat(value).isNull();
        } else {
            assertThat(value).isEqualByComparingTo(node.get("expected").decimalValue());
        }
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("pace")
    void paceMatchesTheSharedCases(Named named) {
        JsonNode node = named.node();
        Integer value = WorkoutMetrics.pace(node.get("durationSeconds").asInt(), node.get("distanceMeters").decimalValue());
        assertThat(value).isEqualTo(node.get("expected").isNull() ? null : node.get("expected").asInt());
    }

    private static List<WorkoutMetrics.Exercise> exercises(JsonNode list) {
        List<WorkoutMetrics.Exercise> result = new ArrayList<>();
        for (JsonNode exercise : list) {
            List<WorkoutMetrics.Target> targets = new ArrayList<>();
            if (exercise.has("targets")) {
                for (JsonNode target : exercise.get("targets")) {
                    targets.add(new WorkoutMetrics.Target(integer(target, "reps"), integer(target, "durationSeconds"), decimal(target, "distanceMeters"), integer(target, "rounds")));
                }
            }
            List<WorkoutMetrics.Set> sets = new ArrayList<>();
            for (JsonNode set : exercise.get("sets")) {
                sets.add(
                    new WorkoutMetrics.Set(
                        set.get("id").asString(),
                        set.has("setType") ? WireValue.parse(SetType.class, set.get("setType").asString()) : SetType.NORMAL,
                        decimal(set, "weightKg"),
                        integer(set, "reps"),
                        integer(set, "durationSeconds"),
                        decimal(set, "distanceMeters"),
                        integer(set, "rounds"),
                        set.has("startedAt") ? Instant.parse(set.get("startedAt").asString()) : null,
                        set.has("completedAt") ? Instant.parse(set.get("completedAt").asString()) : null,
                        set.has("side") ? WireValue.parse(SetSide.class, set.get("side").asString()) : null,
                        integer(set, "round"),
                        set.has("partial") && set.get("partial").asBoolean()
                    )
                );
            }
            result.add(
                new WorkoutMetrics.Exercise(
                    exercise.get("key").asString(),
                    WireValue.parse(TrackingType.class, exercise.get("trackingType").asString()),
                    exercise.has("status") ? exercise.get("status").asString() : null,
                    targets,
                    sets,
                    group(exercise.get("group"))
                )
            );
        }
        return result;
    }

    private static WorkoutMetrics.Group group(JsonNode group) {
        if (group == null || group.isNull()) {
            return null;
        }
        return new WorkoutMetrics.Group(group.get("id").asString(), group.get("type").asString(), integer(group, "timeCapSeconds"), integer(group, "minutes"));
    }

    private static Integer integer(JsonNode node, String field) {
        return node.has(field) && !node.get(field).isNull() ? node.get(field).asInt() : null;
    }

    private static BigDecimal decimal(JsonNode node, String field) {
        return node.has(field) && !node.get(field).isNull() ? node.get(field).decimalValue() : null;
    }
}
