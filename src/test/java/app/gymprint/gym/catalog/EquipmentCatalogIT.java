package app.gymprint.gym.catalog;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.oidcLogin;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.exercise.domain.Exercise;
import app.gymprint.gym.service.GymExecutability;
import app.gymprint.security.AuthoritiesConstants;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ThreadLocalRandom;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;
import org.springframework.test.web.servlet.request.RequestPostProcessor;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.node.ObjectNode;

/**
 * Akzeptanzkriterien aus #132: Gerätetypen und Zuordnung aus den Dateien, Ausführbarkeit über den Typ ohne Verlust,
 * Vorschläge für Datensätze der Mitglieder, Pflege mit Wirkung und Import mit Vorschau (ADR 0104).
 */
class EquipmentCatalogIT extends AbstractRepositoryIT {

    private static final UUID LEG_PRESS = Exercise.libraryId("ex-leg-presses-wide");
    private static final UUID LEG_PRESS_NARROW = Exercise.libraryId("ex-leg-presses-narrow");
    private static final UUID LEG_PRESS_CALF = Exercise.libraryId("ex-leg-press-calf-raise");
    private static final UUID BENCH = Exercise.libraryId("ex-bench-press");
    private static final String LEG_PRESS_45 = "eq-leg-press-45";

    private final Set<String> admins = ConcurrentHashMap.newKeySet();

    @Autowired
    private JsonMapper json;

    @Autowired
    private JdbcTemplate jdbc;

    @Autowired
    private GymExecutability executability;

    @Test
    void theStartSetIsImportedAndMirroredWithAnETag() throws Exception {
        TestUser user = newUser();
        long types = jdbc.queryForObject("select count(*) from device_type where active", Long.class);
        assertThat(types).isEqualTo(json.readTree(Files.readString(Path.of("docs/daten/geraetetypen.json"))).get("deviceTypes").size());
        assertThat(jdbc.queryForObject("select count(*) from manufacturer where source = 'manuell'", Long.class)).isGreaterThanOrEqualTo(20);
        assertThat(jdbc.queryForObject("select count(*) from device_type_exercise where role = 'required'", Long.class)).isGreaterThan(1000);
        // Jeder Typ gehört zu einer Art des MVP
        assertThat(jdbc.queryForObject("select count(*) from device_type t where not exists (select 1 from equipment_type k where k.id = t.kind_id)", Long.class)).isZero();

        ResultActions first = perform(user, get("/api/equipment-catalog"), null).andExpect(status().isOk());
        String etag = first.andReturn().getResponse().getHeader(HttpHeaders.ETAG);
        assertThat(etag).startsWith("\"catalog-");
        JsonNode catalog = read(first);
        assertThat(catalog.get("deviceTypes").size()).isEqualTo((int) types);
        assertThat(ids(catalog.get("required").get(LEG_PRESS_45))).contains(LEG_PRESS, LEG_PRESS_NARROW);
        perform(user, get("/api/equipment-catalog").header(HttpHeaders.IF_NONE_MATCH, etag), null).andExpect(status().isNotModified());

        // Nur für die Administration
        perform(user, get("/api/admin/equipment-catalog/device-types"), null).andExpect(status().isForbidden());
    }

