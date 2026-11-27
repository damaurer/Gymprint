package app.gymprint.workout;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.exercise.domain.Exercise;
import app.gymprint.gym.domain.GymSearchText;
import app.gymprint.settings.repository.UserEquipmentSettingRepository;
import app.gymprint.settings.service.EquipmentSettingSyncHandler;
import app.gymprint.settings.service.ExerciseSettingIds;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import io.micrometer.core.instrument.MeterRegistry;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Akzeptanzkriterien aus #86 auf dem Server: Gym am Training und an der Einheit, Geräteeinstellungen je Gym, Zähler. */
class WorkoutGymIT extends AbstractRepositoryIT {

    private static final UUID BENCH = Exercise.libraryId("ex-bench-press");

    @Autowired
    private JsonMapper json;

    @Autowired
    private JdbcTemplate jdbc;

    @Autowired
    private UserEquipmentSettingRepository equipmentSettings;

    @Autowired
    private MeterRegistry meters;

    @Test
    void workoutAndSessionStoreGymAndSourceAndToleratePendingOrUnreadableGyms() throws Exception {
        TestUser user = newUser();
        TestUser other = newUser();
        UUID gym = gym(user, "Training " + UUID.randomUUID());
        Instant start = Instant.now().truncatedTo(ChronoUnit.SECONDS).minusSeconds(3600);

        // Gym und Art der Bestimmung stehen am aktiven Training
        UUID workoutId = UUID.randomUUID();
        JsonNode started = push(user, op("active-workout", workoutId, "CREATE", activeWorkout(start, gym, "location")));
        assertThat(started.get("status").asString()).as(started.toString()).isEqualTo("APPLIED");
        assertThat(started.get("server").get("gymId").asString()).isEqualTo(gym.toString());
        assertThat(started.get("server").get("gymSource").asString()).isEqualTo("location");

        // Gymwechsel im Training: ein unbekanntes (noch nicht synchronisiertes) oder fremdes Homegym wird zu „ohne Gym“
        UUID foreignHome = insertHomegym(other.ownerId(), "Keller " + UUID.randomUUID());
        for (UUID unreadable : List.of(UUID.randomUUID(), foreignHome)) {
            JsonNode changed = push(user, op("active-workout", workoutId, "UPDATE", Map.of("gymId", unreadable.toString(), "gymSource", "chosen")));
            assertThat(changed.get("status").asString()).isEqualTo("APPLIED");
            assertThat(changed.get("server").get("gymId").isNull()).isTrue();
        }
        assertThat(jdbc.queryForObject("select gym_source from active_workout where id = ?", String.class, workoutId)).isEqualTo("chosen");
        assertThat(push(user, op("active-workout", workoutId, "UPDATE", Map.of("gymSource", "gps"))).get("errorKey").asString()).isEqualTo("error.validation");

        // Ein zusammengeführtes Gym zeigt auf sein Ziel
        UUID target = gym(user, "Ziel " + UUID.randomUUID());
        jdbc.update("update gym set status = 'merged', merged_into_id = ? where id = ?", target, gym);
        JsonNode merged = push(user, op("active-workout", workoutId, "UPDATE", Map.of("gymId", gym.toString(), "gymSource", "location")));
        assertThat(merged.get("server").get("gymId").asString()).isEqualTo(target.toString());

        // Die Einheit speichert Gym und Art der Bestimmung, „ohne Gym“ als none
        UUID sessionId = UUID.randomUUID();
        JsonNode session = push(user, op("workout-session", sessionId, "CREATE", session(start, gym, "location")));
        assertThat(session.get("status").asString()).as(session.toString()).isEqualTo("APPLIED");
        assertThat(session.get("server").get("gymId").asString()).isEqualTo(target.toString());
        assertThat(session.get("server").get("gymSource").asString()).isEqualTo("location");
        UUID without = UUID.randomUUID();
        Map<String, Object> patch = session(start.minusSeconds(86_400), null, "none");
        JsonNode none = push(user, op("workout-session", without, "CREATE", patch));
        assertThat(none.get("server").get("gymId").isNull()).isTrue();
        assertThat(none.get("server").get("gymSource").asString()).isEqualTo("none");
        JsonNode foreign = push(user, op("workout-session", UUID.randomUUID(), "CREATE", session(start.minusSeconds(2 * 86_400), foreignHome, "chosen")));
        assertThat(foreign.get("server").get("gymId").isNull()).isTrue();

        // Gelöschte Gyms leeren den Verweis
        assertThat(jdbc.queryForList(
            "select rc.delete_rule from information_schema.referential_constraints rc where rc.constraint_name in ('fk_active_workout_gym', 'fk_workout_session_gym')",
            String.class
        )).containsExactly("SET NULL", "SET NULL");
    }

