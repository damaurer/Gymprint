package app.gymprint.program;

import static org.assertj.core.api.Assertions.assertThat;

import app.gymprint.program.service.ScheduleRules;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Wochenplan und fälliger Tag (#106) mit denselben Fällen wie der Client ({@code schedule.spec.ts}): Ändert sich eine
 * Regel, ändern sich {@link ScheduleRules}, {@code schedule.ts} und {@code docs/formate/faelliger-tag-fixtures.json}
 * gemeinsam.
 */
class ScheduleRulesTest {

    private static final JsonNode FIXTURES = read();

    private static JsonNode read() {
        try {
            return JsonMapper.builder().build().readTree(Files.readString(Path.of("docs/formate/faelliger-tag-fixtures.json")));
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

    private static String text(JsonNode node) {
        return node == null || node.isNull() ? null : node.asString();
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("cases")
    void matchesTheSharedCases(Named named) {
        JsonNode node = named.node();
        List<ScheduleRules.Day> days = new ArrayList<>();
        node.get("days").forEach(d -> days.add(new ScheduleRules.Day(d.get("id").asString(), d.get("weekday").isNull() ? null : d.get("weekday").asInt())));
        List<ScheduleRules.Override> overrides = new ArrayList<>();
        node
            .get("overrides")
            .forEach(o ->
                overrides.add(
                    new ScheduleRules.Override(
                        o.get("programDayId").asString(),
                        LocalDate.parse(o.get("weekStart").asString()),
                        ScheduleRules.OverrideKind.parse(o.get("kind").asString()),
                        o.get("newDate").isNull() ? null : LocalDate.parse(o.get("newDate").asString())
                    )
                )
            );
        List<ScheduleRules.Session> sessions = new ArrayList<>();
        node.get("sessions").forEach(s -> sessions.add(new ScheduleRules.Session(Instant.parse(s.get("endedAt").asString()), text(s.get("programDayId")))));
        ScheduleRules.Week week = ScheduleRules.current(
            days,
            overrides,
            sessions,
            Instant.parse(node.get("now").asString()),
            ZoneId.of(node.get("zone").asString()),
            node.get("weekStart").asInt()
        );
        JsonNode expected = node.get("expected");
        assertThat(week.today()).hasToString(expected.get("today").asString());
        assertThat(week.weekStart()).hasToString(expected.get("weekStart").asString());
        assertThat(week.dueDayId()).isEqualTo(text(expected.get("dueDayId")));
        assertThat(week.weekComplete()).isEqualTo(expected.get("weekComplete").asBoolean());
        assertThat(week.plannedCount()).isEqualTo(expected.get("plannedCount").asInt());
        assertThat(week.sessionCount()).isEqualTo(expected.get("sessionCount").asInt());
        assertThat(week.fulfilled()).isEqualTo(expected.get("fulfilled").asBoolean());
        List<String> cells = new ArrayList<>();
        week.days().forEach(cell -> cell.entries().forEach(entry -> cells.add(cell.date() + " " + entry.dayId() + " " + entry.state().wire())));
        List<String> expectedCells = new ArrayList<>();
        expected
            .get("days")
            .forEach(cell -> cell.get("entries").forEach(entry -> expectedCells.add(cell.get("date").asString() + " " + text(entry.get("dayId")) + " " + entry.get("state").asString())));
        assertThat(cells).containsExactlyElementsOf(expectedCells);
        assertThat(week.days()).hasSize(7);
        Map<String, String> planned = new LinkedHashMap<>();
        week.plannedDates().forEach((day, date) -> planned.put(day, date.toString()));
        Map<String, String> expectedPlanned = new LinkedHashMap<>();
        expected.get("plannedDates").properties().forEach(entry -> expectedPlanned.put(entry.getKey(), entry.getValue().asString()));
        assertThat(planned).containsExactlyEntriesOf(expectedPlanned);
    }
}