    @Test
    void anApprovedTypeAddsItsExercisesWithoutLosingTheModelsOwn() throws Exception {
        TestUser member = newUser();
        TestUser admin = admin(newUser());
        String token = token();
        UUID gym = gym(member, "Typstudio " + token);
        // Bestehender Datensatz aus dem MVP: nur die eigene Übung, kein feiner Typ
        UUID model = id(createModel(member, model("Beinpresse " + token, "eq-machine", List.of(LEG_PRESS_CALF))).get("model"));
        adopt(member, gym, model);
        executability.recalculate(gym, true);
        assertThat(executable(member, gym)).contains(LEG_PRESS_CALF).doesNotContain(LEG_PRESS, LEG_PRESS_NARROW);

        // Vorschlagslauf: der Name passt zum Typ „45°-Beinpresse“; bis zur Freigabe gilt die grobe Art
        JsonNode suggestion = suggestionFor(admin, model);
        assertThat(suggestion.get("kind").asString()).isEqualTo("unknown-type");
        assertThat(suggestion.get("suggestedDeviceTypeId").asString()).isEqualTo(LEG_PRESS_45);
        assertThat(jdbc.queryForObject("select device_type_id from equipment_model where id = ?", String.class, model)).isNull();

        perform(admin, post("/api/admin/equipment-catalog/suggestions/" + id(suggestion) + "/approve"), Map.of()).andExpect(status().isOk());
        assertThat(jdbc.queryForObject("select device_type_id from equipment_model where id = ?", String.class, model)).isEqualTo(LEG_PRESS_45);
        assertThat(jdbc.queryForObject("select due_at is not null from gym_executability where gym_id = ?", Boolean.class, gym)).isTrue();
        executability.recalculate(gym, false);
        assertThat(executable(member, gym)).contains(LEG_PRESS_CALF, LEG_PRESS, LEG_PRESS_NARROW);

        // Ein zweiter Lauf schlägt für den Datensatz nichts mehr vor; ein erledigter Vorschlag ist weg
        perform(admin, post("/api/admin/equipment-catalog/suggestions/run"), null).andExpect(status().isOk());
        perform(admin, post("/api/admin/equipment-catalog/suggestions/" + id(suggestion) + "/approve"), Map.of()).andExpect(status().isNotFound());
        assertThat(jdbc.queryForObject("select count(*) from catalog_review_item where equipment_model_id = ? and status = 'open'", Long.class, model)).isZero();

        // Ein deaktivierter Typ macht nichts mehr ausführbar
        JsonNode type = read(perform(admin, get("/api/admin/equipment-catalog/device-types/" + LEG_PRESS_45), null).andExpect(status().isOk())).get("type");
        ObjectNode change = typeRequest(type.get("type"), type.get("version").asLong());
        change.put("active", false);
        perform(admin, put("/api/admin/equipment-catalog/device-types/" + LEG_PRESS_45), change).andExpect(status().isOk());
        executability.recalculate(gym, false);
        assertThat(executable(member, gym)).contains(LEG_PRESS_CALF).doesNotContain(LEG_PRESS);
        change.put("active", true);
        change.put("version", type.get("version").asLong() + 1);
        perform(admin, put("/api/admin/equipment-catalog/device-types/" + LEG_PRESS_45), change).andExpect(status().isOk());
        executability.recalculate(gym, false);
        assertThat(executable(member, gym)).contains(LEG_PRESS);
    }

