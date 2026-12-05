package app.gymprint.gym;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.oidcLogin;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.gym.service.GymExecutability;
import app.gymprint.gym.service.catalog.TypeModels;
import app.gymprint.security.AuthoritiesConstants;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.util.ArrayList;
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
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;
import org.springframework.test.web.servlet.request.RequestPostProcessor;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Akzeptanzkriterien aus #135: Vorlagen und Typmodelle aus dem Katalog, Hersteller am Gym mit Vorschlägen, Modelle
 * eines Herstellers für die Abhakliste und Vorrang der Hersteller des Gyms in der Gerätesuche (ADR 0107).
 */
class GymStockIT extends AbstractRepositoryIT {

    private final Set<String> admins = ConcurrentHashMap.newKeySet();

    @Autowired
    private JsonMapper json;

    @Autowired
    private JdbcTemplate jdbc;

    @Autowired
    private GymExecutability executability;

    @Test
    void templatesComeWithTheCatalogAndTheirTypeModelsMakeExercisesExecutable() throws Exception {
        TestUser member = newUser();
        JsonNode file = json.readTree(Files.readString(Path.of("docs/daten/gym-vorlagen.json")));
        JsonNode catalog = read(perform(member, get("/api/equipment-catalog"), null).andExpect(status().isOk()));
        assertThat(catalog.get("templates").size()).isEqualTo(file.get("templates").size());
        assertThat(catalog.get("manufacturers").size()).isGreaterThanOrEqualTo(20);

        JsonNode typical = null;
        for (JsonNode template : catalog.get("templates")) {
            if ("tpl-typical-gym".equals(template.get("id").asString())) {
                typical = template;
            }
        }
        assertThat(typical).isNotNull();
        assertThat(typical.get("items").size()).isGreaterThanOrEqualTo(30);
        JsonNode item = typical.get("items").get(0);
        String deviceType = item.get("deviceTypeId").asString();
        UUID modelId = UUID.fromString(item.get("modelId").asString());
        assertThat(modelId).isEqualTo(TypeModels.modelId(deviceType));

        // Typmodell: Herkunft „type“, Übungen des Typs, gesperrt für Änderungen außer Übungen
        assertThat(jdbc.queryForObject("select origin from equipment_model where id = ?", String.class, modelId)).isEqualTo("type");
        List<UUID> required = jdbc.queryForList(
            "select exercise_id from device_type_exercise where device_type_id = ? and role = 'required'", UUID.class, deviceType
        );
        assertThat(required).isNotEmpty();
        perform(member, patch("/api/equipment-models/" + modelId), Map.of("name", "Umbenannt")).andExpect(status().isBadRequest());

        // Übernehmen über die Sammelpflege macht die Übungen des Typs ausführbar
        UUID gym = gym(member, "Vorlage " + token());
        Map<String, Object> adopt = new LinkedHashMap<>();
        adopt.put("id", UUID.randomUUID());
        adopt.put("action", "adopt");
        adopt.put("modelId", modelId);
        adopt.put("quantity", item.get("quantity").asInt());
        adopt.put("area", item.get("areaDe").asString());
        JsonNode batch = read(perform(member, post("/api/gyms/" + gym + "/equipment/batch"), Map.of("items", List.of(adopt))).andExpect(status().isOk()));
        assertThat(batch.get("results").get(0).get("status").asString()).isEqualTo("applied");
        executability.recalculate(gym, true);
        assertThat(executable(member, gym)).containsAll(required);
    }

