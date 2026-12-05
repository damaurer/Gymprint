package app.gymprint.gym;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.exercise.domain.Exercise;
import app.gymprint.exercise.service.ExerciseAdminService;
import app.gymprint.gym.event.GymExecutabilityChanged;
import app.gymprint.gym.service.ExerciseOverrideIds;
import app.gymprint.gym.service.GymExecutability;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Akzeptanzkriterien aus #85: Ausführbarkeit von Übungen je Gym. Jeder Test legt eigene Gyms und Geräte an. */
class ExecutabilityIT extends AbstractRepositoryIT {

    private static final UUID LEG_PRESS = Exercise.libraryId("ex-leg-presses-wide");
    private static final UUID LEG_PRESS_CALF = Exercise.libraryId("ex-leg-press-calf-raise");
    private static final UUID LEG_PRESS_NARROW = Exercise.libraryId("ex-leg-presses-narrow");
    private static final UUID BENCH = Exercise.libraryId("ex-bench-press");
    private static final UUID MACHINE_BENCH = Exercise.libraryId("ex-machine-bench-press");
    private static final UUID PUSH_UP = Exercise.libraryId("ex-push-up-wide");
    private static final UUID CABLE_ROW = Exercise.libraryId("ex-cablerow");
    private static final UUID ADDUCTOR = Exercise.libraryId("ex-adductor");

    @Autowired
    private JsonMapper json;

    @Autowired
    private JdbcTemplate jdbc;

    @Autowired
    private GymExecutability executability;

    @Autowired
    private ExerciseAdminService exerciseAdmin;

    @Test
    void aLegPressCapturedByOneMemberMakesBothExercisesExecutableInAnotherGym() throws Exception {
        // Abnahmekriterium 27
        TestUser first = newUser();
        TestUser second = newUser();
        String token = token();
        UUID gymA = gym(first, "Beinstudio A " + token);
        UUID gymB = gym(second, "Beinstudio B " + token);
        UUID empty = gym(second, "Leer " + token);

        UUID model = id(createModel(first, model("Beinpresse " + token, "eq-machine", List.of(LEG_PRESS, LEG_PRESS_CALF))).get("model"));
        adopt(first, gymA, model);
        UUID device = id(adopt(second, gymB, model));

        Map<UUID, JsonNode> inB = executable(second, gymB);
        assertThat(inB).containsKeys(LEG_PRESS, LEG_PRESS_CALF, PUSH_UP);
        assertThat(ids(inB.get(LEG_PRESS).get("equipmentIds"))).containsExactly(device);
        assertThat(inB.get(LEG_PRESS).get("anywhere").asBoolean()).isFalse();
        assertThat(inB.get(PUSH_UP).get("anywhere").asBoolean()).isTrue();
        assertThat(inB).doesNotContainKey(BENCH);

        // Körpergewicht geht auch im leeren Gym
        Map<UUID, JsonNode> inEmpty = executable(second, empty);
        assertThat(inEmpty).containsKey(PUSH_UP).doesNotContainKeys(LEG_PRESS, LEG_PRESS_CALF);
        assertThat(inEmpty.values()).allMatch(item -> item.get("anywhere").asBoolean());
    }