    @Test
    void anAssignmentShowsItsImpactFirstAndSurvivesTheFileImport() throws Exception {
        TestUser member = newUser();
        TestUser admin = admin(newUser());
        String token = token();
        UUID gym = gym(member, "Wirkung " + token);
        assertThat(push(member, op("gym-preference", member.ownerId(), "CREATE", Map.of("homeGymId", gym.toString()))).get("status").asString()).isEqualTo("APPLIED");
        UUID model = id(createModel(member, model("Presse W " + token, "eq-machine", List.of())).get("model"));
        adopt(member, gym, model);
        jdbc.update("update equipment_model set device_type_id = ? where id = ?", "eq-leg-press-horizontal", model);
        executability.recalculate(gym, true);
        assertThat(executable(member, gym)).contains(LEG_PRESS).doesNotContain(BENCH);

        String base = "/api/admin/equipment-catalog/device-types/eq-leg-press-horizontal/assignments";
        JsonNode impact = read(perform(admin, post(base + "/impact"), Map.of("exerciseId", BENCH, "role", "required")).andExpect(status().isOk()));
        assertThat(impact.get("gyms").asLong()).isGreaterThanOrEqualTo(1);
        assertThat(impact.get("athletes").asLong()).isGreaterThanOrEqualTo(1);
        JsonNode done = read(perform(admin, put(base), Map.of("exerciseId", BENCH, "role", "required")).andExpect(status().isOk()));
        assertThat(done.get("impact").get("gyms").asLong()).isEqualTo(impact.get("gyms").asLong());
        executability.recalculate(gym, false);
        assertThat(executable(member, gym)).contains(BENCH);

        // Eine Zeile der Datei entfernt die Administration: bleibt auch nach dem nächsten Dateiimport weg
        perform(admin, delete(base + "/" + LEG_PRESS), null).andExpect(status().isOk());
        executability.recalculate(gym, false);
        assertThat(executable(member, gym)).contains(BENCH).doesNotContain(LEG_PRESS);

        byte[] file = Files.readAllBytes(Path.of("docs/daten/geraetetypen-uebungen.json"));
        JsonNode preview = importFile(admin, file).andExpect(status().isCreated()).andReturn().getResponse().getContentAsString().transform(this::tree);
        assertThat(preview.get("kind").asString()).isEqualTo("assignments");
        assertThat(preview.get("preview").get("counts").get("kept").asInt()).isGreaterThanOrEqualTo(1);
        assertThat(preview.get("preview").get("counts").get("created").asInt()).isZero();
        perform(admin, post("/api/admin/equipment-catalog/imports/" + id(preview) + "/execute"), null).andExpect(status().isOk());
        assertThat(jdbc.queryForObject(
            "select role from device_type_exercise where device_type_id = 'eq-leg-press-horizontal' and exercise_id = ?", String.class, BENCH
        )).isEqualTo("required");
        assertThat(jdbc.queryForObject(
            "select role from device_type_exercise where device_type_id = 'eq-leg-press-horizontal' and exercise_id = ?", String.class, LEG_PRESS
        )).isEqualTo("removed");
        // Ein zweites Ausführen derselben Vorschau geht nicht mehr
        perform(admin, post("/api/admin/equipment-catalog/imports/" + id(preview) + "/execute"), null).andExpect(status().isConflict());

        // Aufräumen für andere Tests: Entscheidungen zurück wie in der Datei
        perform(admin, put(base), Map.of("exerciseId", LEG_PRESS, "role", "required")).andExpect(status().isOk());
        perform(admin, delete(base + "/" + BENCH), null).andExpect(status().isOk());
        jdbc.update("delete from device_type_exercise where device_type_id = 'eq-leg-press-horizontal' and exercise_id = ?", BENCH);
        jdbc.update("update device_type_exercise set origin = 'file' where device_type_id = 'eq-leg-press-horizontal' and exercise_id = ?", LEG_PRESS);
    }

    @Test
    void aChangedTypeFileShowsItsCountsAndAnInvalidFileIsRejected() throws Exception {
        TestUser admin = admin(newUser());
        JsonNode original = json.readTree(Files.readString(Path.of("docs/daten/geraetetypen.json")));
        ObjectNode changed = (ObjectNode) original.deepCopy();
        changed.put("version", "9999.1");
        ((ObjectNode) changed.get("deviceTypes").get(0)).put("nameEn", "Dumbbells (changed)");

        JsonNode preview = tree(importFile(admin, json.writeValueAsBytes(changed)).andExpect(status().isCreated()).andReturn().getResponse().getContentAsString());
        assertThat(preview.get("kind").asString()).isEqualTo("device-types");
        assertThat(preview.get("preview").get("counts").get("updated").asInt()).isEqualTo(1);
        assertThat(preview.get("preview").get("updated").get(0).asString()).contains("eq-dumbbells");
        // Probelauf ändert nichts
        assertThat(jdbc.queryForObject("select name_en from device_type where id = 'eq-dumbbells'", String.class)).isEqualTo("Dumbbells (set)");
        perform(admin, post("/api/admin/equipment-catalog/imports/" + id(preview) + "/discard"), null).andExpect(status().isOk());
        perform(admin, post("/api/admin/equipment-catalog/imports/" + id(preview) + "/execute"), null).andExpect(status().isConflict());

        importFile(admin, "{\"version\":\"1\"}".getBytes()).andExpect(status().isBadRequest());
        importFile(admin, "{\"version\":\"1\",\"deviceTypes\":[{\"id\":\"<x>\"}]}".getBytes()).andExpect(status().isBadRequest());
        perform(admin, post("/api/admin/equipment-catalog/imports/" + UUID.randomUUID() + "/execute"), null).andExpect(status().isNotFound());
        perform(admin, get("/api/admin/equipment-catalog/device-types/eq-unknown"), null).andExpect(status().isNotFound());
        perform(admin, post("/api/admin/equipment-catalog/suggestions/" + UUID.randomUUID() + "/dismiss"), null).andExpect(status().isNotFound());
    }

