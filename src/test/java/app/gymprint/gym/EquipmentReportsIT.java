package app.gymprint.gym;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.event.OutboxDispatcher;
import app.gymprint.exercise.domain.Exercise;
import app.gymprint.gym.service.EquipmentReports;
import app.gymprint.gym.service.GymExecutability;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.MutableClock;
import app.gymprint.test.TestUser;
import io.micrometer.core.instrument.MeterRegistry;
import java.time.Duration;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Akzeptanzkriterien aus #87: Meldungen, Wirksamkeit, Bestätigungsfrage und stille Bestätigung. Die Uhr lässt sich
 * vorstellen, damit die 48 Stunden ablaufen können.
 */
@Import(EquipmentReportsIT.Clocks.class)
class EquipmentReportsIT extends AbstractRepositoryIT {

    private static final UUID ROW = Exercise.libraryId("ex-row");
    private static final UUID ADDUCTOR = Exercise.libraryId("ex-adductor");

    @TestConfiguration(proxyBeanMethods = false)
    static class Clocks {

        @Bean
        @Primary
        MutableClock testClock() {
            return new MutableClock();
        }
    }

    @Autowired
    private MutableClock clock;

    @Autowired
    private JsonMapper json;

    @Autowired
    private JdbcTemplate jdbc;

    @Autowired
    private EquipmentReports reports;

    @Autowired
    private GymExecutability executability;

    @Autowired
    private OutboxDispatcher dispatcher;

    @Autowired
    private MeterRegistry meters;

    @AfterEach
    void resetClock() {
        clock.reset();
    }

    @Test
    void aSecondReporterMakesTheReportEffectiveForEveryoneAndChangesExecutability() throws Exception {
        TestUser first = newUser();
        TestUser second = newUser();
        TestUser third = newUser();
        String token = token();
        UUID gym = gym(first, "Zweite Meldung " + token);
        UUID item = device(first, gym, "Rudergerät " + token, ROW);
        executability.recalculate(gym, true);

        JsonNode own = report(first, item, "defective");
        assertThat(own.get("status").asString()).isEqualTo("defective");
        assertThat(own.get("effectiveStatus").asString()).isEqualTo("available");
        assertThat(own.get("pendingByOthers").asBoolean()).isFalse();

        // Andere sehen den offenen Stand mit dem Zeitpunkt, ab dem er ohne Widerspruch für alle gilt
        JsonNode seen = item(equipment(third, gym), item);
        assertThat(seen.get("status").asString()).isEqualTo("available");
        assertThat(seen.get("pendingStatus").asString()).isEqualTo("defective");
        assertThat(seen.get("pendingByOthers").asBoolean()).isTrue();
        Instant reportedAt = jdbc.queryForObject("select reported_at from equipment_status_report where gym_equipment_id = ?", java.sql.Timestamp.class, item).toInstant();
        assertThat(Instant.parse(seen.get("pendingEffectiveAt").asString())).isEqualTo(reportedAt.plus(48, ChronoUnit.HOURS));
        assertThat(seen.has("reportedBy")).isFalse();

        // Dieselbe Person mehrfach zählt einmal
        report(first, item, "defective");
        report(first, item, "removed");
        assertThat(item(equipment(third, gym), item).get("effectiveStatus").asString()).isEqualTo("available");
        assertThat(jdbc.queryForObject("select count(*) from equipment_status_report where gym_equipment_id = ? and closed_at is null", Long.class, item)).isOne();

        // Zweite Person: „defekt“ sofort wirksam für alle; „nicht mehr da“ bleibt eine offene Stimme (ADR 0119)
        JsonNode effective = report(second, item, "defective");
        assertThat(effective.get("effectiveStatus").asString()).isEqualTo("defective");
        JsonNode forThird = item(equipment(third, gym), item);
        assertThat(forThird.get("status").asString()).isEqualTo("defective");
        assertThat(forThird.get("pendingStatus").asString()).isEqualTo("removed");
        assertThat(forThird.get("pendingEffectiveAt").isNull()).as("Stimmen laufen nicht ab").isTrue();
        assertThat(jdbc.queryForObject("select confirmations from equipment_status_report where gym_equipment_id = ? and reported_by = ?", Integer.class, item, second.ownerId())).isOne();
        assertThat(
            jdbc.queryForObject(
                "select count(*) from gym_change_log where gym_equipment_id = ? and kind = 'equipment-status-changed' and new_value ->> 'reason' = 'confirmed'",
                Long.class,
                item
            )
        ).isOne();

        // Ausführbarkeit ändert sich und meldet es
        executability.recalculate(gym, false);
        JsonNode executable = read(perform(third, get("/api/gyms/" + gym + "/executable-exercises"), null).andExpect(status().isOk()));
        List<String> ids = new ArrayList<>();
        executable.get("exercises").forEach(entry -> ids.add(entry.get("exerciseId").asString()));
        assertThat(ids).doesNotContain(ROW.toString());
        assertThat(jdbc.queryForObject("select count(*) from domain_event where event_type like '%GymExecutabilityChanged' and payload like ?", Long.class, "%" + gym + "%")).isOne();
        assertThat(meters.counter("gymprint.gym.equipment.reports", "event", "effective_confirmed").count()).isPositive();
    }

