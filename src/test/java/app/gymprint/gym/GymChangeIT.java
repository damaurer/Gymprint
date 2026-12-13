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
import app.gymprint.test.TestUser;
import app.gymprint.test.AbstractRepositoryIT;
import io.micrometer.core.instrument.MeterRegistry;
import java.time.LocalDate;
import java.time.ZoneOffset;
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
 * Akzeptanzkriterien aus #88: Verlauf ohne Personen, Rückgängig durch andere (auch über die Warteschlange), Warnung bei
 * zwischenzeitlicher Änderung, Missbrauchsmeldungen und Prüfpunkte der Auffälligkeitserkennung.
 */
class GymChangeIT extends AbstractRepositoryIT {

    private static final UUID ROW = Exercise.libraryId("ex-row");
    private static final UUID ADDUCTOR = Exercise.libraryId("ex-adductor");

    @Autowired
    private JsonMapper json;

    @Autowired
    private JdbcTemplate jdbc;

    @Autowired
    private UserDataRegistry registry;

    @Autowired
    private MeterRegistry meters;

    @Test
    void everyChangeIsInTheHistoryWithoutAnyPersonAndAnotherPersonCanRevertIt() throws Exception {
        TestUser first = newUser();
        TestUser second = newUser();
        String token = token();
        UUID gym = gym(first, "Verlauf " + token);
        UUID item = device(first, gym, "Kabelzug " + token, ROW);
        perform(first, patch("/api/gym-equipment/" + item), Map.of("quantity", 2, "area", "Kabel")).andExpect(status().isOk());

        String raw = perform(second, get("/api/gyms/" + gym + "/changes"), null).andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        // Nirgends eine Person: weder IDs noch Felder wie changedBy
        assertThat(raw).doesNotContain(first.ownerId().toString()).doesNotContain(second.ownerId().toString()).doesNotContain("changedBy").doesNotContain("changed_by");
        JsonNode page = json.readTree(raw);
        List<String> kinds = new ArrayList<>();
        page.get("items").forEach(entry -> kinds.add(entry.get("kind").asString()));
        assertThat(kinds).containsExactly("equipment-changed", "equipment-added", "gym-created");
        JsonNode changed = page.get("items").get(0);
        assertThat(changed.get("oldValue").get("quantity").asInt()).isOne();
        assertThat(changed.get("newValue").get("quantity").asInt()).isEqualTo(2);
        assertThat(changed.get("equipmentName").asString()).isEqualTo("Kabelzug " + token);
        assertThat(changed.get("changedAt").asString()).isNotBlank();
        assertThat(changed.get("revertible").asBoolean()).isTrue();
        assertThat(page.get("items").get(2).get("revertible").asBoolean()).as("Anlegen eines Gyms").isFalse();

        // Eine andere Person nimmt zurück: alter Wert, Rückgängig selbst im Verlauf, zählt für das Tageslimit
        int before = changesToday(second);
        JsonNode reverted = read(perform(second, post("/api/gym-changes/" + id(changed) + "/revert"), null).andExpect(status().isOk()));
        assertThat(reverted.get("undone").asBoolean()).isTrue();
        assertThat(changesToday(second)).isEqualTo(before + 1);
        JsonNode device = item(equipment(first, gym), item);
        assertThat(device.get("quantity").asInt()).isOne();
        assertThat(device.get("area").isNull()).isTrue();
        JsonNode latest = read(perform(first, get("/api/gyms/" + gym + "/changes?size=1"), null).andExpect(status().isOk()));
        JsonNode undo = latest.get("items").get(0);
        assertThat(undo.get("kind").asString()).isEqualTo("equipment-changed");
        assertThat(undo.get("revertsId").asString()).isEqualTo(id(changed).toString());
        assertThat(undo.get("newValue").get("quantity").asInt()).isOne();
        assertThat(latest.get("next").asString()).isNotBlank();
        // Blättern liefert den Rest ohne Doppelte
        JsonNode rest = read(perform(first, get("/api/gyms/" + gym + "/changes?size=10&before=" + latest.get("next").asString()), null).andExpect(status().isOk()));
        assertThat(rest.get("items")).hasSize(3);
        assertThat(rest.get("next").isNull()).isTrue();

        // Schon zurückgenommen; Anlegen eines Gyms lässt sich nicht zurücknehmen
        perform(second, post("/api/gym-changes/" + id(changed) + "/revert"), null)
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.errorKey").value("error.gym.changeReverted"));
        perform(second, post("/api/gym-changes/" + id(page.get("items").get(2)) + "/revert"), null)
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.errorKey").value("error.gym.changeNotRevertible"));
        assertThat(meters.counter("gymprint.gym.changes", "type", "revert").count()).isPositive();

        // Nur nach Gerät gefiltert
        JsonNode filtered = read(perform(first, get("/api/gyms/" + gym + "/changes?equipmentId=" + item), null).andExpect(status().isOk()));
        filtered.get("items").forEach(entry -> assertThat(entry.get("equipmentId").asString()).isEqualTo(item.toString()));
        assertThat(filtered.get("items")).hasSize(3);
    }