    @Test
    void equipmentSettingsPerGymFallBackToWithoutGymAndCannotMoveBetweenGyms() throws Exception {
        TestUser user = newUser();
        TestUser other = newUser();
        UUID gym = gym(user, "Einstellungen " + UUID.randomUUID());
        UUID perGym = ExerciseSettingIds.equipmentSetting(user.ownerId(), BENCH, gym);
        UUID withoutGym = ExerciseSettingIds.equipmentSetting(user.ownerId(), BENCH, null);
        assertThat(perGym).isNotEqualTo(withoutGym);

        JsonNode created = push(user, op(EquipmentSettingSyncHandler.ENTITY, perGym, "CREATE", Map.of("exerciseId", BENCH, "gymId", gym, "entries", List.of(Map.of("name", "Sitz", "value", "4")))));
        assertThat(created.get("status").asString()).as(created.toString()).isEqualTo("APPLIED");
        assertThat(created.get("server").get("gymId").asString()).isEqualTo(gym.toString());
        push(user, op(EquipmentSettingSyncHandler.ENTITY, withoutGym, "CREATE", Map.of("exerciseId", BENCH, "entries", List.of(Map.of("name", "Sitz", "value", "5")))));
        assertThat(equipmentSettings.findAllByOwnerIdAndExerciseId(user.ownerId(), BENCH)).hasSize(2);

        // Nicht abgeleitete ID, fremdes Homegym, Wechsel des Gyms
        assertThat(push(user, op(EquipmentSettingSyncHandler.ENTITY, UUID.randomUUID(), "CREATE", Map.of("exerciseId", BENCH, "gymId", gym))).get("errorKey").asString()).isEqualTo("error.notFound");
        assertThat(push(user, op(EquipmentSettingSyncHandler.ENTITY, withoutGym, "CREATE", Map.of("exerciseId", BENCH, "gymId", gym))).get("errorKey").asString()).isEqualTo("error.validation");
        UUID foreignHome = insertHomegym(other.ownerId(), "Garage " + UUID.randomUUID());
        UUID foreignId = ExerciseSettingIds.equipmentSetting(user.ownerId(), BENCH, foreignHome);
        assertThat(push(user, op(EquipmentSettingSyncHandler.ENTITY, foreignId, "CREATE", Map.of("exerciseId", BENCH, "gymId", foreignHome))).get("errorKey").asString()).isEqualTo("error.notFound");
        assertThat(push(user, op(EquipmentSettingSyncHandler.ENTITY, perGym, "UPDATE", Map.of("gymId", gym(user, "Anders " + UUID.randomUUID())))).get("errorKey").asString()).isEqualTo("error.validation");
        // Fremde Person: 404
        assertThat(push(other, op(EquipmentSettingSyncHandler.ENTITY, perGym, "UPDATE", Map.of("entries", List.of()))).get("errorKey").asString()).isEqualTo("error.notFound");
    }

    @Test
    void detectionsAreCountedAnonymouslyAndValidated() throws Exception {
        TestUser user = newUser();
        double before = detections("known", "local");
        mockMvc
            .perform(post("/api/gyms/detections").with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"outcome\":\"known\",\"via\":\"local\"}"))
            .andExpect(status().isNoContent());
        assertThat(detections("known", "local")).isEqualTo(before + 1);
        mockMvc
            .perform(post("/api/gyms/detections").with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"outcome\":\"somewhere\",\"via\":\"local\"}"))
            .andExpect(status().isBadRequest());
    }

    private double detections(String outcome, String via) {
        var counter = meters.find("gymprint.gym.detection").tag("outcome", outcome).tag("via", via).counter();
        return counter == null ? 0 : counter.count();
    }

    private UUID gym(TestUser user, String name) throws Exception {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("name", name);
        body.put("city", "Köln");
        body.put("country", "DE");
        body.put("createDespiteDuplicates", true);
        String response = mockMvc
            .perform(post("/api/gyms").with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(body)))
            .andExpect(status().isCreated())
            .andReturn()
            .getResponse()
            .getContentAsString();
        return UUID.fromString(json.readTree(response).get("id").asString());
    }

    private UUID insertHomegym(UUID owner, String name) {
        UUID id = UUID.randomUUID();
        jdbc.update(
            """
            insert into gym (id, version, created_at, updated_at, name, city, country, time_zone, kind, home_owner_id,
              search_name, search_city, search_text)
            values (?, 0, now(), now(), ?, 'Köln', 'DE', 'Europe/Berlin', 'home', ?, ?, ?, ?)""",
            id,
            name,
            owner,
            GymSearchText.normalize(name),
            GymSearchText.normalize("Köln"),
            GymSearchText.of(name, null, "Köln")
        );
        return id;
    }

    private static Map<String, Object> activeWorkout(Instant start, UUID gymId, String source) {
        Map<String, Object> patch = new LinkedHashMap<>();
        patch.put("startedAt", start.toString());
        patch.put("planId", null);
        patch.put("planName", null);
        patch.put("state", Map.of("exercises", List.of(), "currentIndex", 0));
        patch.put("deviceId", "phone");
        patch.put("gymId", gymId.toString());
        patch.put("withoutGym", false);
        patch.put("gymSource", source);
        return patch;
    }

    private static Map<String, Object> session(Instant start, UUID gymId, String source) {
        Map<String, Object> set = Map.of("id", UUID.randomUUID().toString(), "weightKg", 60, "reps", 8);
        Map<String, Object> exercise = new LinkedHashMap<>();
        exercise.put("id", UUID.randomUUID().toString());
        exercise.put("exerciseId", BENCH.toString());
        exercise.put("exerciseName", "Bankdrücken");
        exercise.put("trackingType", "reps_weight");
        exercise.put("sets", List.of(set));
        Map<String, Object> patch = new LinkedHashMap<>();
        patch.put("planId", null);
        patch.put("planName", null);
        patch.put("startedAt", start.toString());
        patch.put("endedAt", start.plusSeconds(2700).toString());
        patch.put("exercises", List.of(exercise));
        patch.put("gymId", gymId == null ? null : gymId.toString());
        patch.put("gymSource", source);
        return patch;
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
        String body = mockMvc
            .perform(
                post("/api/sync/push")
                    .with(user.login())
                    .with(csrf())
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(json.writeValueAsString(Map.of("operations", List.of(operation))))
            )
            .andExpect(status().isOk())
            .andReturn()
            .getResponse()
            .getContentAsString();
        return json.readTree(body).get("results").get(0);
    }
}