    @Test
    void withoutObjectionAReportBecomesEffectiveAfter48Hours() throws Exception {
        TestUser reporter = newUser();
        TestUser other = newUser();
        String token = token();
        UUID gym = gym(reporter, "Frist " + token);
        UUID item = device(other, gym, "Crosstrainer " + token, ADDUCTOR);
        report(reporter, item, "defective");

        clock.advance(Duration.ofHours(47));
        reports.applyDue();
        assertThat(item(equipment(other, gym), item).get("effectiveStatus").asString()).isEqualTo("available");

        clock.advance(Duration.ofHours(2));
        assertThat(reports.applyDue()).isPositive();
        JsonNode after = item(equipment(other, gym, true), item);
        assertThat(after.get("effectiveStatus").asString()).isEqualTo("defective");
        assertThat(
            jdbc.queryForObject("select count(*) from gym_change_log where gym_equipment_id = ? and new_value ->> 'reason' = 'expired' and changed_by is null", Long.class, item)
        ).isOne();
        assertThat(reports.applyDue()).as("nichts doppelt").isZero();
    }

    @Test
    void anObjectionWithinThePeriodLiftsTheReport() throws Exception {
        TestUser reporter = newUser();
        TestUser other = newUser();
        String token = token();
        UUID gym = gym(reporter, "Widerspruch " + token);
        UUID item = device(other, gym, "Kabelzug " + token, ROW);
        report(reporter, item, "defective");

        // „Ja“ einer anderen Person
        JsonNode confirmed = read(perform(other, post("/api/gym-equipment/" + item + "/confirm"), null).andExpect(status().isOk()));
        assertThat(confirmed.get("pendingStatus").isNull()).isTrue();
        assertThat(jdbc.queryForObject("select disputed from equipment_status_report where gym_equipment_id = ?", Boolean.class, item)).isTrue();
        assertThat(item(equipment(reporter, gym), item).get("ownReport").isNull()).isTrue();

        clock.advance(Duration.ofHours(49));
        reports.applyDue();
        assertThat(item(equipment(other, gym), item).get("effectiveStatus").asString()).isEqualTo("available");

        // „Läuft wieder“ nach einer wirksamen Meldung wirkt sofort für alle
        report(reporter, item, "defective");
        report(newUser(), item, "defective");
        assertThat(item(equipment(other, gym), item).get("effectiveStatus").asString()).isEqualTo("defective");
        JsonNode again = report(other, item, "available");
        assertThat(again.get("effectiveStatus").asString()).isEqualTo("available");
        assertThat(item(equipment(reporter, gym), item).get("status").asString()).isEqualTo("available");
    }

    @Test
    void reportsInAHomegymApplyAtOnce() throws Exception {
        TestUser owner = newUser();
        String token = token();
        UUID homegym = UUID.randomUUID();
        jdbc.update(
            """
            insert into gym (id, version, created_at, updated_at, name, city, country, time_zone, kind, home_owner_id, search_name, search_city, search_text)
            values (?, 0, now(), now(), ?, 'Ort', 'DE', 'Europe/Berlin', 'home', ?, 'x', 'ort', 'x')""",
            homegym,
            "Keller " + token,
            owner.ownerId()
        );
        UUID item = device(owner, homegym, "Rack " + token, ROW);
        JsonNode reported = report(owner, item, "defective");
        assertThat(reported.get("effectiveStatus").asString()).isEqualTo("defective");
        assertThat(reported.get("ownReport").isNull()).isTrue();
    }

