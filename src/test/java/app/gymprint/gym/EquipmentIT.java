package app.gymprint.gym;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.account.data.UserDataRegistry;
import app.gymprint.exercise.domain.Exercise;
import app.gymprint.exercise.service.ExerciseAdminService;
import app.gymprint.gym.domain.EquipmentType;
import app.gymprint.gym.domain.Provider;
import app.gymprint.gym.repository.ProviderRepository;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import java.time.Instant;
import java.util.ArrayList;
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

/**
 * Akzeptanzkriterien aus #83: Geräte und Mitglieder-Gerätekatalog. Jeder Test legt eigene Gyms und Geräte mit eigenen
 * Namen an, damit sich die Tests (ohne Zurückrollen) nicht gegenseitig in der Suche sehen.
 */
class EquipmentIT extends AbstractRepositoryIT {

    private static final UUID ROW = Exercise.libraryId("ex-row");
    private static final UUID ADDUCTOR = Exercise.libraryId("ex-adductor");

    @Autowired
    private JsonMapper json;

    @Autowired
    private JdbcTemplate jdbc;

    @Autowired
    private ProviderRepository providers;

    @Autowired
    private UserDataRegistry registry;

    @Autowired
    private ExerciseAdminService exerciseAdmin;

    @Test
    void aNewDeviceIsFoundByEveryoneAndAdoptedIntoAnotherGymWithAllItsData() throws Exception {
        TestUser first = newUser();
        TestUser second = newUser();
        String token = token();
        UUID gymA = gym(first, "Studio A " + token);
        UUID gymB = gym(second, "Studio B " + token);

        Map<String, Object> body = new LinkedHashMap<>();
        body.put("name", "Rudermaschine " + token);
        body.put("typeId", "eq-cable");
        body.put("manufacturerText", "Gym80");
        body.put("modelText", "Pure Kraft " + token);
        body.put("weightKind", "stack");
        body.put("weightMin", 5);
        body.put("weightMax", 100);
        body.put("weightStep", 2.5);
        body.put("adjustments", List.of(Map.of("name", "Sitzhöhe", "steps", "1–8")));
        body.put("exerciseIds", List.of(ROW));
        JsonNode created = createModel(first, body);
        UUID model = id(created.get("model"));
        assertThat(created.get("model").get("origin").asString()).isEqualTo("member");
        assertThat(created.get("model").get("reviewStatus").asString()).isEqualTo("unreviewed");
        assertThat(created.get("model").has("createdBy")).isFalse();
        assertThat(created.get("proposedExerciseIds").size()).isZero();
        adopt(first, gymA, model, Map.of("quantity", 2, "area", "Kabelzone"));

        // Andere Schreibweise, Hersteller- oder Modelltext: für alle zu finden
        JsonNode hits = searchModels(second, "q=rudermaschiene+" + token).get("items");
        assertThat(ids(hits)).containsExactly(model);
        assertThat(ids(searchModels(second, "q=pure+kraft+" + token).get("items"))).containsExactly(model);
        assertThat(hits.get(0).get("gymCount").asInt()).isOne();
        assertThat(hits.get(0).get("exerciseCount").asInt()).isOne();
        assertThat(hits.get(0).get("weightStep").decimalValue()).isEqualByComparingTo("2.5");
        assertThat(ids(searchModels(second, "q=rudermaschine+" + token + "&type=eq-machine").get("items"))).isEmpty();

        // Übernehmen ohne erneute Eingabe: alle Angaben und Übungen kommen aus dem Datensatz
        JsonNode adopted = adopt(second, gymB, model, Map.of());
        assertThat(adopted.get("name").asString()).isEqualTo("Rudermaschine " + token);
        assertThat(adopted.get("typeId").asString()).isEqualTo("eq-cable");
        assertThat(adopted.get("exerciseIds").get(0).asString()).isEqualTo(ROW.toString());
        assertThat(adopted.get("adjustments").get(0).get("name").asString()).isEqualTo("Sitzhöhe");
        assertThat(adopted.get("weightMax").decimalValue()).isEqualByComparingTo("100");
        assertThat(adopted.get("quantity").asInt()).isOne();
        assertThat(adopted.get("unverified").asBoolean()).as("Übernehmen gilt als Bestätigung").isFalse();
        assertThat(adopted.get("status").asString()).isEqualTo("available");

        JsonNode list = equipment(second, gymB);
        assertThat(list.get("areas").get(0).get("area").isNull()).isTrue();
        assertThat(ids(list.get("areas").get(0).get("items"))).containsExactly(id(adopted));
        assertThat(searchModels(second, "q=rudermaschine+" + token).get("items").get(0).get("gymCount").asInt()).isEqualTo(2);

        // Detail und Arten
        perform(second, get("/api/equipment-models/" + model), null).andExpect(status().isOk()).andExpect(jsonPath("$.name").value("Rudermaschine " + token));
        JsonNode types = read(perform(second, get("/api/equipment-types"), null).andExpect(status().isOk()));
        assertThat(types.size()).isEqualTo(EquipmentType.values().length);
        assertThat(types.get(0).get("id").asString()).isEqualTo("eq-free-weight");
        assertThat(types.get(0).get("nameDe").asString()).isEqualTo("Freigewicht");
        assertThat(texts(types.get(0).get("libraryEquipment"))).contains("dumbbell", "barbell");
    }