    @Test
    void aValueChangedAgainInTheMeantimeIsAConflictUntilForced() throws Exception {
        TestUser first = newUser();
        TestUser second = newUser();
        TestUser third = newUser();
        String token = token();
        UUID gym = gym(first, "Konflikt " + token);
        UUID item = device(first, gym, "Beinpresse " + token, ADDUCTOR);
        perform(first, patch("/api/gym-equipment/" + item), Map.of("quantity", 2)).andExpect(status().isOk());
        UUID firstChange = latestChange(gym);
        perform(second, patch("/api/gym-equipment/" + item), Map.of("quantity", 3)).andExpect(status().isOk());

        JsonNode problem = read(
            perform(third, post("/api/gym-changes/" + firstChange + "/revert"), null)
                .andExpect(status().isConflict())
                .andExpect(jsonPath("$.errorKey").value("error.gym.changeConflict"))
        );
        assertThat(problem.get("later")).hasSize(1);
        assertThat(problem.get("later").get(0).get("newValue").get("quantity").asInt()).isEqualTo(3);
        assertThat(item(equipment(third, gym), item).get("quantity").asInt()).as("nichts still überschrieben").isEqualTo(3);

        // Über die Warteschlange: Konflikt mit den Änderungen dazwischen, „trotzdem“ mit force
        JsonNode queued = push(third, op("gym-change", firstChange, Map.of("action", "revert")));
        assertThat(queued.get("status").asString()).isEqualTo("CONFLICT");
        assertThat(queued.get("server").get("later")).hasSize(1);
        JsonNode forced = push(third, op("gym-change", firstChange, Map.of("action", "revert", "force", true)));
        assertThat(forced.get("status").asString()).isEqualTo("APPLIED");
        assertThat(forced.get("server").get("undone").asBoolean()).isTrue();
        assertThat(item(equipment(third, gym), item).get("quantity").asInt()).isOne();
        // Noch einmal (Quittung verloren): erledigt, nichts Neues
        assertThat(push(third, op("gym-change", firstChange, Map.of("action", "revert"))).get("status").asString()).isEqualTo("APPLIED");
        assertThat(jdbc.queryForObject("select count(*) from gym_change_log where reverts_id = ?", Long.class, firstChange)).isOne();
    }