    @Test
    void anOfflineReportCountsFromItsClientTimeAndReachesTheSecondDevice() throws Exception {
        TestUser reporter = newUser();
        TestUser other = newUser();
        String token = token();
        UUID gym = gym(reporter, "Flugmodus " + token);
        UUID item = device(other, gym, "Beinpresse " + token, ADDUCTOR);

        // Abnahmekriterium 23: im Flugmodus gemeldet, später abgeglichen
        Map<String, Object> op = op("gym-equipment", item, Map.of("action", "report", "status", "defective", "via", "skip"));
        op.put("clientTs", clock.instant().minus(50, ChronoUnit.HOURS).toString());
        JsonNode result = push(reporter, op);
        assertThat(result.get("status").asString()).as(result.toString()).isEqualTo("APPLIED");
        assertThat(result.get("server").get("ownReport").asString()).isEqualTo("defective");

        // Zweites Gerät derselben Person liest denselben Stand
        assertThat(item(equipment(reporter, gym), item).get("status").asString()).isEqualTo("defective");

        // Die Wartezeit läuft ab dem Melden auf dem Gerät
        reports.applyDue();
        assertThat(item(equipment(other, gym), item).get("effectiveStatus").asString()).isEqualTo("defective");

        // Unbekannte Herkunft abgewiesen
        assertThat(push(reporter, op("gym-equipment", item, Map.of("action", "report", "status", "removed", "via", "funk"))).get("status").asString()).isNotEqualTo("APPLIED");
    }

    @Test
    void devicesNotConfirmedFor90DaysAreStale() throws Exception {
        TestUser user = newUser();
        String token = token();
        UUID gym = gym(user, "Alt " + token);
        UUID item = device(user, gym, "Hantelbank " + token, ROW);
        assertThat(item(equipment(user, gym), item).get("stale").asBoolean()).isFalse();
        jdbc.update("update gym_equipment set last_confirmed_at = now() - interval '91 days' where id = ?", item);
        JsonNode stale = item(equipment(user, gym), item);
        assertThat(stale.get("stale").asBoolean()).isTrue();
        assertThat(stale.get("unverified").asBoolean()).as("nur „noch nie bestätigt“").isFalse();
    }

    @Test
    void theQuestionPicksAtMostOneDeviceAndOthersCannotAskForAnUnreadableGym() throws Exception {
        TestUser user = newUser();
        TestUser reporter = newUser();
        String token = token();
        UUID gym = gym(user, "Frage " + token);
        UUID rowing = device(user, gym, "Rudergerät " + token, ROW);
        UUID adductor = device(user, gym, "Adduktor " + token, ADDUCTOR);

        // Gerade bestätigt: keine Frage
        perform(user, post("/api/gyms/" + gym + "/confirmation-question"), Map.of("exerciseIds", List.of(ROW, ADDUCTOR))).andExpect(status().isNoContent());

        // Lange nicht bestätigt bzw. mit offener Meldung anderer
        jdbc.update("update gym_equipment set last_confirmed_at = now() - interval '40 days' where id = ?", rowing);
        JsonNode asked = read(
            perform(user, post("/api/gyms/" + gym + "/confirmation-question"), Map.of("exerciseIds", List.of(ROW, ADDUCTOR))).andExpect(status().isOk())
        );
        assertThat(asked.get("id").asString()).isEqualTo(rowing.toString());
        report(reporter, adductor, "defective");
        JsonNode pending = read(
            perform(user, post("/api/gyms/" + gym + "/confirmation-question"), Map.of("exerciseIds", List.of(ROW, ADDUCTOR))).andExpect(status().isOk())
        );
        assertThat(pending.get("id").asString()).as("offene Meldung hat Vorrang").isEqualTo(adductor.toString());
        JsonNode excluded = read(
            perform(user, post("/api/gyms/" + gym + "/confirmation-question"), Map.of("exerciseIds", List.of(ROW, ADDUCTOR), "excludedIds", List.of(adductor))).andExpect(status().isOk())
        );
        assertThat(excluded.get("id").asString()).isEqualTo(rowing.toString());

        // Antwort zählt ohne Personenbezug
        perform(user, post("/api/gyms/" + gym + "/equipment/batch"), Map.of("items", List.of(Map.of("action", "confirm", "id", rowing.toString(), "via", "question")))).andExpect(status().isOk());
        assertThat(meters.counter("gymprint.gym.equipment.question.answers", "answer", "confirm").count()).isPositive();

        UUID homegym = UUID.randomUUID();
        jdbc.update(
            """
            insert into gym (id, version, created_at, updated_at, name, city, country, time_zone, kind, home_owner_id, search_name, search_city, search_text)
            values (?, 0, now(), now(), ?, 'Ort', 'DE', 'Europe/Berlin', 'home', ?, 'x', 'ort', 'x')""",
            homegym,
            "Garage " + token,
            user.ownerId()
        );
        expectNotFoundForOtherUser(post("/api/gyms/" + homegym + "/confirmation-question").contentType(MediaType.APPLICATION_JSON).content("{\"exerciseIds\": []}"));
    }

