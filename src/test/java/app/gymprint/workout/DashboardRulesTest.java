package app.gymprint.workout;

import static org.assertj.core.api.Assertions.assertThat;

import app.gymprint.workout.service.DashboardRules;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Dashboard (#76) mit denselben Fällen wie der Client ({@code dashboard.spec.ts}): Ändert sich eine Regel, ändern sich
 * {@link DashboardRules}, {@code dashboard.ts} und {@code docs/formate/dashboard-fixtures.json} gemeinsam.
 */
class DashboardRulesTest {

    private static final JsonNode FIXTURES = read();

    private static JsonNode read() {
        try {
            return JsonMapper.builder().build().readTree(Files.readString(Path.of("docs/formate/dashboard-fixtures.json")));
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
        List<DashboardRules.Session> sessions = new ArrayList<>();
        node
            .get("sessions")
            .forEach(s ->
                sessions.add(
                    new DashboardRules.Session(
                        Instant.parse(s.get("endedAt").asString()),
                        s.get("durationSeconds").asInt(),
                        s.get("setCount").asInt(),
                        s.get("volumeKg").decimalValue(),
                        s.get("workSeconds").asInt(),
                        s.get("distanceMeters").decimalValue()
                    )
                )
            );
        DashboardRules.Summary summary = DashboardRules.summarize(
            sessions,
            Instant.parse(node.get("now").asString()),
            ZoneId.of(node.get("zone").asString()),
            node.get("weekStart").asInt(),
            node.get("weeklyTarget").asInt()
        );
        JsonNode expected = node.get("expected");
        assertThat(summary.today()).isEqualTo(LocalDate.parse(expected.get("today").asString()));
        assertTotals(summary.todayTotals(), expected.get("todayTotals"));
        assertThat(summary.week().from()).isEqualTo(LocalDate.parse(expected.get("week").get("from").asString()));
        assertThat(summary.week().to()).isEqualTo(LocalDate.parse(expected.get("week").get("to").asString()));
        assertTotals(summary.week().totals(), expected.get("week").get("totals"));
        JsonNode days = expected.get("days");
        assertThat(summary.days()).hasSize(days.size());
        for (int i = 0; i < days.size(); i++) {
            DashboardRules.Day day = summary.days().get(i);
            JsonNode want = days.get(i);
            assertThat(day.date()).isEqualTo(LocalDate.parse(want.get("date").asString()));
            assertThat(day.sessionCount()).isEqualTo(want.get("sessionCount").asInt());
            assertThat(day.durationSeconds()).isEqualTo(want.get("durationSeconds").asInt());
            assertThat(day.volumeKg()).isEqualByComparingTo(want.get("volumeKg").decimalValue());
        }
        assertThat(summary.streak().weeks()).as("streak").isEqualTo(expected.get("streak").get("weeks").asInt());
        assertThat(summary.streak().currentWeekCounted()).isEqualTo(expected.get("streak").get("currentWeekCounted").asBoolean());
    }

    private static void assertTotals(DashboardRules.Totals totals, JsonNode expected) {
        assertThat(totals.sessionCount()).as("sessionCount").isEqualTo(expected.get("sessionCount").asInt());
        assertThat(totals.durationSeconds()).as("durationSeconds").isEqualTo(expected.get("durationSeconds").asInt());
        assertThat(totals.setCount()).as("setCount").isEqualTo(expected.get("setCount").asInt());
        assertThat(totals.volumeKg()).as("volumeKg").isEqualByComparingTo(expected.get("volumeKg").decimalValue());
        assertThat(totals.workSeconds()).as("workSeconds").isEqualTo(expected.get("workSeconds").asInt());
        assertThat(totals.distanceMeters()).as("distanceMeters").isEqualByComparingTo(expected.get("distanceMeters").decimalValue());
    }
}
