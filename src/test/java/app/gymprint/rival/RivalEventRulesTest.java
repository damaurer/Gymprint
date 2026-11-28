package app.gymprint.rival;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import app.gymprint.exercise.service.ExerciseService;
import app.gymprint.exercise.service.ExerciseService.ExerciseNames;
import app.gymprint.notification.service.PushMessage;
import app.gymprint.rival.repository.RivalEventStore.EventRow;
import app.gymprint.rival.repository.RivalEventStore.RecordRow;
import app.gymprint.rival.service.RivalEventRules;
import app.gymprint.rival.service.RivalTexts;
import java.math.BigDecimal;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalTime;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.UUID;
import java.util.stream.Stream;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;
import org.springframework.context.support.ResourceBundleMessageSource;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Regeln und Texte der Mitteilungen (#118): dieselben Fälle wie der Client ({@code rival-events.spec.ts}), Texte in
 * Sprache und Gewichtseinheit des Empfängers, „Details verbergen“ ohne Namen, Übung und Wert.
 */
class RivalEventRulesTest {

    private static final JsonMapper JSON = JsonMapper.builder().build();
    private static final JsonNode FIXTURES = read();
    private static final UUID BENCH = UUID.randomUUID();
    private static final UUID OWN = UUID.randomUUID();

    private static JsonNode read() {
        try {
            return JSON.readTree(Files.readString(Path.of("docs/formate/kontrahenten-mitteilungen-fixtures.json")));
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

    static Stream<Named> section(String name) {
        List<Named> result = new ArrayList<>();
        FIXTURES.get(name).forEach(node -> result.add(new Named(node.get("name").asString(), node)));
        return result.stream();
    }

    static Stream<Named> records() {
        return section("records");
    }

    static Stream<Named> quiet() {
        return section("quiet");
    }

    static Stream<Named> late() {
        return section("late");
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("records")
    void sharesOnlyRecordsAfterFr33(Named named) {
        JsonNode node = named.node();
        assertThat(
            RivalEventRules.shareable(node.get("kind").asString(), decimal(node.get("value")), decimal(node.get("previous")), node.get("priorSessions").isNull() ? null : node.get("priorSessions").asInt())
        ).isEqualTo(node.get("expected").asBoolean());
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("quiet")
    void quietHoursInLocalTime(Named named) {
        JsonNode node = named.node();
        assertThat(RivalEventRules.quiet(time(node.get("from")), time(node.get("to")), LocalTime.parse(node.get("time").asString()))).isEqualTo(node.get("expected").asBoolean());
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("late")
    void lateEventsOnlyInTheHistory(Named named) {
        JsonNode node = named.node();
        Duration window = "started".equals(node.get("kind").asString()) ? Duration.ofMinutes(15) : Duration.ofHours(24);
        Instant at = node.get("at").isNull() ? null : Instant.parse(node.get("at").asString());
        assertThat(RivalEventRules.late(at, Instant.parse(node.get("now").asString()), window)).isEqualTo(node.get("expected").asBoolean());
    }

    @Test
    void textsFollowLanguageUnitAndHiddenDetails() {
        RivalTexts texts = texts();
        EventRow started = event("started", "{\"planName\":\"Tag B Pull\",\"exerciseCount\":6}", false);
        RivalTexts.Recipient kg = new RivalTexts.Recipient(false, "kg", ZoneId.of("Europe/Berlin"));
        PushMessage push = texts.push(started, List.of(), Map.of(), "Alex", kg, Locale.GERMAN);
        assertThat(push.title()).isEqualTo("Alex");
        assertThat(push.body()).isEqualTo("hat ein Training gestartet: Tag B Pull · 6 Übungen");
        assertThat(push.url()).isEqualTo("/rivals?event=" + started.id());
        assertThat(push.tag()).isEqualTo("gp-rival-" + started.ownerId());
        assertThat(texts.push(started, List.of(), Map.of(), "Alex", kg, Locale.ENGLISH).body()).isEqualTo("started a workout: Tag B Pull · 6 exercises");
        assertThat(texts.body(event("started", "{\"planName\":null,\"exerciseCount\":1}", false), List.of(), Map.of(), kg, Locale.GERMAN)).isEqualTo(
            "hat ein Training gestartet: 1 Übung"
        );
        // Nachgemeldet: Uhrzeit beim Empfänger, nie das Ende
        assertThat(texts.body(event("started", "{}", true), List.of(), Map.of(), kg, Locale.GERMAN)).isEqualTo("hat um 19:05 trainiert");

        EventRow records = event("record", "{}", false);
        RecordRow bench = new RecordRow(UUID.randomUUID(), "heaviest_weight", BENCH, "Bench", 5, new BigDecimal("85.0"), "kg", null);
        Map<UUID, ExerciseNames> names = Map.of(BENCH, new ExerciseNames("Bankdrücken", "Bench press", "reps_weight"));
        assertThat(texts.body(records, List.of(bench), names, kg, Locale.GERMAN)).isEqualTo("neue Bestleistung: Bankdrücken, 85 kg × 5");
        RivalTexts.Recipient lb = new RivalTexts.Recipient(false, "lb", ZoneId.of("Europe/Berlin"));
        assertThat(texts.body(records, List.of(bench), names, lb, Locale.ENGLISH)).isEqualTo("new personal best: Bench press, 187.4 lb × 5");

        RecordRow hold = new RecordRow(UUID.randomUUID(), "longest_hold", OWN, "Eigene Planke", null, new BigDecimal("95"), "s", null);
        RecordRow run = new RecordRow(UUID.randomUUID(), "longest_distance", OWN, "Eigene Planke", null, new BigDecimal("10500"), "m", null);
        RecordRow pace = new RecordRow(UUID.randomUUID(), "fastest_pace", OWN, "Eigene Planke", 5000, new BigDecimal("290"), "s_per_km", null);
        RecordRow withoutValue = new RecordRow(UUID.randomUUID(), "most_reps", BENCH, null, null, null, "reps", null);
        assertThat(texts.body(records, List.of(hold, run, pace, withoutValue), names, kg, Locale.GERMAN)).isEqualTo(
            "4 neue Bestleistungen: Eigene Planke, 1:35 min gehalten · Eigene Planke, 10,5 km · Eigene Planke, Tempo 4:50 /km und 1 weitere"
        );
        assertThat(texts.body(records, List.of(withoutValue), names, kg, Locale.GERMAN)).isEqualTo("neue Bestleistung: Bankdrücken, meiste Wiederholungen");

        // Details verbergen (FA-RIVAL-17): weder Name noch Übung noch Wert
        PushMessage hidden = texts.push(records, List.of(bench), names, "Alex", new RivalTexts.Recipient(true, "kg", ZoneId.of("Europe/Berlin")), Locale.GERMAN);
        assertThat(hidden.title()).isEqualTo("Gymprint");
        assertThat(hidden.body()).isEqualTo("Neues von einem Kontrahenten");
    }

    private static RivalTexts texts() {
        ResourceBundleMessageSource messages = new ResourceBundleMessageSource();
        messages.setBasenames("i18n/rival");
        messages.setDefaultEncoding("UTF-8");
        messages.setFallbackToSystemLocale(false);
        ExerciseService exercises = mock(ExerciseService.class);
        when(exercises.publicNames(org.mockito.ArgumentMatchers.any())).thenReturn(Map.of());
        return new RivalTexts(messages, exercises, JSON);
    }

    private static EventRow event(String kind, String data, boolean late) {
        Instant at = Instant.parse("2026-11-28T18:05:00Z");
        return new EventRow(UUID.randomUUID(), UUID.randomUUID(), kind, UUID.randomUUID(), at, data, late, "published", at, at);
    }

    private static BigDecimal decimal(JsonNode node) {
        return node == null || node.isNull() ? null : new BigDecimal(node.toString());
    }

    private static LocalTime time(JsonNode node) {
        return node == null || node.isNull() ? null : LocalTime.parse(node.asString());
    }
}