    @Test
    void addingRemovingOverridesAndMasterDataCanBeReverted() throws Exception {
        TestUser first = newUser();
        TestUser second = newUser();
        String token = token();
        UUID gym = gym(first, "Umkehr " + token);
        UUID item = device(first, gym, "Ruder " + token, ROW);
        UUID added = latestChange(gym);

        // Hinzufügen zurücknehmen entfernt das Gerät für alle: nur wer es hinzugefügt hat (ADR 0119)
        perform(second, post("/api/gym-changes/" + added + "/revert"), null)
            .andExpect(status().isForbidden())
            .andExpect(jsonPath("$.errorKey").value("error.gym.removalNotAllowed"));
        perform(first, post("/api/gym-changes/" + added + "/revert"), null).andExpect(status().isOk());
        assertThat(item(equipment(second, gym, true), item).get("status").asString()).isEqualTo("removed");
        UUID removal = latestChange(gym);
        assertThat(kind(removal)).isEqualTo("equipment-removed");
        perform(first, post("/api/gym-changes/" + removal + "/revert"), null).andExpect(status().isOk());
        assertThat(item(equipment(second, gym), item).get("status").asString()).isEqualTo("available");
        assertThat(kind(latestChange(gym))).isEqualTo("equipment-restored");

        // Zuordnung: Übung im Gym ausgeschlossen, zurückgenommen ist sie wieder ausführbar
        perform(first, post("/api/gyms/" + gym + "/exercise-overrides"), Map.of("exerciseId", ROW.toString(), "kind", "excluded")).andExpect(status().isOk());
        UUID excluded = latestChange(gym);
        perform(second, post("/api/gym-changes/" + excluded + "/revert"), null).andExpect(status().isOk());
        JsonNode overrides = read(perform(second, get("/api/gyms/" + gym + "/exercise-overrides"), null).andExpect(status().isOk()));
        overrides.forEach(entry -> assertThat(entry.get("kind").isNull() || !"excluded".equals(entry.get("kind").asString())).isTrue());
        assertThat(kind(latestChange(gym))).isEqualTo("exercise-override-cleared");

        // Stammdaten über die Warteschlange ändern und zurücknehmen
        JsonNode updated = push(second, op("gym", gym, Map.of("action", "update", "name", "Umbenannt " + token, "postalCode", "12345")));
        assertThat(updated.get("status").asString()).isEqualTo("APPLIED");
        assertThat(updated.get("server").get("name").asString()).isEqualTo("Umbenannt " + token);
        UUID renamed = latestChange(gym);
        assertThat(kind(renamed)).isEqualTo("gym-changed");
        perform(first, post("/api/gym-changes/" + renamed + "/revert"), null).andExpect(status().isOk());
        JsonNode restored = read(perform(first, get("/api/gyms/" + gym), null).andExpect(status().isOk()));
        assertThat(restored.get("name").asString()).isEqualTo("Umkehr " + token);
        assertThat(restored.get("postalCode").isNull()).isTrue();
        // Name darf nicht leer werden, Land nicht über die Stammdaten
        perform(second, patch("/api/gyms/" + gym), Map.of("name", " ")).andExpect(status().isBadRequest());
        perform(second, patch("/api/gyms/" + gym), Map.of("country", "AT")).andExpect(status().isBadRequest());
        // Eine unbekannte Aktion ist auch für die Person, die angelegt hat, kein wiederholtes Anlegen, sondern ungültig
        assertThat(push(first, op("gym", gym, Map.of("action", "rename", "name", "X " + token))).get("status").asString()).isEqualTo("REJECTED");
    }

    @Test
    void gymsAndSingleChangesCanBeReportedAndForeignOnesAreNotFound() throws Exception {
        TestUser user = newUser();
        TestUser other = newUser();
        String token = token();
        UUID gym = gym(user, "Melden " + token);
        UUID otherGym = gym(other, "Andere " + token);
        UUID change = latestChange(otherGym);

        JsonNode report = read(perform(user, post("/api/gyms/" + gym + "/abuse-reports"), Map.of("reason", "not_existing")).andExpect(status().isCreated()));
        assertThat(report.get("status").asString()).isEqualTo("open");
        assertThat(report.has("reportedBy")).isFalse();
        UUID ownChange = latestChange(gym);
        perform(user, post("/api/gyms/" + gym + "/abuse-reports"), Map.of("reason", "vandalism", "changeId", ownChange.toString(), "text", " mutwillig "))
            .andExpect(status().isCreated());
        // Dieselbe Meldung noch einmal ändert nur Grund und Text
        perform(user, post("/api/gyms/" + gym + "/abuse-reports"), Map.of("reason", "wrong_data", "changeId", ownChange.toString())).andExpect(status().isCreated());
        assertThat(jdbc.queryForObject("select count(*) from gym_abuse_report where gym_id = ? and status = 'open'", Long.class, gym)).isEqualTo(2);
        assertThat(jdbc.queryForObject("select reason from gym_abuse_report where gym_change_id = ?", String.class, ownChange)).isEqualTo("wrong_data");

        // Änderung eines anderen Gyms, unbekannter Grund, Homegym anderer
        perform(user, post("/api/gyms/" + gym + "/abuse-reports"), Map.of("reason", "other", "changeId", change.toString())).andExpect(status().isNotFound());
        perform(user, post("/api/gyms/" + gym + "/abuse-reports"), Map.of("reason", "spam")).andExpect(status().isBadRequest());
        UUID homegym = homegym(other.ownerId(), "Keller " + token);
        expectNotFoundForOtherUser(get("/api/gyms/{id}/changes", homegym));
        expectNotFoundForOtherUser(post("/api/gyms/{id}/abuse-reports", homegym).contentType(MediaType.APPLICATION_JSON).content("{\"reason\":\"other\"}"));
        expectNotFoundForOtherUser(patch("/api/gyms/{id}", homegym).contentType(MediaType.APPLICATION_JSON).content("{\"name\":\"Fremd\"}"));

        // Kontolöschung: Meldungen bleiben für die Moderation, ohne Personenbezug
        tx.executeWithoutResult(status -> registry.deleteAll(user.ownerId()));
        assertThat(jdbc.queryForObject("select count(*) from gym_abuse_report where reported_by = ?", Long.class, user.ownerId())).isZero();
        assertThat(jdbc.queryForObject("select count(*) from gym_abuse_report where gym_id = ?", Long.class, gym)).isEqualTo(2);
    }