    @Test
    void anExclusionBeatsTheDeviceAndAnAdditionOnADeviceFollowsItsStatus() throws Exception {
        TestUser user = newUser();
        String token = token();
        UUID gym = gym(user, "Anpassung " + token);
        UUID model = id(createModel(user, model("Kabelturm " + token, "eq-cable", List.of(CABLE_ROW, LEG_PRESS))).get("model"));
        UUID device = id(adopt(user, gym, model));

        // „Ausschließen“ am Gerät und „Ergänzen nur in diesem Gym“ am Gerät
        JsonNode excluded = override(user, gym, LEG_PRESS, device, "excluded");
        assertThat(id(excluded)).isEqualTo(ExerciseOverrideIds.of(gym, LEG_PRESS, device));
        override(user, gym, ADDUCTOR, device, "added");
        Map<UUID, JsonNode> now = executable(user, gym);
        assertThat(now).containsKeys(CABLE_ROW, ADDUCTOR).doesNotContainKey(LEG_PRESS);
        assertThat(ids(now.get(ADDUCTOR).get("equipmentIds"))).containsExactly(device);

        // Gym-weit ausgeschlossen schlägt auch Körpergewicht; Aufheben stellt es wieder her
        override(user, gym, PUSH_UP, null, "excluded");
        assertThat(executable(user, gym)).doesNotContainKey(PUSH_UP);
        override(user, gym, PUSH_UP, null, null);
        assertThat(executable(user, gym)).containsKey(PUSH_UP);
        assertThat(texts(read(perform(user, get("/api/gyms/" + gym + "/exercise-overrides"), null).andExpect(status().isOk())), "kind")).containsExactlyInAnyOrder(
            "excluded",
            "added"
        );

        // Wird das Gerät für alle defekt (wirksam ab #87), fällt die Ergänzung am Gerät weg
        jdbc.update("update gym_equipment set status = 'defective' where id = ?", device);
        executability.recalculate(gym, true);
        assertThat(executable(user, gym)).doesNotContainKeys(ADDUCTOR, CABLE_ROW);

        // Unbekanntes Gerät oder Gerät eines anderen Gyms: ungültig
        UUID other = gym(user, "Anderes " + token);
        perform(user, post("/api/gyms/" + other + "/exercise-overrides"), body(LEG_PRESS, device, "added")).andExpect(status().isBadRequest());
        perform(user, post("/api/gyms/" + UUID.randomUUID() + "/exercise-overrides"), body(LEG_PRESS, null, "added")).andExpect(status().isNotFound());
        perform(user, get("/api/gyms/" + UUID.randomUUID() + "/executable-exercises"), null).andExpect(status().isNotFound());
    }

    @Test
    void anOwnReportCountsAtOnceForTheReporterButNotYetForOthers() throws Exception {
        TestUser reporter = newUser();
        TestUser other = newUser();
        String token = token();
        UUID gym = gym(reporter, "Meldung " + token);
        UUID model = id(createModel(reporter, model("Beinpresse M " + token, "eq-machine", List.of(LEG_PRESS))).get("model"));
        UUID device = id(adopt(reporter, gym, model));
        assertThat(executable(reporter, gym)).containsKey(LEG_PRESS);

        perform(reporter, post("/api/gym-equipment/" + device + "/status"), Map.of("status", "defective")).andExpect(status().isOk());

        assertThat(executable(reporter, gym)).doesNotContainKey(LEG_PRESS).containsKey(PUSH_UP);
        assertThat(executable(other, gym)).containsKey(LEG_PRESS);
    }

    @Test
    void aChangeToTheInventoryPublishesTheEventExactlyOncePerGym() throws Exception {
        TestUser user = newUser();
        String token = token();
        UUID gym = gym(user, "Ereignis " + token);
        UUID gymOther = gym(user, "Ereignis Zwei " + token);
        UUID press = id(createModel(user, model("Presse E " + token, "eq-machine", List.of(LEG_PRESS))).get("model"));
        UUID calf = id(createModel(user, model("Wade E " + token, "eq-machine", List.of(LEG_PRESS_CALF))).get("model"));
        // Erste Berechnung meldet nichts
        executability.recalculate(gym, false);
        executability.recalculate(gymOther, false);
        assertThat(events(gym)).isEmpty();

        // Zwei Geräte in einer Sammelpflege, ein Gerät im zweiten Gym: je Gym genau ein Ereignis
        List<Map<String, Object>> items = List.of(
            Map.of("action", "adopt", "id", UUID.randomUUID(), "gymId", gym, "modelId", press),
            Map.of("action", "adopt", "id", UUID.randomUUID(), "gymId", gym, "modelId", calf)
        );
        perform(user, post("/api/gyms/" + gym + "/equipment/batch"), Map.of("items", items)).andExpect(status().isOk());
        adopt(user, gymOther, press);
        assertThat(jdbc.queryForObject("select due_at is not null from gym_executability where gym_id = ?", Boolean.class, gym)).isTrue();
        jdbc.update("update gym_executability set due_at = now() - interval '1 second' where gym_id in (?, ?)", gym, gymOther);
        assertThat(executability.recalculateDue()).isGreaterThanOrEqualTo(2);
        executability.recalculateDue();

        List<JsonNode> published = events(gym);
        assertThat(published).hasSize(1);
        assertThat(ids(published.getFirst().get("added"))).containsExactlyInAnyOrder(LEG_PRESS, LEG_PRESS_CALF);
        assertThat(published.getFirst().get("removed").size()).isZero();
        assertThat(events(gymOther)).hasSize(1);
    }

