package app.gymprint.settings;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.account.data.ImportMode;
import app.gymprint.account.data.ImportResult;
import app.gymprint.account.data.UserDataDocument;
import app.gymprint.account.data.UserDataRegistry;
import app.gymprint.exercise.domain.Category;
import app.gymprint.exercise.domain.Equipment;
import app.gymprint.exercise.domain.Exercise;
import app.gymprint.exercise.domain.MovementPattern;
import app.gymprint.exercise.domain.MuscleGroup;
import app.gymprint.exercise.domain.TrackingType;
import app.gymprint.exercise.repository.ExerciseRepository;
import app.gymprint.exercise.service.ExerciseMergeParticipant;
import app.gymprint.settings.domain.SettingSource;
import app.gymprint.settings.domain.UserEquipmentSetting;
import app.gymprint.settings.domain.UserExerciseSetting;
import app.gymprint.settings.repository.UserEquipmentSettingRepository;
import app.gymprint.settings.repository.UserExerciseSettingRepository;
import app.gymprint.settings.service.EquipmentSettingSyncHandler;
import app.gymprint.settings.service.ExerciseSettingIds;
import app.gymprint.settings.service.ExerciseSettingSyncHandler;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestIds;
import app.gymprint.test.TestUser;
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

/** Akzeptanzkriterien aus #71 auf dem Server: Übungs- und Geräteeinstellungen mit „neuester gewinnt“. */
class ExerciseSettingIT extends AbstractRepositoryIT {

    private static final UUID ROWER = Exercise.libraryId("ex-row");
    private static final UUID BENCH = Exercise.libraryId("ex-bench-press");

    @Autowired
    private JsonMapper json;

    @Autowired
    private UserExerciseSettingRepository exerciseSettings;

    @Autowired
    private UserEquipmentSettingRepository equipmentSettings;

    @Autowired
    private ExerciseRepository exercises;

    @Autowired
    private UserDataRegistry registry;

    @Autowired
    private List<ExerciseMergeParticipant> participants;

    @Autowired
    private JdbcTemplate jdbc;

    @Test
    void twoDevicesChangingTheSameExerciseOfflineAreMergedLatestWins() throws Exception {
        TestUser user = newUser();
        UUID id = ExerciseSettingIds.exerciseSetting(user.ownerId(), ROWER);
        Instant t0 = Instant.now().minus(1, ChronoUnit.HOURS);

        // Beide Geräte legen offline denselben Datensatz an (gleiche abgeleitete ID)
        JsonNode a = pushOne(user, op(ExerciseSettingSyncHandler.ENTITY, id, "CREATE", Map.of("exerciseId", ROWER, "trackingType", "interval", "params", Map.of("intervalWork", 30, "intervalRest", 30), "source", "workout"), t0.plusSeconds(20)));
        JsonNode b = pushOne(user, op(ExerciseSettingSyncHandler.ENTITY, id, "CREATE", Map.of("exerciseId", ROWER, "params", Map.of("intervalWork", 40), "setCount", 4), t0));
        assertThat(a.get("status").asString()).isEqualTo("APPLIED");
        assertThat(b.get("status").asString()).isEqualTo("APPLIED");
        assertThat(b.get("discardedFields")).extracting(JsonNode::asString).containsExactly("params");

        UserExerciseSetting stored = exerciseSettings.findByIdAndOwnerId(id, user.ownerId()).orElseThrow();
        assertThat(stored.getTrackingType()).isEqualTo(TrackingType.INTERVAL);
        assertThat(stored.getParams()).isEqualTo("{\"intervalRest\":30,\"intervalWork\":30}");
        assertThat(stored.getSetCount()).isEqualTo(4);
        assertThat(stored.getSource()).isEqualTo(SettingSource.WORKOUT);

        // Geräteeinstellungen: die Liste als Ganzes
        UUID equipmentId = ExerciseSettingIds.equipmentSetting(user.ownerId(), BENCH, null);
        pushOne(user, op(EquipmentSettingSyncHandler.ENTITY, equipmentId, "CREATE", Map.of("exerciseId", BENCH, "entries", List.of(Map.of("name", " Sitz ", "value", "5"))), t0));
        JsonNode newer = pushOne(user, op(EquipmentSettingSyncHandler.ENTITY, equipmentId, "UPDATE", Map.of("entries", List.of(Map.of("name", "Sitz", "value", "4"), Map.of("name", "Polster", "value", "2"))), t0.plusSeconds(5)));
        assertThat(newer.get("server").get("entries").get(1).get("value").asString()).isEqualTo("2");
        UserEquipmentSetting equipment = equipmentSettings.findByIdAndOwnerId(equipmentId, user.ownerId()).orElseThrow();
        assertThat(equipment.getEntries()).isEqualTo("[{\"name\":\"Sitz\",\"value\":\"4\"},{\"name\":\"Polster\",\"value\":\"2\"}]");
        assertThat(equipment.getGymId()).isNull();

        // Zurücksetzen leert die Felder
        Map<String, Object> reset = new LinkedHashMap<>();
        reset.put("trackingType", null);
        reset.put("params", null);
        reset.put("setCount", null);
        pushOne(user, op(ExerciseSettingSyncHandler.ENTITY, id, "UPDATE", reset, Instant.now()));
        stored = exerciseSettings.findByIdAndOwnerId(id, user.ownerId()).orElseThrow();
        assertThat(stored.getTrackingType()).isNull();
        assertThat(stored.getParams()).isNull();
    }