    @Test
    void manyRemovalsOfOnePersonInShortTimeCreateAReviewItem() throws Exception {
        TestUser user = newUser();
        TestUser vandal = newUser();
        String token = token();
        UUID gym = gym(user, "Auffaellig " + token);
        List<UUID> devices = new ArrayList<>();
        for (int i = 0; i < 10; i++) {
            devices.add(device(user, gym, "Gerät " + i + " " + token, ROW));
        }
        for (UUID device : devices) {
            perform(vandal, post("/api/gym-equipment/" + device + "/remove"), null).andExpect(status().isOk());
        }
        assertThat(jdbc.queryForObject("select count(*) from gym_review_item where kind = 'many_removals' and subject_id = ? and status = 'open'", Long.class, vandal.ownerId())).isOne();
        assertThat(meters.counter("gymprint.gym.anomalies", "kind", "many_removals").count()).isPositive();

        // Hin und her: derselbe Wert springt dreimal zurück
        UUID target = devices.getFirst();
        for (int quantity : new int[] { 2, 1, 2, 1, 2 }) {
            perform(user, patch("/api/gym-equipment/" + target), Map.of("quantity", quantity)).andExpect(status().isOk());
        }
        assertThat(jdbc.queryForObject("select count(*) from gym_review_item where kind = 'flip_flop' and gym_equipment_id = ?", Long.class, target)).isOne();
        // Die Person steht nie in der Metrik
        meters.find("gymprint.gym.anomalies").counters().forEach(counter -> assertThat(counter.getId().getTags()).noneMatch(tag -> tag.getValue().equals(vandal.ownerId().toString())));
    }

    // --- Hilfen ---

    private UUID latestChange(UUID gym) {
        return jdbc.queryForObject("select id from gym_change_log where gym_id = ? order by changed_at desc, id desc limit 1", UUID.class, gym);
    }

    private String kind(UUID change) {
        return jdbc.queryForObject("select kind from gym_change_log where id = ?", String.class, change);
    }

    private int changesToday(TestUser user) {
        Integer count = jdbc.query(
            "select changes from gym_contribution_count where owner_id = ? and day = ?",
            rs -> rs.next() ? rs.getInt(1) : 0,
            user.ownerId(),
            LocalDate.now(ZoneOffset.UTC)
        );
        return count == null ? 0 : count;
    }

    private UUID homegym(UUID owner, String name) {
        UUID id = UUID.randomUUID();
        jdbc.update(
            """
            insert into gym (id, version, created_at, updated_at, name, city, country, time_zone, kind, home_owner_id, search_name, search_city, search_text)
            values (?, 0, now(), now(), ?, 'Kellerstadt', 'DE', 'Europe/Berlin', 'home', ?, ?, 'kellerstadt', ?)""",
            id,
            name,
            owner,
            app.gymprint.gym.domain.GymSearchText.normalize(name),
            app.gymprint.gym.domain.GymSearchText.normalize(name)
        );
        return id;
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
        Map<String, Object> op = new LinkedHashMap<>();
        op.put("idempotencyKey", UUID.randomUUID());
        op.put("entity", entity);
        op.put("id", id);
        op.put("op", "COMMUNITY");
        op.put("patch", patch);
        op.put("clientTs", java.time.Instant.now());
        return op;
    }

    private JsonNode push(TestUser user, Map<String, Object> operation) throws Exception {
        return read(perform(user, post("/api/sync/push"), Map.of("operations", List.of(operation))).andExpect(status().isOk())).get("results").get(0);
    }

    private static UUID id(JsonNode node) {
        return UUID.fromString(node.get("id").asString());
    }
}