    @Test
    void theSearchShowsDevicesFromGymsOfTheSameProviderFirst() throws Exception {
        TestUser user = newUser();
        String token = token();
        UUID provider = provider("Kette " + token);
        UUID chainGym = gym(user, "Kette Nord " + token, provider);
        UUID otherChainGym = gym(user, "Kette Süd " + token, provider);
        UUID elsewhere1 = gym(user, "Anderswo Eins " + token);
        UUID elsewhere2 = gym(user, "Anderswo Zwei " + token);

        UUID popular = id(createModel(user, model("Beinpresse Classic " + token, "eq-machine")).get("model"));
        UUID chain = id(createModel(user, model("Beinpresse Kette " + token, "eq-machine")).get("model"));
        adopt(user, elsewhere1, popular, Map.of());
        adopt(user, elsewhere2, popular, Map.of());
        adopt(user, otherChainGym, chain, Map.of());

        assertThat(ids(searchModels(user, "q=beinpresse+" + token).get("items"))).containsExactly(popular, chain);
        JsonNode ranked = searchModels(user, "q=beinpresse+" + token + "&gymId=" + chainGym).get("items");
        assertThat(ids(ranked)).containsExactly(chain, popular);
        assertThat(ranked.get(0).get("sameProvider").asBoolean()).isTrue();
    }

    @Test
    void aDeviceWithoutExercisesIsSavedAndMarkedAsMissingExercises() throws Exception {
        TestUser user = newUser();
        String token = token();
        JsonNode created = createModel(user, model("Hantelbank " + token, "eq-free-weight"));
        assertThat(created.get("model").get("exercisesMissing").asBoolean()).isTrue();
        assertThat(created.get("model").get("exerciseCount").asInt()).isZero();

        // Pflichtangaben und Werte
        perform(user, post("/api/equipment-models"), Map.of("name", "Ohne Art " + token)).andExpect(status().isBadRequest());
        perform(user, post("/api/equipment-models"), Map.of("name", "X " + token, "typeId", "eq-unknown")).andExpect(status().isBadRequest());
        perform(user, post("/api/equipment-models"), Map.of("name", "X " + token, "typeId", "eq-other", "weightMin", 50, "weightMax", 10)).andExpect(status().isBadRequest());
        perform(user, post("/api/equipment-models"), Map.of("name", "X " + token, "typeId", "eq-other", "exerciseIds", List.of(UUID.randomUUID())))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.errorKey").value("error.equipment.exerciseUnavailable"));

        // Ergänzen um eine Übung: danach nicht mehr „Übungen fehlen“, Eintrag im Verlauf
        UUID model = id(created.get("model"));
        JsonNode supplemented = read(perform(user, post("/api/equipment-models/" + model + "/exercises"), Map.of("exerciseIds", List.of(ROW))).andExpect(status().isOk()));
        assertThat(supplemented.get("model").get("exercisesMissing").asBoolean()).isFalse();
        assertThat(jdbc.queryForObject("select count(*) from gym_change_log where equipment_model_id = ? and kind = 'equipment-model-exercises-added'", Long.class, model)).isOne();
    }