    @Test
    void thePlanCheckSuggestsExecutableReplacements() throws Exception {
        TestUser user = newUser();
        String token = token();
        UUID gym = gym(user, "Planprüfung " + token);
        UUID model = id(createModel(user, model("Brustpresse " + token, "eq-machine", List.of(MACHINE_BENCH, LEG_PRESS))).get("model"));
        adopt(user, gym, model);

        JsonNode check = read(perform(user, post("/api/gyms/" + gym + "/plan-check"), Map.of("exerciseIds", List.of(BENCH, LEG_PRESS, LEG_PRESS_NARROW))).andExpect(status().isOk()));
        JsonNode items = check.get("items");
        assertThat(items.size()).isEqualTo(3);
        assertThat(id(items.get(0).get("exerciseId"))).isEqualTo(BENCH);
        assertThat(items.get(0).get("executable").asBoolean()).isFalse();
        List<UUID> replacements = new ArrayList<>();
        items.get(0).get("replacements").forEach(item -> replacements.add(UUID.fromString(item.get("exerciseId").asString())));
        assertThat(replacements).hasSize(3).doesNotContain(BENCH, LEG_PRESS);
        Map<UUID, JsonNode> executable = executable(user, gym);
        assertThat(replacements).allMatch(executable::containsKey);
        assertThat(items.get(1).get("executable").asBoolean()).isTrue();
        // Beinpresse eng: gleiches Muster, ausführbare Beinpresse steht im Plan und fällt als Ersatz weg
        assertThat(items.get(2).get("executable").asBoolean()).isFalse();
        items.get(2).get("replacements").forEach(item -> assertThat(UUID.fromString(item.get("exerciseId").asString())).isNotEqualTo(LEG_PRESS));

        perform(user, post("/api/gyms/" + gym + "/plan-check"), Map.of("exerciseIds", java.util.Collections.nCopies(101, BENCH))).andExpect(status().isBadRequest());
    }

    @Test
    void overridesSyncAsCommunityDataAndMoveWithAMergedExercise() throws Exception {
        TestUser user = newUser();
        TestUser admin = newUser();
        String token = token();
        UUID gym = gym(user, "Abgleich " + token);
        UUID id = ExerciseOverrideIds.of(gym, ADDUCTOR, null);
        Map<String, Object> patch = new LinkedHashMap<>();
        patch.put("gymId", gym);
        patch.put("exerciseId", ADDUCTOR);
        patch.put("equipmentId", null);
        patch.put("kind", "excluded");
        JsonNode result = push(user, op("gym-exercise-override", id, "COMMUNITY", patch));
        assertThat(result.get("status").asString()).isEqualTo("APPLIED");
        assertThat(result.get("server").get("kind").asString()).isEqualTo("excluded");
        // Falsch abgeleitete ID: abgelehnt
        assertThat(push(user, op("gym-exercise-override", UUID.randomUUID(), "COMMUNITY", patch)).get("status").asString()).isEqualTo("REJECTED");

        // Eigene Übung „nur in diesem Gym“ ergänzen: für alle vorgeschlagen, nach Zusammenführen beim Ziel
        UUID own = ownExercise(user, "Eigene Zugübung " + token);
        override(user, gym, own, null, "added");
        assertThat(jdbc.queryForObject("select visibility from exercise where id = ?", String.class, own)).isEqualTo("public");
        assertThat(executable(user, gym)).containsKey(own);
        override(user, gym, ADDUCTOR, null, null);
        long version = jdbc.queryForObject("select version from exercise where id = ?", Long.class, own);
        tx.executeWithoutResult(status -> exerciseAdmin.merge(admin.ownerId(), own, version, ADDUCTOR));
        assertThat(jdbc.queryForObject("select count(*) from gym_exercise_override where exercise_id = ?", Long.class, own)).isZero();
        assertThat(jdbc.queryForObject("select kind from gym_exercise_override where id = ?", String.class, ExerciseOverrideIds.of(gym, ADDUCTOR, null))).isEqualTo("added");
        Map<UUID, JsonNode> after = executable(user, gym);
        assertThat(after).containsKey(ADDUCTOR).doesNotContainKey(own);
    }

    // --- Hilfen ---