    @Test
    void successfullyLoggedExercisesConfirmTheirDeviceSilently() throws Exception {
        TestUser user = newUser();
        TestUser reporter = newUser();
        String token = token();
        UUID gym = gym(user, "Still " + token);
        UUID rowing = device(user, gym, "Rudergerät " + token, ROW);
        UUID adductorA = device(user, gym, "Adduktor A " + token, ADDUCTOR);
        UUID adductorB = device(user, gym, "Adduktor B " + token, ADDUCTOR);
        jdbc.update("update gym_equipment set last_confirmed_at = now() - interval '200 days' where gym_id = ?", gym);
        // Gemeldet vor dem Training (das Training widerspricht)
        clock.advance(Duration.ofHours(-3));
        report(reporter, rowing, "defective");
        clock.reset();

        Instant start = clock.instant().minus(2, ChronoUnit.HOURS).truncatedTo(ChronoUnit.SECONDS);
        Map<String, Object> session = new LinkedHashMap<>();
        session.put("startedAt", start.toString());
        session.put("endedAt", start.plusSeconds(2700).toString());
        session.put("gymId", gym.toString());
        session.put("gymSource", "chosen");
        session.put("exercises", List.of(exercise(ROW, "Rudern"), exercise(ADDUCTOR, "Adduktoren")));
        JsonNode pushed = push(user, op("workout-session", UUID.randomUUID(), "CREATE", session));
        assertThat(pushed.get("status").asString()).as(pushed.toString()).isEqualTo("APPLIED");
        dispatcher.deliverDue();

        JsonNode list = equipment(user, gym);
        assertThat(Instant.parse(item(list, rowing).get("lastConfirmedAt").asString())).isEqualTo(start.plusSeconds(2700));
        assertThat(item(list, rowing).get("pendingStatus").isNull()).as("einziges Gerät: zugleich Widerspruch").isTrue();
        assertThat(item(list, adductorA).get("stale").asBoolean()).as("mehrere Geräte ohne Verknüpfung: keins").isTrue();
        assertThat(item(list, adductorB).get("stale").asBoolean()).isTrue();
        assertThat(jdbc.queryForObject("select count(*) from equipment_confirmation where gym_equipment_id = ? and kind = 'derived'", Long.class, rowing)).isOne();

        // Mit verknüpftem Gerät (zuletzt genutzt) wird genau dieses bestätigt
        String settingId = settingId(user, ADDUCTOR, gym).toString();
        Map<String, Object> setting = new LinkedHashMap<>();
        setting.put("exerciseId", ADDUCTOR.toString());
        setting.put("gymId", gym.toString());
        setting.put("gymEquipmentId", adductorB.toString());
        JsonNode linked = push(user, op("equipment-setting", UUID.fromString(settingId), "CREATE", setting));
        assertThat(linked.get("status").asString()).as(linked.toString()).isEqualTo("APPLIED");
        Map<String, Object> foreign = new LinkedHashMap<>(setting);
        foreign.put("gymEquipmentId", UUID.randomUUID().toString());
        assertThat(push(user, op("equipment-setting", UUID.fromString(settingId), "UPDATE", foreign)).get("status").asString()).isNotEqualTo("APPLIED");

        // Erneut gemeldet nach dem Ende des nächsten Trainings: das später ankommende Training widerspricht nicht
        report(reporter, rowing, "defective");
        Map<String, Object> second = new LinkedHashMap<>(session);
        second.put("startedAt", start.plusSeconds(3000).toString());
        second.put("endedAt", start.plusSeconds(5000).toString());
        second.put("exercises", List.of(exercise(ADDUCTOR, "Adduktoren"), exercise(ROW, "Rudern")));
        push(user, op("workout-session", UUID.randomUUID(), "CREATE", second));
        dispatcher.deliverDue();
        JsonNode after = equipment(user, gym);
        assertThat(item(after, adductorB).get("stale").asBoolean()).isFalse();
        assertThat(item(after, adductorA).get("stale").asBoolean()).isTrue();
        assertThat(item(after, rowing).get("pendingStatus").asString()).as("Meldung nach dem Training bleibt offen").isEqualTo("defective");
    }