    @Test
    void anOwnExerciseAssignedToADeviceIsProposedForEveryone() throws Exception {
        TestUser user = newUser();
        String token = token();
        UUID own = UUID.randomUUID();
        Map<String, Object> exercise = new LinkedHashMap<>();
        exercise.put("nameDe", "Kabelzug Spezial " + token);
        exercise.put("nameEn", "Cable special " + token);
        exercise.put("category", "pull");
        exercise.put("movementPattern", "horizontal_pull");
        exercise.put("equipment", "cable");
        exercise.put("muscleGroups", List.of("upper_back"));
        exercise.put("difficulty", "intermediate");
        exercise.put("defaultTrackingType", "reps_weight");
        exercise.put("trackingTypes", List.of("reps_weight"));
        exercise.put("unilateral", false);
        assertThat(push(user, op("exercise", own, "CREATE", exercise)).get("status").asString()).isEqualTo("APPLIED");
        assertThat(jdbc.queryForObject("select visibility from exercise where id = ?", String.class, own)).isEqualTo("private");

        Map<String, Object> body = model("Kabelturm " + token, "eq-cable");
        body.put("exerciseIds", List.of(own, ADDUCTOR));
        JsonNode created = createModel(user, body);
        assertThat(texts(created.get("proposedExerciseIds"))).containsExactly(own.toString());

        Map<String, Object> row = jdbc.queryForMap("select visibility, review_status, proposed_at from exercise where id = ?", own);
        assertThat(row.get("visibility")).isEqualTo("public");
        assertThat(row.get("review_status")).isEqualTo("unreviewed");
        assertThat(row.get("proposed_at")).isNotNull();
        // Für alle auffindbar: eine andere Person darf in einem Gerät auf die Übung verweisen
        TestUser other = newUser();
        JsonNode otherModel = createModel(other, with(model("Anderer Kabelturm " + token, "eq-cable"), "exerciseIds", List.of(own)));
        assertThat(otherModel.get("proposedExerciseIds").size()).isZero();
        // Prüfliste der Administration (#57): öffentliche, ungeprüfte Vorschläge
        assertThat(
            jdbc.queryForObject("select count(*) from exercise where id = ? and visibility = 'public' and review_status = 'unreviewed' and owner_id is not null", Long.class, own)
        ).isOne();
    }

    @Test
    void aRejectedOwnExerciseAtADeviceDoesNotBlockTheAccountDeletion() throws Exception {
        TestUser user = newUser();
        TestUser admin = newUser();
        String token = token();
        UUID own = UUID.randomUUID();
        Map<String, Object> exercise = new LinkedHashMap<>();
        exercise.put("nameDe", "Abgelehnt Spezial " + token);
        exercise.put("nameEn", "Rejected special " + token);
        exercise.put("category", "pull");
        exercise.put("movementPattern", "horizontal_pull");
        exercise.put("equipment", "cable");
        exercise.put("muscleGroups", List.of("upper_back"));
        exercise.put("difficulty", "intermediate");
        exercise.put("defaultTrackingType", "reps_weight");
        exercise.put("trackingTypes", List.of("reps_weight"));
        exercise.put("unilateral", false);
        assertThat(push(user, op("exercise", own, "CREATE", exercise)).get("status").asString()).isEqualTo("APPLIED");
        UUID gym = gym(user, "Ablehnung " + token);
        UUID model = id(createModel(user, with(model("Kabelstation " + token, "eq-cable"), "exerciseIds", List.of(own, ADDUCTOR))).get("model"));
        UUID item = id(adopt(user, gym, model, Map.of()));
        long itemVersion = jdbc.queryForObject("select version from gym_equipment where id = ?", Long.class, item);

        // Die Administration lehnt den Vorschlag ab: für die Person wieder privat, am Datensatz steht er noch
        long version = jdbc.queryForObject("select version from exercise where id = ?", Long.class, own);
        tx.executeWithoutResult(status -> exerciseAdmin.reject(admin.ownerId(), own, version));
        assertThat(jdbc.queryForObject("select visibility from exercise where id = ?", String.class, own)).isEqualTo("private");

        tx.executeWithoutResult(status -> registry.deleteAll(user.ownerId()));
        assertThat(jdbc.queryForObject("select count(*) from exercise where id = ?", Long.class, own)).isZero();
        assertThat(jdbc.queryForList("select exercise_id from equipment_model_exercise where equipment_model_id = ?", UUID.class, model)).containsExactly(ADDUCTOR);
        // Gym-Geräte des Datensatzes melden den neuen Stand, der Verlauf nennt die weggefallene Übung ohne Person
        assertThat(jdbc.queryForObject("select version from gym_equipment where id = ?", Long.class, item)).isGreaterThan(itemVersion);
        assertThat(
            jdbc.queryForObject("select count(*) from sync_change where scope = ? and entity = 'gym-equipment' and entity_id = ? and version > ?", Long.class, "gym:" + gym, item, itemVersion)
        ).isOne();
        assertThat(
            jdbc.queryForObject(
                "select count(*) from gym_change_log where equipment_model_id = ? and kind = 'equipment-model-exercises-removed' and changed_by is null",
                Long.class,
                model
            )
        ).isOne();
    }