    private List<JsonNode> events(UUID gymId) {
        List<JsonNode> result = new ArrayList<>();
        for (String payload : jdbc.queryForList("select payload from domain_event where event_type = ? order by seq", String.class, GymExecutabilityChanged.class.getName())) {
            JsonNode node = json.readTree(payload);
            if (node.get("gymId").asString().equals(gymId.toString())) {
                result.add(node);
            }
        }
        return result;
    }

    private UUID ownExercise(TestUser user, String name) throws Exception {
        UUID own = UUID.randomUUID();
        Map<String, Object> exercise = new LinkedHashMap<>();
        exercise.put("nameDe", name);
        exercise.put("nameEn", name);
        exercise.put("category", "pull");
        exercise.put("movementPattern", "horizontal_pull");
        exercise.put("equipment", "cable");
        exercise.put("muscleGroups", List.of("upper_back"));
        exercise.put("difficulty", "intermediate");
        exercise.put("defaultTrackingType", "reps_weight");
        exercise.put("trackingTypes", List.of("reps_weight"));
        exercise.put("unilateral", false);
        assertThat(push(user, op("exercise", own, "CREATE", exercise)).get("status").asString()).isEqualTo("APPLIED");
        return own;
    }

    private static Map<String, Object> body(UUID exerciseId, UUID equipmentId, String kind) {
        Map<String, Object> body = new HashMap<>();
        body.put("exerciseId", exerciseId);
        body.put("equipmentId", equipmentId);
        body.put("kind", kind);
        return body;
    }

    private JsonNode override(TestUser user, UUID gymId, UUID exerciseId, UUID equipmentId, String kind) throws Exception {
        return read(perform(user, post("/api/gyms/" + gymId + "/exercise-overrides"), body(exerciseId, equipmentId, kind)).andExpect(status().isOk()));
    }

    private Map<UUID, JsonNode> executable(TestUser user, UUID gymId) throws Exception {
        Map<UUID, JsonNode> result = new HashMap<>();
        read(perform(user, get("/api/gyms/" + gymId + "/executable-exercises"), null).andExpect(status().isOk()))
            .get("exercises")
            .forEach(item -> result.put(UUID.fromString(item.get("exerciseId").asString()), item));
        return result;
    }

    private static String token() {
        return Long.toString(ThreadLocalRandom.current().nextLong(1L << 40, 1L << 41), 36);
    }

    private static Map<String, Object> model(String name, String typeId, List<UUID> exerciseIds) {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("name", name);
        body.put("typeId", typeId);
        body.put("exerciseIds", exerciseIds);
        return body;
    }

    private UUID gym(TestUser user, String name) throws Exception {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("name", name);
        body.put("city", name + " Stadt");
        body.put("country", "DE");
        body.put("createDespiteDuplicates", true);
        return id(read(perform(user, post("/api/gyms"), body).andExpect(status().isCreated())));
    }

    private JsonNode createModel(TestUser user, Map<String, Object> body) throws Exception {
        return read(perform(user, post("/api/equipment-models"), body).andExpect(status().isCreated()));
    }

    private JsonNode adopt(TestUser user, UUID gymId, UUID modelId) throws Exception {
        return read(perform(user, post("/api/gyms/" + gymId + "/equipment"), Map.of("modelId", modelId)).andExpect(status().isCreated()));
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

    private static Map<String, Object> op(String entity, UUID id, String type, Map<String, Object> patch) {
        Map<String, Object> op = new LinkedHashMap<>();
        op.put("idempotencyKey", UUID.randomUUID());
        op.put("entity", entity);
        op.put("id", id);
        op.put("op", type);
        op.put("patch", patch);
        op.put("clientTs", Instant.now());
        return op;
    }

    private JsonNode push(TestUser user, Map<String, Object> operation) throws Exception {
        return read(perform(user, post("/api/sync/push"), Map.of("operations", List.of(operation))).andExpect(status().isOk())).get("results").get(0);
    }

    private static UUID id(JsonNode node) {
        return UUID.fromString(node.isString() ? node.asString() : node.get("id").asString());
    }

    private static List<UUID> ids(JsonNode array) {
        List<UUID> ids = new ArrayList<>();
        array.forEach(item -> ids.add(UUID.fromString(item.asString())));
        return ids;
    }

    private static List<String> texts(JsonNode array, String field) {
        List<String> values = new ArrayList<>();
        array.forEach(item -> values.add(item.get(field).asString()));
        return values;
    }
}