    @Test
    void foreignWrongAndInvalidSettingsAreRejected() throws Exception {
        TestUser owner = newUser();
        TestUser other = newUser();
        UUID id = ExerciseSettingIds.exerciseSetting(owner.ownerId(), ROWER);
        pushOne(owner, op(ExerciseSettingSyncHandler.ENTITY, id, "CREATE", Map.of("exerciseId", ROWER, "setCount", 3), Instant.now()));

        // Fremde Person: 404, auch beim Anlegen unter der fremden ID
        assertThat(pushOne(other, op(ExerciseSettingSyncHandler.ENTITY, id, "UPDATE", Map.of("setCount", 5), Instant.now())).get("errorKey").asString()).isEqualTo("error.notFound");
        assertThat(pushOne(other, op(ExerciseSettingSyncHandler.ENTITY, id, "CREATE", Map.of("exerciseId", ROWER), Instant.now())).get("errorKey").asString()).isEqualTo("error.notFound");
        // Nicht abgeleitete ID
        assertThat(pushOne(owner, op(ExerciseSettingSyncHandler.ENTITY, UUID.randomUUID(), "CREATE", Map.of("exerciseId", BENCH), Instant.now())).get("errorKey").asString()).isEqualTo("error.notFound");
        // Unbekannte bzw. fremde eigene Übung
        UUID foreignExercise = saveOwnExercise(other.ownerId());
        assertThat(pushOne(owner, op(ExerciseSettingSyncHandler.ENTITY, ExerciseSettingIds.exerciseSetting(owner.ownerId(), foreignExercise), "CREATE", Map.of("exerciseId", foreignExercise), Instant.now())).get("errorKey").asString()).isEqualTo("error.settings.exerciseUnavailable");
        // Ungültige Werte, andere Übung, Gym vor #80, Löschen
        for (Map<String, Object> patch : List.<Map<String, Object>>of(
            Map.of("setCount", 0),
            Map.of("restSeconds", 4000),
            Map.of("trackingType", "yoga"),
            Map.of("params", Map.of("nested", Map.of())),
            Map.of("source", "telepathy"),
            Map.of("exerciseId", BENCH)
        )) {
            assertThat(pushOne(owner, op(ExerciseSettingSyncHandler.ENTITY, id, "UPDATE", patch, Instant.now())).get("errorKey").asString()).as(patch.toString()).isEqualTo("error.validation");
        }
        UUID equipmentId = ExerciseSettingIds.equipmentSetting(owner.ownerId(), ROWER, null);
        for (Map<String, Object> patch : List.<Map<String, Object>>of(
            Map.of("exerciseId", ROWER, "gymId", UUID.randomUUID()),
            Map.of("exerciseId", ROWER, "entries", List.of(Map.of("name", "", "value", "1"))),
            Map.of("exerciseId", ROWER, "entries", List.of(Map.of("name", "Sitz", "value", "1"), Map.of("name", "sitz", "value", "2"))),
            Map.of("exerciseId", ROWER, "entries", List.of(Map.of("name", "x".repeat(41), "value", "1")))
        )) {
            assertThat(pushOne(owner, op(EquipmentSettingSyncHandler.ENTITY, equipmentId, "CREATE", patch, Instant.now())).get("errorKey").asString()).as(patch.toString()).isEqualTo("error.validation");
        }
        assertThat(pushOne(owner, op(ExerciseSettingSyncHandler.ENTITY, id, "DELETE", null, Instant.now())).get("status").asString()).isEqualTo("REJECTED");
        assertThat(exerciseSettings.findByIdAndOwnerId(id, owner.ownerId()).orElseThrow().getSetCount()).isEqualTo(3);
    }