    @Test
    void customValuesOfAGymDeviceSurviveChangesToTheSharedRecordAndOthersFollow() throws Exception {
        TestUser user = newUser();
        TestUser other = newUser();
        String token = token();
        UUID gymA = gym(user, "Werte A " + token);
        UUID gymB = gym(user, "Werte B " + token);
        Map<String, Object> body = model("Kurzhanteln " + token, "eq-free-weight");
        body.put("weightKind", "set");
        body.put("weightMin", 2);
        body.put("weightMax", 40);
        body.put("weightStep", 2);
        UUID model = id(createModel(user, body).get("model"));
        UUID custom = id(adopt(user, gymA, model, Map.of("weightMax", 30)));
        UUID plain = id(adopt(user, gymB, model, Map.of()));

        JsonNode changed = read(perform(other, patch("/api/equipment-models/" + model), Map.of("weightMax", 50, "weightMin", 1)).andExpect(status().isOk()));
        assertThat(changed.get("model").get("weightMax").decimalValue()).isEqualByComparingTo("50");

        JsonNode customItem = item(equipment(user, gymA), custom);
        assertThat(customItem.get("weightMax").decimalValue()).as("abweichend bleibt").isEqualByComparingTo("30");
        assertThat(customItem.get("weightMaxCustom").asBoolean()).isTrue();
        assertThat(customItem.get("weightMin").decimalValue()).as("nicht abweichend folgt").isEqualByComparingTo("1");
        JsonNode plainItem = item(equipment(user, gymB), plain);
        assertThat(plainItem.get("weightMax").decimalValue()).isEqualByComparingTo("50");
        assertThat(plainItem.get("weightMaxCustom").asBoolean()).isFalse();

        // Wieder wie der Datensatz: Wert null
        Map<String, Object> reset = new LinkedHashMap<>();
        reset.put("weightMax", null);
        JsonNode back = read(perform(user, patch("/api/gym-equipment/" + custom), reset).andExpect(status().isOk()));
        assertThat(back.get("weightMax").decimalValue()).isEqualByComparingTo("50");
        assertThat(back.get("weightMaxCustom").asBoolean()).isFalse();
    }