    // --- Hilfen ---

    private static UUID settingId(TestUser user, UUID exerciseId, UUID gymId) {
        return app.gymprint.settings.service.ExerciseSettingIds.equipmentSetting(user.ownerId(), exerciseId, gymId);
    }

    private static Map<String, Object> exercise(UUID exerciseId, String name) {
        Map<String, Object> set = new LinkedHashMap<>();
        set.put("id", UUID.randomUUID().toString());
        set.put("weightKg", 40);
        set.put("reps", 10);
        Map<String, Object> exercise = new LinkedHashMap<>();
        exercise.put("id", UUID.randomUUID().toString());
        exercise.put("exerciseId", exerciseId.toString());
        exercise.put("exerciseName", name);
        exercise.put("trackingType", "reps_weight");
        exercise.put("sets", List.of(set));
        return exercise;
    }

    private static String token() {
        StringBuilder token = new StringBuilder();
        for (int i = 0; i < 8; i++) {
            token.append((char) ('a' + ThreadLocalRandom.current().nextInt(26)));
        }
        return token.toString();
    }

    private UUID gym(TestUser user, String name) throws Exception {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("name", name);
        body.put("city", name + " Stadt");
        body.put("country", "DE");
        body.put("createDespiteDuplicates", true);
        return id(read(perform(user, post("/api/gyms"), body).andExpect(status().isCreated())));
    }

    private UUID device(TestUser user, UUID gym, String name, UUID exercise) throws Exception {
        Map<String, Object> model = new LinkedHashMap<>();
        model.put("name", name);
        model.put("typeId", "eq-machine");
        model.put("exerciseIds", List.of(exercise));
        UUID modelId = id(read(perform(user, post("/api/equipment-models"), model).andExpect(status().isCreated())).get("model"));
        return id(read(perform(user, post("/api/gyms/" + gym + "/equipment"), Map.of("modelId", modelId)).andExpect(status().isCreated())));
    }

    private JsonNode report(TestUser user, UUID item, String status) throws Exception {
        return read(perform(user, post("/api/gym-equipment/" + item + "/status"), Map.of("status", status)).andExpect(status().isOk()));
    }

    private JsonNode equipment(TestUser user, UUID gymId) throws Exception {
        return equipment(user, gymId, false);
    }

    private JsonNode equipment(TestUser user, UUID gymId, boolean includeRemoved) throws Exception {
        return read(perform(user, get("/api/gyms/" + gymId + "/equipment?includeRemoved=" + includeRemoved), null).andExpect(status().isOk()));
    }

    private static JsonNode item(JsonNode list, UUID id) {
        for (JsonNode area : list.get("areas")) {
            for (JsonNode item : area.get("items")) {
                if (item.get("id").asString().equals(id.toString())) {
                    return item;
                }
            }
        }
        throw new AssertionError("Gerät fehlt: " + id);
    }

    private JsonNode read(ResultActions actions) throws Exception {
        return json.readTree(actions.andReturn().getResponse().getContentAsString());
    }

    private ResultActions perform(TestUser user, MockHttpServletRequestBuilder request, Object body) throws Exception {
        request.with(user.login()).with(csrf());
        if (body != null) {
            request.contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(body));
        }
        return mockMvc.perform(request);
    }

    private Map<String, Object> op(String entity, UUID id, Map<String, Object> patch) {
        return op(entity, id, "COMMUNITY", patch);
    }

    private Map<String, Object> op(String entity, UUID id, String type, Map<String, Object> patch) {
        Map<String, Object> op = new LinkedHashMap<>();
        op.put("idempotencyKey", UUID.randomUUID());
        op.put("entity", entity);
        op.put("id", id);
        op.put("op", type);
        op.put("patch", patch);
        op.put("clientTs", clock.instant());
        return op;
    }

    private JsonNode push(TestUser user, Map<String, Object> operation) throws Exception {
        return read(perform(user, post("/api/sync/push"), Map.of("operations", List.of(operation))).andExpect(status().isOk())).get("results").get(0);
    }

    private static UUID id(JsonNode node) {
        return UUID.fromString(node.get("id").asString());
    }
}