    @Test
    void manufacturersAreMaintainedAndFreeTextsAreMatched() throws Exception {
        TestUser member = newUser();
        TestUser admin = admin(newUser());
        String token = token();
        JsonNode created = read(perform(admin, post("/api/admin/equipment-catalog/manufacturers"), Map.of("name", "Werk " + token, "country", "DE")).andExpect(status().isCreated()));
        perform(admin, post("/api/admin/equipment-catalog/manufacturers"), Map.of("name", "werk  " + token.toUpperCase())).andExpect(status().isConflict());
        perform(admin, post("/api/admin/equipment-catalog/manufacturers"), Map.of("name", "<b>" + token)).andExpect(status().isBadRequest());

        // Freier Herstellertext eines Mitglieds: eindeutig = zugeordnet, unbekannt = Prüfliste
        Map<String, Object> known = model("Gerät K " + token, "eq-machine", List.of());
        known.put("manufacturerText", "Werk " + token);
        UUID knownModel = id(createModel(member, known).get("model"));
        Map<String, Object> unknown = model("Gerät U " + token, "eq-machine", List.of());
        unknown.put("manufacturerText", "Unbekannt " + token);
        UUID unknownModel = id(createModel(member, unknown).get("model"));
        suggestionFor(admin, knownModel);
        assertThat(jdbc.queryForObject("select manufacturer_id from equipment_model where id = ?", UUID.class, knownModel)).isEqualTo(id(created));
        assertThat(jdbc.queryForObject(
            "select count(*) from catalog_review_item where equipment_model_id = ? and kind = 'unknown-manufacturer' and status = 'open'", Long.class, unknownModel
        )).isOne();
    }


    @Test
    void noGymLosesAnExecutableExerciseWhenTheMvpRecordsGetTheirTypes() throws Exception {
        // Fixture wie Mitgliederdatensätze aus dem MVP: Namen aus der Beispielliste (#131), eigene Übungen, mehrere Gyms
        TestUser member = newUser();
        TestUser admin = admin(newUser());
        String token = token();
        List<Map<String, Object>> records = List.of(
            model("Leg Press 45° " + token, "eq-machine", List.of(LEG_PRESS, LEG_PRESS_CALF)),
            model("Seated Leg Curl " + token, "eq-machine", List.of(Exercise.libraryId("ex-seated-leg-curl"))),
            model("Lat Pulldown " + token, "eq-cable", List.of()),
            model("Dual Cable Cross " + token, "eq-cable", List.of(Exercise.libraryId("ex-cable-crossover"))),
            model("Dumbbell Set " + token, "eq-free-weight", List.of()),
            model("Chest Press Gen 1 " + token, "eq-machine", List.of(Exercise.libraryId("ex-chest-press"))),
            model("Glute Drive Station X " + token, "eq-machine", List.of(Exercise.libraryId("ex-hip-thrust")))
        );
        List<UUID> models = new java.util.ArrayList<>();
        for (Map<String, Object> record : records) {
            models.add(id(createModel(member, record).get("model")));
        }
        List<UUID> gyms = new java.util.ArrayList<>();
        for (int g = 0; g < 4; g++) {
            UUID gym = gym(member, "Bestand " + g + " " + token);
            for (int m = g; m < models.size(); m += 1 + g % 2) {
                adopt(member, gym, models.get(m));
            }
            executability.recalculate(gym, true);
            gyms.add(gym);
        }
        Map<UUID, List<UUID>> before = new HashMap<>();
        for (UUID gym : gyms) {
            before.put(gym, executable(member, gym));
        }

        // Vorschläge für alle Datensätze freigeben, soweit es einen gibt
        int approved = 0;
        for (UUID model : models) {
            JsonNode suggestion = suggestionFor(admin, model);
            if (!suggestion.get("suggestedDeviceTypeId").isNull()) {
                perform(admin, post("/api/admin/equipment-catalog/suggestions/" + id(suggestion) + "/approve"), Map.of()).andExpect(status().isOk());
                approved++;
            }
        }
        assertThat(approved).isGreaterThanOrEqualTo(5);

        boolean grew = false;
        for (UUID gym : gyms) {
            executability.recalculate(gym, false);
            List<UUID> after = executable(member, gym);
            assertThat(after).as("Gym %s", gym).containsAll(before.get(gym));
            grew |= after.size() > before.get(gym).size();
        }
        // Mindestens ein Gym gewinnt Übungen über den Typ dazu
        assertThat(grew).isTrue();
    }