    @Test
    void everyChangeWritesTheHistoryWithOldAndNewValues() throws Exception {
        TestUser user = newUser();
        TestUser other = newUser();
        String token = token();
        UUID gym = gym(user, "Verlauf " + token);
        assertThat(jdbc.queryForObject("select count(*) from gym_change_log where gym_id = ? and kind = 'gym-created'", Long.class, gym)).isOne();
        UUID model = id(createModel(user, model("Latzug " + token, "eq-cable")).get("model"));
        UUID item = id(adopt(user, gym, model, Map.of("quantity", 1)));
        perform(other, patch("/api/gym-equipment/" + item), Map.of("quantity", 3, "area", "Kabel")).andExpect(status().isOk());
        perform(other, patch("/api/equipment-models/" + model), Map.of("manufacturerText", "Technogym")).andExpect(status().isOk());

        List<Map<String, Object>> log = jdbc.queryForList(
            "select kind, cast(old_value as text) as old_value, cast(new_value as text) as new_value, changed_by from gym_change_log where gym_equipment_id = ? or (equipment_model_id = ? and gym_equipment_id is null) order by changed_at, kind",
            item,
            model
        );
        assertThat(log).extracting(row -> row.get("kind")).containsExactly("equipment-model-created", "equipment-added", "equipment-changed", "equipment-model-changed");
        Map<String, Object> change = log.get(2);
        assertThat(json.readTree((String) change.get("old_value")).get("quantity").asInt()).isOne();
        assertThat(json.readTree((String) change.get("new_value")).get("quantity").asInt()).isEqualTo(3);
        assertThat(json.readTree((String) change.get("new_value")).get("area").asString()).isEqualTo("Kabel");
        assertThat(change.get("changed_by")).isEqualTo(other.ownerId());
        assertThat(json.readTree((String) log.get(3).get("old_value")).get("manufacturerText").isNull()).isTrue();
        assertThat(json.readTree((String) log.get(3).get("new_value")).get("manufacturerText").asString()).isEqualTo("Technogym");

        // Kontolöschung: Verlauf und Datensatz bleiben, ohne Personenbezug
        tx.executeWithoutResult(status -> registry.deleteAll(other.ownerId()));
        assertThat(jdbc.queryForObject("select count(*) from gym_change_log where changed_by = ?", Long.class, other.ownerId())).isZero();
        assertThat(jdbc.queryForObject("select count(*) from gym_change_log where gym_equipment_id = ? and changed_by is null", Long.class, item)).isOne();
    }

    @Test
    void aBatchWithFiftyChangesNeedsOneCallAndAnswersEachEntry() throws Exception {
        TestUser user = newUser();
        String token = token();
        UUID gym = gym(user, "Sammel " + token);
        List<UUID> models = new ArrayList<>();
        for (int i = 0; i < 25; i++) {
            models.add(id(createModel(user, model("Gerät " + i + " " + token, "eq-machine")).get("model")));
        }
        List<Map<String, Object>> items = new ArrayList<>();
        List<UUID> ids = new ArrayList<>();
        for (UUID model : models) {
            UUID id = UUID.randomUUID();
            ids.add(id);
            items.add(Map.of("action", "adopt", "id", id, "modelId", model, "quantity", 2, "area", "Maschinen"));
        }
        for (UUID id : ids.subList(0, 24)) {
            items.add(Map.of("action", "update", "id", id, "quantity", 3));
        }
        items.add(Map.of("action", "update", "id", UUID.randomUUID(), "quantity", 3));
        assertThat(items).hasSize(50);

        JsonNode results = read(perform(user, post("/api/gyms/" + gym + "/equipment/batch"), Map.of("items", items)).andExpect(status().isOk())).get("results");
        assertThat(results.size()).isEqualTo(50);
        for (int i = 0; i < 49; i++) {
            assertThat(results.get(i).get("status").asString()).as("Eintrag %d", i).isEqualTo("applied");
        }
        assertThat(results.get(49).get("status").asString()).isEqualTo("failed");
        assertThat(results.get(49).get("errorKey").asString()).isEqualTo("error.notFound");
        JsonNode list = equipment(user, gym);
        assertThat(list.get("areas").get(0).get("area").asString()).isEqualTo("Maschinen");
        assertThat(list.get("areas").get(0).get("items").size()).isEqualTo(25);
        assertThat(item(list, ids.get(0)).get("quantity").asInt()).isEqualTo(3);
        assertThat(item(list, ids.get(24)).get("quantity").asInt()).isEqualTo(2);

        // Zu viele Einträge: abgewiesen
        List<Map<String, Object>> tooMany = new ArrayList<>();
        for (int i = 0; i < 101; i++) {
            tooMany.add(Map.of("action", "confirm", "id", ids.get(0)));
        }
        perform(user, post("/api/gyms/" + gym + "/equipment/batch"), Map.of("items", tooMany)).andExpect(status().isBadRequest());
    }