    @Test
    void manufacturersOfAGymAreSuggestedAssignedAndListTheirModels() throws Exception {
        TestUser member = newUser();
        TestUser admin = admin(newUser());
        String token = token();
        UUID maker = id(read(perform(admin, post("/api/admin/equipment-catalog/manufacturers"), Map.of("name", "Werk " + token, "country", "DE")).andExpect(status().isCreated())));
        UUID current = model(member, "Zugturm " + token, maker);
        UUID older = model(member, "Altturm " + token, maker);
        jdbc.update("update equipment_model set status = 'discontinued' where id = ?", older);
        UUID held = model(member, "Halt " + token, maker);
        jdbc.update("update equipment_model set catalog_hold = true where id = ?", held);

        UUID gym = gym(member, "Werkstudio " + token);
        JsonNode empty = read(perform(member, get("/api/gyms/" + gym + "/manufacturers"), null).andExpect(status().isOk()));
        assertThat(empty.get("assigned").size()).isZero();
        assertThat(empty.get("suggested").size()).isPositive();

        JsonNode assigned = read(perform(member, put("/api/gyms/" + gym + "/manufacturers"), Map.of("manufacturerIds", List.of(maker))).andExpect(status().isOk()));
        assertThat(assigned.get("assigned").get(0).get("id").asString()).isEqualTo(maker.toString());
        assertThat(assigned.get("assigned").get(0).get("models").asLong()).isGreaterThanOrEqualTo(2);
        assertThat(jdbc.queryForObject(
            "select kind from gym_change_log where gym_id = ? order by changed_at desc, id desc limit 1", String.class, gym
        )).isEqualTo("gym-manufacturers-changed");

        // Modelle für die Abhakliste: eingestellte bleiben wählbar und stehen hinten, zurückgehaltene fehlen
        JsonNode models = read(perform(member, get("/api/manufacturers/" + maker + "/models"), null).andExpect(status().isOk()));
        List<String> ids = new ArrayList<>();
        models.get("models").forEach(node -> ids.add(node.get("id").asString()));
        assertThat(ids).containsExactly(current.toString(), older.toString());
        assertThat(models.get("models").get(1).get("status").asString()).isEqualTo("discontinued");
        perform(member, get("/api/manufacturers/" + UUID.randomUUID() + "/models"), null).andExpect(status().isNotFound());

        // Ungültig: unbekannte Hersteller und zu viele
        perform(member, put("/api/gyms/" + gym + "/manufacturers"), Map.of("manufacturerIds", List.of(UUID.randomUUID()))).andExpect(status().isBadRequest());
        List<UUID> tooMany = new ArrayList<>();
        for (int i = 0; i < 31; i++) {
            tooMany.add(UUID.randomUUID());
        }
        perform(member, put("/api/gyms/" + gym + "/manufacturers"), Map.of("manufacturerIds", tooMany)).andExpect(status().isBadRequest());

        // Gerätesuche im Gym: Modelle der Hersteller des Gyms zuerst
        UUID other = model(member, "Zugturm " + token + " frei", null);
        JsonNode found = read(perform(member, get("/api/equipment-models").param("q", "Zugturm " + token).param("gymId", gym.toString()), null).andExpect(status().isOk()));
        List<String> order = new ArrayList<>();
        found.get("items").forEach(node -> order.add(node.get("id").asString()));
        assertThat(order).contains(current.toString(), other.toString());
        assertThat(order.indexOf(current.toString())).isLessThan(order.indexOf(other.toString()));
    }

    @Test
    void manufacturersOfAForeignHomegymAreNotFound() throws Exception {
        TestUser owner = newUser();
        UUID gym = UUID.randomUUID();
        Map<String, Object> patch = new HashMap<>(Map.of("kind", "home", "name", "Homegym " + token(), "timeZone", "Europe/Berlin"));
        Map<String, Object> op = new LinkedHashMap<>();
        op.put("idempotencyKey", UUID.randomUUID());
        op.put("entity", "gym");
        op.put("id", gym);
        op.put("op", "COMMUNITY");
        op.put("patch", patch);
        op.put("clientTs", Instant.now());
        JsonNode pushed = read(perform(owner, post("/api/sync/push"), Map.of("operations", List.of(op))).andExpect(status().isOk())).get("results").get(0);
        assertThat(pushed.get("status").asString()).as(pushed.toString()).isEqualTo("APPLIED");

        perform(owner, get("/api/gyms/" + gym + "/manufacturers"), null).andExpect(status().isOk());
        expectNotFoundForOtherUser(get("/api/gyms/" + gym + "/manufacturers"));
        expectNotFoundForOtherUser(put("/api/gyms/" + gym + "/manufacturers").contentType(MediaType.APPLICATION_JSON).content("{\"manufacturerIds\":[]}"));
    }

    // --- Hilfen ---

    private UUID model(TestUser user, String name, UUID manufacturer) throws Exception {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("name", name);
        body.put("typeId", "eq-cable");
        body.put("exerciseIds", List.of());
        UUID id = id(read(perform(user, post("/api/equipment-models"), body).andExpect(status().isCreated())).get("model"));
        if (manufacturer != null) {
            jdbc.update("update equipment_model set manufacturer_id = ? where id = ?", manufacturer, id);
        }
        return id;
    }

    private UUID gym(TestUser user, String name) throws Exception {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("name", name);
        body.put("city", name + " Stadt");
        body.put("country", "DE");
        body.put("createDespiteDuplicates", true);
        return id(read(perform(user, post("/api/gyms"), body).andExpect(status().isCreated())));
    }

    private List<UUID> executable(TestUser user, UUID gymId) throws Exception {
        List<UUID> ids = new ArrayList<>();
        read(perform(user, get("/api/gyms/" + gymId + "/executable-exercises"), null).andExpect(status().isOk()))
            .get("exercises")
            .forEach(node -> ids.add(UUID.fromString(node.get("exerciseId").asString())));
        return ids;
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

    private static String token() {
        return Long.toString(ThreadLocalRandom.current().nextLong(1L << 40, 1L << 41), 36);
    }

    private JsonNode read(ResultActions actions) throws Exception {
        return json.readTree(actions.andReturn().getResponse().getContentAsString());
    }

    private ResultActions perform(TestUser user, MockHttpServletRequestBuilder request, Object body) throws Exception {
        request.with(login(user)).with(csrf());
        if (body != null) {
            request.contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(body));
        }
        return mockMvc.perform(request);
    }

    private static UUID id(JsonNode node) {
        return UUID.fromString(node.isString() ? node.asString() : node.get("id").asString());
    }
}