    // --- Hilfen ---

    /** Lässt den Vorschlagslauf laufen, bis der Datensatz einen Prüfpunkt „unbekannter Gerätetyp“ hat. */
    private JsonNode suggestionFor(TestUser admin, UUID model) throws Exception {
        for (int i = 0; i < 20; i++) {
            perform(admin, post("/api/admin/equipment-catalog/suggestions/run"), null).andExpect(status().isOk());
            for (JsonNode item : read(perform(admin, get("/api/admin/equipment-catalog/suggestions"), null).andExpect(status().isOk()))) {
                if (item.get("modelId").asString().equals(model.toString()) && "unknown-type".equals(item.get("kind").asString())) {
                    return item;
                }
            }
        }
        throw new AssertionError("no suggestion for " + model);
    }

    private ObjectNode typeRequest(JsonNode type, long version) {
        ObjectNode body = json.createObjectNode();
        body.put("version", version);
        body.set("nameDe", type.get("nameDe"));
        body.set("nameEn", type.get("nameEn"));
        body.set("libraryEquipment", type.get("libraryEquipment"));
        body.set("weightKind", type.get("weightKind"));
        body.set("weightMin", type.get("weightMin"));
        body.set("weightMax", type.get("weightMax"));
        body.set("weightStep", type.get("weightStep"));
        body.set("synonyms", type.get("synonyms"));
        body.put("active", true);
        return body;
    }

    private ResultActions importFile(TestUser admin, byte[] content) throws Exception {
        return mockMvc.perform(post("/api/admin/equipment-catalog/imports").with(login(admin)).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(content));
    }

    private TestUser admin(TestUser user) {
        admins.add(user.subject());
        return user;
    }

    private RequestPostProcessor login(TestUser user) {
        if (!admins.contains(user.subject())) {
            return user.login();
        }
        return oidcLogin()
            .idToken(token -> token.subject(user.subject()).claim("preferred_username", "test-" + user.subject()))
            .authorities(new SimpleGrantedAuthority(AuthoritiesConstants.USER), new SimpleGrantedAuthority(AuthoritiesConstants.ADMIN));
    }

    private List<UUID> executable(TestUser user, UUID gymId) throws Exception {
        return ids(read(perform(user, get("/api/gyms/" + gymId + "/executable-exercises"), null).andExpect(status().isOk())).get("exercises"), "exerciseId");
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
        return tree(actions.andReturn().getResponse().getContentAsString());
    }

    private JsonNode tree(String content) {
        return json.readTree(content);
    }

    private ResultActions perform(TestUser user, MockHttpServletRequestBuilder request, Object body) throws Exception {
        request.with(login(user)).with(csrf());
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
        op.put("patch", new HashMap<>(patch));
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
        return ids(array, null);
    }

    private static List<UUID> ids(JsonNode array, String field) {
        java.util.ArrayList<UUID> ids = new java.util.ArrayList<>();
        array.forEach(item -> ids.add(UUID.fromString(field == null ? item.asString() : item.get(field).asString())));
        return ids;
    }
}