    @Test
    void aCopyTakesOverTheWholeInventoryAndEveryDeviceIsUnverified() throws Exception {
        TestUser user = newUser();
        TestUser other = newUser();
        String token = token();
        UUID source = gym(user, "Quelle " + token);
        UUID model1 = id(createModel(user, model("Kabelturm " + token, "eq-cable")).get("model"));
        UUID model2 = id(createModel(user, model("Laufband " + token, "eq-cardio")).get("model"));
        UUID model3 = id(createModel(user, model("Weg " + token, "eq-other")).get("model"));
        adopt(user, source, model1, Map.of("quantity", 4, "area", "Kabel", "weightMax", 80));
        adopt(user, source, model2, Map.of("quantity", 6, "area", "Cardio"));
        UUID gone = id(adopt(user, source, model3, Map.of()));
        jdbc.update("update gym_equipment set status = 'removed' where id = ?", gone);

        UUID target = gym(other, "Ziel " + token);
        JsonNode copy = read(perform(other, post("/api/gyms/" + target + "/copy-from/" + source), null).andExpect(status().isOk()));
        assertThat(copy.get("copied").asInt()).isEqualTo(2);
        JsonNode list = equipment(other, target);
        List<JsonNode> items = new ArrayList<>();
        list.get("areas").forEach(area -> area.get("items").forEach(items::add));
        assertThat(items).hasSize(2).allSatisfy(item -> assertThat(item.get("unverified").asBoolean()).isTrue());
        JsonNode cable = items.stream().filter(item -> item.get("modelId").asString().equals(model1.toString())).findFirst().orElseThrow();
        assertThat(cable.get("quantity").asInt()).isEqualTo(4);
        assertThat(cable.get("area").asString()).isEqualTo("Kabel");
        assertThat(cable.get("weightMax").decimalValue()).isEqualByComparingTo("80");
        assertThat(cable.get("weightMaxCustom").asBoolean()).isTrue();

        // Abhaken bestätigt; Entfernen eines ungeprüften Geräts wirkt sofort
        JsonNode confirmed = read(perform(other, post("/api/gym-equipment/" + id(cable) + "/confirm"), null).andExpect(status().isOk()));
        assertThat(confirmed.get("unverified").asBoolean()).isFalse();
        UUID treadmill = items.stream().filter(item -> !item.equals(cable)).map(EquipmentIT::id).findFirst().orElseThrow();
        JsonNode removed = read(perform(other, post("/api/gym-equipment/" + treadmill + "/remove"), null).andExpect(status().isOk()));
        assertThat(removed.get("effectiveStatus").asString()).isEqualTo("removed");

        // Nur in ein Gym ohne Geräte
        perform(other, post("/api/gyms/" + target + "/copy-from/" + source), null)
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.errorKey").value("error.equipment.gymNotEmpty"));
    }