    @Test
    void settingsFollowMergedExercisesAndVanishWithDeletedOwnExercises() throws Exception {
        TestUser user = newUser();
        UUID from = saveOwnExercise(user.ownerId());
        UUID to = saveOwnExercise(user.ownerId());
        UUID deleted = saveOwnExercise(user.ownerId());
        pushOne(user, op(ExerciseSettingSyncHandler.ENTITY, ExerciseSettingIds.exerciseSetting(user.ownerId(), from), "CREATE", Map.of("exerciseId", from, "setCount", 5), Instant.now()));
        pushOne(user, op(EquipmentSettingSyncHandler.ENTITY, ExerciseSettingIds.equipmentSetting(user.ownerId(), from, null), "CREATE", Map.of("exerciseId", from, "entries", List.of(Map.of("name", "Sitz", "value", "5"))), Instant.now()));
        pushOne(user, op(EquipmentSettingSyncHandler.ENTITY, ExerciseSettingIds.equipmentSetting(user.ownerId(), deleted, null), "CREATE", Map.of("exerciseId", deleted, "entries", List.of(Map.of("name", "Griff", "value", "breit"))), Instant.now()));

        // Wie in der Administration: Umhängen in einer Transaktion
        long reassigned = tx.execute(tx -> participants.stream().filter(p -> p.getClass().getSimpleName().startsWith("ExerciseSettingUsage")).mapToLong(p -> p.reassign(from, to)).sum());
        assertThat(reassigned).isEqualTo(2);
        assertThat(exerciseSettings.findAllByOwnerIdAndExerciseId(user.ownerId(), from)).isEmpty();
        UserExerciseSetting moved = exerciseSettings.findAllByOwnerIdAndExerciseId(user.ownerId(), to).getFirst();
        assertThat(moved.getId()).isEqualTo(ExerciseSettingIds.exerciseSetting(user.ownerId(), to));
        assertThat(moved.getSetCount()).isEqualTo(5);
        assertThat(equipmentSettings.findAllByOwnerIdAndExerciseId(user.ownerId(), to)).hasSize(1);
        assertThat(changeKinds(user.ownerId(), ExerciseSettingSyncHandler.ENTITY)).contains("DELETED", "CREATED");

        // Löschen einer eigenen Übung: Die Einstellungen verhindern es nicht und verschwinden mit ihr
        JsonNode delete = pushOne(user, op("exercise", deleted, "DELETE", null, Instant.now()));
        assertThat(delete.get("status").asString()).isEqualTo("APPLIED");
        assertThat(equipmentSettings.findAllByOwnerIdAndExerciseId(user.ownerId(), deleted)).isEmpty();
    }

    @Test
    void exportImportAndDeletionCoverBothKinds() throws Exception {
        TestUser source = newUser();
        TestUser target = newUser();
        pushOne(source, op(ExerciseSettingSyncHandler.ENTITY, ExerciseSettingIds.exerciseSetting(source.ownerId(), ROWER), "CREATE", Map.of("exerciseId", ROWER, "trackingType", "interval", "params", Map.of("intervalWork", 30)), Instant.now()));
        pushOne(source, op(EquipmentSettingSyncHandler.ENTITY, ExerciseSettingIds.equipmentSetting(source.ownerId(), BENCH, null), "CREATE", Map.of("exerciseId", BENCH, "entries", List.of(Map.of("name", "Sitz", "value", "5"))), Instant.now()));
        UserDataDocument export = registry.export(source.ownerId());

        assertThat(section(registry.importData(target.ownerId(), export, ImportMode.PREVIEW))).isEqualTo(new ImportResult("exerciseSettings", 2, 0, 0));
        registry.importData(target.ownerId(), export, ImportMode.APPLY);
        UserExerciseSetting imported = exerciseSettings.findAllByOwnerIdAndExerciseId(target.ownerId(), ROWER).getFirst();
        assertThat(imported.getId()).isEqualTo(ExerciseSettingIds.exerciseSetting(target.ownerId(), ROWER));
        assertThat(imported.getParams()).isEqualTo("{\"intervalWork\":30}");
        assertThat(section(registry.importData(target.ownerId(), export, ImportMode.APPLY))).isEqualTo(new ImportResult("exerciseSettings", 0, 2, 0));

        assertThat(registry.count(source.ownerId())).containsEntry("exerciseSettings", 2L);
        registry.deleteAll(source.ownerId());
        assertThat(exerciseSettings.countByOwnerId(source.ownerId())).isZero();
        assertThat(equipmentSettings.countByOwnerId(source.ownerId())).isZero();
    }

    private static ImportResult section(List<ImportResult> results) {
        return results.stream().filter(result -> result.section().equals("exerciseSettings")).findFirst().orElseThrow();
    }

    private List<String> changeKinds(UUID owner, String entity) {
        return jdbc.queryForList("select kind from sync_change where owner_id = ? and entity = ?", String.class, owner, entity);
    }

    private UUID saveOwnExercise(UUID owner) {
        UUID id = TestIds.id();
        Exercise exercise = Exercise.member(id, owner);
        exercise.changeNameDe("Eigene " + id);
        exercise.changeNameEn("Own " + id);
        exercise.changeCategory(Category.PULL);
        exercise.changeMovementPattern(MovementPattern.HORIZONTAL_PRESS);
        exercise.changeEquipment(Equipment.BARBELL);
        exercise.changeMuscleGroups(List.of(MuscleGroup.CHEST));
        exercise.changeDefaultTrackingType(TrackingType.REPS_WEIGHT);
        exercise.changeTrackingTypes(List.of(TrackingType.REPS_WEIGHT));
        exercises.saveAndFlush(exercise);
        return id;
    }

    private static Map<String, Object> op(String entity, UUID id, String type, Map<String, Object> patch, Instant clientTs) {
        Map<String, Object> op = new LinkedHashMap<>();
        op.put("idempotencyKey", UUID.randomUUID());
        op.put("entity", entity);
        op.put("id", id);
        op.put("op", type);
        if (patch != null) {
            op.put("patch", patch);
        }
        op.put("clientTs", clientTs);
        return op;
    }

    private JsonNode pushOne(TestUser user, Map<String, Object> operation) throws Exception {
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