    @Test
    void statusReportsCountForTheReporterAtOnceAndAvailableAgainForEveryone() throws Exception {
        TestUser reporter = newUser();
        TestUser other = newUser();
        String token = token();
        UUID gym = gym(reporter, "Meldung " + token);
        UUID model = id(createModel(reporter, model("Crosstrainer " + token, "eq-cardio")).get("model"));
        UUID item = id(adopt(other, gym, model, Map.of()));

        JsonNode reported = read(perform(reporter, post("/api/gym-equipment/" + item + "/status"), Map.of("status", "defective")).andExpect(status().isOk()));
        assertThat(reported.get("status").asString()).isEqualTo("defective");
        assertThat(reported.get("ownReport").asString()).isEqualTo("defective");
        assertThat(reported.get("effectiveStatus").asString()).isEqualTo("available");
        assertThat(item(equipment(other, gym), item).get("status").asString()).as("für andere erst nach E-18 (#87)").isEqualTo("available");

        // Entfernen eines bestätigten Geräts ist eine Meldung „nicht mehr da“; als zweite Person wirkt sie für alle (#87)
        JsonNode removal = read(perform(other, post("/api/gym-equipment/" + item + "/remove"), null).andExpect(status().isOk()));
        assertThat(removal.get("effectiveStatus").asString()).isEqualTo("removed");
        assertThat(removal.get("ownReport").isNull()).isTrue();

        // „Wieder verfügbar“ wirkt sofort für alle und schließt offene Meldungen
        JsonNode again = read(perform(other, post("/api/gym-equipment/" + item + "/status"), Map.of("status", "available")).andExpect(status().isOk()));
        assertThat(again.get("ownReport").isNull()).isTrue();
        assertThat(item(equipment(reporter, gym), item).get("status").asString()).isEqualTo("available");
        assertThat(jdbc.queryForObject("select count(*) from equipment_status_report where gym_equipment_id = ? and closed_at is null", Long.class, item)).isZero();
        perform(other, post("/api/gym-equipment/" + item + "/status"), Map.of("status", "kaputt")).andExpect(status().isBadRequest());
    }

    @Test
    void equipmentOfAGymOthersCannotReadIsNotFoundAndWritesNeedTheGuard() throws Exception {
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
        UUID model = id(createModel(owner, model("Rack " + token, "eq-free-weight")).get("model"));
        UUID item = id(adopt(owner, homegym, model, Map.of()));

        expectNotFoundForOtherUser(get("/api/gyms/" + homegym + "/equipment"));
        expectNotFoundForOtherUser(patch("/api/gym-equipment/" + item).contentType(MediaType.APPLICATION_JSON).content("{\"quantity\": 2}"));
        expectNotFoundForOtherUser(post("/api/gym-equipment/" + item + "/confirm"));
        expectNotFoundForOtherUser(post("/api/gyms/" + homegym + "/equipment").contentType(MediaType.APPLICATION_JSON).content("{\"modelId\": \"" + model + "\"}"));

        // Ausgeschlossene Personen ändern nichts
        TestUser banned = newUser();
        jdbc.update("insert into gym_contribution_ban (id, version, created_at, updated_at, owner_id) values (?, 0, now(), now(), ?)", UUID.randomUUID(), banned.ownerId());
        perform(banned, post("/api/equipment-models"), model("Gesperrt " + token, "eq-other"))
            .andExpect(status().isForbidden())
            .andExpect(jsonPath("$.errorKey").value("error.gym.banned"));
    }

    @Test
    void devicesTravelThroughTheQueueAndTheChangeFeedOfTheMirroredGym() throws Exception {
        TestUser user = newUser();
        TestUser member = newUser();
        String token = token();
        UUID gym = gym(user, "Spiegel " + token);
        // Die zweite Person spiegelt das Gym als festes Gym
        assertThat(push(member, op("gym-preference", member.ownerId(), "CREATE", Map.of("homeGymId", gym.toString()))).get("status").asString()).isEqualTo("APPLIED");
        long scopeSeq = read(perform(member, get("/api/sync/snapshot"), null).andExpect(status().isOk())).get("scopeSeq").asLong();

        // Offline erfasst und übernommen: Datensatz zuerst, dann Gerät
        UUID model = UUID.randomUUID();
        Map<String, Object> modelPatch = model("Butterfly " + token, "eq-machine");
        modelPatch.put("exerciseIds", List.of(ROW.toString()));
        JsonNode createdModel = push(user, op("equipment-model", model, "COMMUNITY", modelPatch));
        assertThat(createdModel.get("status").asString()).isEqualTo("APPLIED");
        assertThat(createdModel.get("server").get("name").asString()).isEqualTo("Butterfly " + token);
        UUID item = UUID.randomUUID();
        JsonNode adopted = push(user, op("gym-equipment", item, "COMMUNITY", Map.of("action", "adopt", "gymId", gym.toString(), "modelId", model.toString(), "quantity", 2)));
        assertThat(adopted.get("status").asString()).isEqualTo("APPLIED");
        assertThat(adopted.get("server").get("quantity").asInt()).isEqualTo(2);
        // Dieselbe Übernahme noch einmal mit neuem Schlüssel: nichts Neues
        assertThat(push(user, op("gym-equipment", item, "COMMUNITY", Map.of("action", "adopt", "gymId", gym.toString(), "modelId", model.toString()))).get("status").asString()).isEqualTo(
            "APPLIED"
        );
        assertThat(jdbc.queryForObject("select count(*) from gym_equipment where gym_id = ?", Long.class, gym)).isOne();

        JsonNode feed = read(perform(member, get("/api/sync/changes?since=0&scopeSince=" + scopeSeq), null).andExpect(status().isOk()));
        List<String> entities = new ArrayList<>();
        feed.get("scopeChanges").forEach(change -> entities.add(change.get("entity").asString()));
        assertThat(entities).contains("gym-equipment");
        JsonNode snapshot = read(perform(member, get("/api/sync/snapshot"), null).andExpect(status().isOk()));
        assertThat(snapshot.get("entities").get("gym-equipment").size()).isOne();
        assertThat(snapshot.get("entities").get("gym-equipment").get(0).get("exerciseIds").get(0).asString()).isEqualTo(ROW.toString());

        // Unbekannte Aktion und andere Operationsarten abgewiesen
        assertThat(push(user, op("gym-equipment", item, "COMMUNITY", Map.of("action", "explode"))).get("status").asString()).isNotEqualTo("APPLIED");
        assertThat(push(user, op("gym-equipment", item, "UPDATE", Map.of("quantity", 4))).get("status").asString()).isNotEqualTo("APPLIED");
    }

    // --- Hilfen ---

    private static String token() {
        StringBuilder token = new StringBuilder();
        for (int i = 0; i < 8; i++) {
            token.append((char) ('a' + ThreadLocalRandom.current().nextInt(26)));
        }
        return token.toString();
    }

    private static Map<String, Object> model(String name, String typeId) {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("name", name);
        body.put("typeId", typeId);
        return body;
    }

    private static Map<String, Object> with(Map<String, Object> body, String field, Object value) {
        body.put(field, value);
        return body;
    }

    private UUID gym(TestUser user, String name) throws Exception {
        return gym(user, name, null);
    }

    private UUID gym(TestUser user, String name, UUID providerId) throws Exception {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("name", name);
        body.put("city", name + " Stadt");
        body.put("country", "DE");
        body.put("providerId", providerId);
        body.put("createDespiteDuplicates", true);
        return id(read(perform(user, post("/api/gyms"), body).andExpect(status().isCreated())));
    }

    private UUID provider(String name) {
        UUID id = UUID.randomUUID();
        tx.executeWithoutResult(status -> providers.saveAndFlush(new Provider(id, name)));
        return id;
    }

    private JsonNode createModel(TestUser user, Map<String, Object> body) throws Exception {
        return read(perform(user, post("/api/equipment-models"), body).andExpect(status().isCreated()));
    }

    private JsonNode adopt(TestUser user, UUID gymId, UUID modelId, Map<String, Object> values) throws Exception {
        Map<String, Object> body = new LinkedHashMap<>(values);
        body.put("modelId", modelId);
        return read(perform(user, post("/api/gyms/" + gymId + "/equipment"), body).andExpect(status().isCreated()));
    }

    private JsonNode equipment(TestUser user, UUID gymId) throws Exception {
        return read(perform(user, get("/api/gyms/" + gymId + "/equipment"), null).andExpect(status().isOk()));
    }

    private JsonNode searchModels(TestUser user, String query) throws Exception {
        return read(perform(user, get("/api/equipment-models?" + query), null).andExpect(status().isOk()));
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
        return UUID.fromString(node.get("id").asString());
    }

    private static List<UUID> ids(JsonNode items) {
        List<UUID> ids = new ArrayList<>();
        items.forEach(item -> ids.add(id(item)));
        return ids;
    }

    private static List<String> texts(JsonNode array) {
        List<String> texts = new ArrayList<>();
        array.forEach(item -> texts.add(item.asString()));
        return texts;
    }
}
