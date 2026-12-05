package app.gymprint.gym;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.exercise.domain.Exercise;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HexFormat;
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
 * Akzeptanzkriterien aus #89: Homegym anlegen (nie in Suche oder Umkreis, ohne Mitgliedschaft 404), über einen Link
 * mitnutzen (ohne Adresse und Namen, als festes Gym), „Nur ansehen“ und „Mitpflegen“, Anzahl der Mitnutzenden, Ende des
 * Zugriffs (Widerruf, „Zugriff für alle beenden“, „Nicht mehr mitnutzen“, Löschen) und neutrale Antworten.
 */
class HomegymIT extends AbstractRepositoryIT {

    private static final UUID ROW = Exercise.libraryId("ex-row");

    @Autowired
    private JsonMapper json;

    @Autowired
    private JdbcTemplate jdbc;

    @Test
    void aHomegymIsInvisibleToOthersAndNeverListed() throws Exception {
        TestUser owner = newUser();
        TestUser other = newUser();
        String name = "Keller " + word();
        UUID gym = UUID.randomUUID();
        JsonNode created = push(owner, community(gym, Map.of("kind", "home", "name", name, "timeZone", "Europe/Berlin")));
        assertThat(created.get("status").asString()).isEqualTo("APPLIED");
        assertThat(created.get("server").get("kind").asString()).isEqualTo("home");
        assertThat(created.get("server").get("access").asString()).isEqualTo("owner");
        assertThat(created.get("server").get("city").isNull()).isTrue();
        assertThat(created.get("server").get("timeZone").asString()).isEqualTo("Europe/Berlin");

        // Nie in der Suche, auch nicht für den Eigentümer; für andere 404
        assertThat(read(perform(owner, get("/api/gyms?q=" + name.replace(' ', '+')), null)).get("items")).isEmpty();
        assertThat(read(perform(other, get("/api/gyms?q=" + name.replace(' ', '+')), null)).get("items")).isEmpty();
        expectNotFoundForOtherUser(get("/api/gyms/{id}", gym));
        perform(other, get("/api/gyms/" + gym + "/equipment"), null).andExpect(status().isNotFound());
        // Beim Eigentümer im Spiegel (#82), auch ohne festes Gym
        assertThat(ids(read(perform(owner, get("/api/gyms/mirror"), null)).get("gyms"))).contains(gym);
        assertThat(ids(read(perform(other, get("/api/gyms/mirror"), null)).get("gyms"))).doesNotContain(gym);

        // Homegyms haben keine Adresse: Ort oder Koordinaten beim Anlegen sind ungültig
        JsonNode invalid = push(owner, community(UUID.randomUUID(), Map.of("kind", "home", "name", "Garage", "city", "Köln")));
        assertThat(invalid.get("status").asString()).isEqualTo("REJECTED");
        // Nur der Name ist änderbar
        perform(owner, patch("/api/gyms/" + gym), Map.of("name", "Garage")).andExpect(status().isOk()).andExpect(jsonPath("$.name").value("Garage"));
        perform(owner, patch("/api/gyms/" + gym), Map.of("city", "Köln")).andExpect(status().isBadRequest());
    }

    @Test
    void aSecondMemberUsesTheHomegymThroughALinkWithoutSeeingWhoSharedIt() throws Exception {
        TestUser owner = newUser();
        TestUser viewer = newUser();
        TestUser editor = newUser();
        UUID gym = homegym(owner);
        UUID item = device(owner, gym, "Rudergerät " + word());
        String viewToken = share(owner, gym, "view", null);

        String raw = perform(viewer, post("/api/gym-shares/preview"), Map.of("token", viewToken)).andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        assertThat(raw).doesNotContain(owner.ownerId().toString());
        JsonNode preview = json.readTree(raw);
        assertThat(preview.get("permission").asString()).isEqualTo("view");
        assertThat(preview.get("access").isNull()).isTrue();
        assertThat(preview.get("equipment").get("areas").get(0).get("items").get(0).get("id").asString()).isEqualTo(item.toString());

        JsonNode joined = read(perform(viewer, post("/api/gym-shares/join"), Map.of("token", viewToken)).andExpect(status().isOk()));
        assertThat(joined.get("gymId").asString()).isEqualTo(gym.toString());
        assertThat(joined.get("access").asString()).isEqualTo("view");
        // Wiederholung ändert nichts
        perform(viewer, post("/api/gym-shares/join"), Map.of("token", viewToken)).andExpect(status().isOk());

        JsonNode seen = read(perform(viewer, get("/api/gyms/" + gym), null).andExpect(status().isOk()));
        assertThat(seen.get("access").asString()).isEqualTo("view");
        assertThat(seen.get("address").isNull()).isTrue();
        assertThat(seen.get("latitude").isNull()).isTrue();
        assertThat(ids(read(perform(viewer, get("/api/gyms/mirror"), null)).get("gyms"))).contains(gym);
        // Als festes Gym
        assertThat(push(viewer, op("gym-preference", viewer.ownerId(), "CREATE", Map.of("homeGymId", gym.toString()))).get("status").asString()).isEqualTo("APPLIED");

        // Nur ansehen: „Defekt“ melden wirkt sofort, Ändern nicht
        JsonNode reported = read(perform(viewer, post("/api/gym-equipment/" + item + "/status"), Map.of("status", "defective")).andExpect(status().isOk()));
        assertThat(reported.get("status").asString()).isEqualTo("defective");
        perform(viewer, patch("/api/gym-equipment/" + item), Map.of("quantity", 2))
            .andExpect(status().isForbidden())
            .andExpect(jsonPath("$.errorKey").value("error.gym.readOnly"));
        perform(viewer, post("/api/gym-equipment/" + item + "/status"), Map.of("status", "removed")).andExpect(status().isForbidden());
        // Keine Frage „Stimmt das noch?“ mit „Nur ansehen“: „Stimmt“ wäre Pflege
        jdbc.update("update gym_equipment set last_confirmed_at = now() - interval '40 days' where gym_id = ?", gym);
        perform(owner, post("/api/gyms/" + gym + "/confirmation-question"), Map.of("exerciseIds", List.of(ROW))).andExpect(status().isOk());
        perform(viewer, post("/api/gyms/" + gym + "/confirmation-question"), Map.of("exerciseIds", List.of(ROW))).andExpect(status().isNoContent());

        // Mitpflegen: Änderungen wirken sofort
        String editToken = share(owner, gym, "edit", null);
        assertThat(read(perform(editor, post("/api/gym-shares/join"), Map.of("token", editToken)).andExpect(status().isOk())).get("access").asString()).isEqualTo("edit");
        perform(editor, patch("/api/gym-equipment/" + item), Map.of("quantity", 2)).andExpect(status().isOk()).andExpect(jsonPath("$.quantity").value(2));
        // Ein Link mit „Mitpflegen“ hebt „Nur ansehen“ an
        assertThat(read(perform(viewer, post("/api/gym-shares/join"), Map.of("token", editToken)).andExpect(status().isOk())).get("access").asString()).isEqualTo("edit");

        // Der Eigentümer sieht nur die Anzahl; für andere gibt es sie nicht
        JsonNode sharing = read(perform(owner, get("/api/gyms/" + gym + "/sharing"), null).andExpect(status().isOk()));
        assertThat(sharing.get("members").asInt()).isEqualTo(2);
        perform(viewer, get("/api/gyms/" + gym + "/sharing"), null).andExpect(status().isNotFound());
        perform(viewer, post("/api/gyms/" + gym + "/sharing/end"), null).andExpect(status().isNotFound());
        // Verlauf ohne Namen für Mitnutzende
        String history = perform(viewer, get("/api/gyms/" + gym + "/changes"), null).andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        assertThat(history).doesNotContain(owner.ownerId().toString()).doesNotContain(editor.ownerId().toString());
        // Homegyms anderer sind keine Kopierquelle
        UUID own = homegym(editor);
        perform(editor, post("/api/gyms/" + own + "/copy-from/" + gym), null).andExpect(status().isNotFound());
    }

    @Test
    void afterRevokingAndEndingAccessTheHomegymIsGoneForTheSecondMember() throws Exception {
        TestUser owner = newUser();
        TestUser member = newUser();
        UUID gym = homegym(owner);
        UUID shareId = UUID.randomUUID();
        String token = share(owner, gym, "view", null, shareId);
        perform(member, post("/api/gym-shares/join"), Map.of("token", token)).andExpect(status().isOk());
        push(member, op("gym-preference", member.ownerId(), "CREATE", Map.of("homeGymId", gym.toString(), "favorites", List.of(gym.toString()))));

        // Widerruf: kein neues Mitnutzen, neutrale Antwort; bestehende Mitnutzung bleibt
        assertThat(push(owner, op("gym-share", shareId, "UPDATE", Map.of("revoked", true))).get("status").asString()).isEqualTo("APPLIED");
        perform(newUser(), post("/api/gym-shares/preview"), Map.of("token", token))
            .andExpect(status().isNotFound())
            .andExpect(jsonPath("$.errorKey").value("error.gym.shareUnavailable"));
        perform(member, get("/api/gyms/" + gym), null).andExpect(status().isOk());

        // Zugriff für alle beenden
        perform(owner, post("/api/gyms/" + gym + "/sharing/end"), null).andExpect(status().isOk()).andExpect(jsonPath("$.members").value(0));
        perform(member, get("/api/gyms/" + gym), null).andExpect(status().isNotFound());
        assertThat(ids(read(perform(member, get("/api/gyms/mirror"), null)).get("gyms"))).doesNotContain(gym);
        // Das Gerät erfährt es über die Änderungsfolge; festes Gym und Favorit sind zurückgesetzt
        assertThat(jdbc.queryForObject("select count(*) from sync_change where owner_id = ? and entity = 'gym-member' and kind = 'DELETED'", Long.class, member.ownerId())).isOne();
        assertThat(jdbc.queryForObject("select home_gym_id from user_gym_preference where id = ?", UUID.class, member.ownerId())).isNull();
        assertThat(jdbc.queryForObject("select count(*) from user_gym_favorite where preference_id = ? and gym_id = ?", Long.class, member.ownerId(), gym)).isZero();
        assertThat(read(perform(owner, get("/api/gyms/" + gym + "/sharing"), null)).get("members").asInt()).isZero();
    }

    @Test
    void expiredOrUnknownLinksGetTheSameNeutralAnswer() throws Exception {
        TestUser owner = newUser();
        TestUser other = newUser();
        UUID gym = homegym(owner);
        String expired = share(owner, gym, "view", Instant.now().plus(1, ChronoUnit.DAYS));
        jdbc.update("update gym_share set expires_at = now() - interval '1 minute' where gym_id = ?", gym);
        for (String token : List.of(expired, token(), "kurz")) {
            perform(other, post("/api/gym-shares/preview"), Map.of("token", token))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.errorKey").value("error.gym.shareUnavailable"));
            perform(other, post("/api/gym-shares/join"), Map.of("token", token)).andExpect(status().isNotFound());
        }
        // Links nur für eigene Homegyms
        UUID publicGym = publicGym(other);
        JsonNode rejected = push(other, op("gym-share", UUID.randomUUID(), "CREATE", shareFields(publicGym, hash(token()), "view", null)));
        assertThat(rejected.get("status").asString()).isEqualTo("REJECTED");
        JsonNode foreign = push(other, op("gym-share", UUID.randomUUID(), "CREATE", shareFields(gym, hash(token()), "view", null)));
        assertThat(foreign.get("status").asString()).isEqualTo("REJECTED");
    }

    @Test
    void aMemberCanLeaveAndTheOwnerCanDeleteTheHomegym() throws Exception {
        TestUser owner = newUser();
        TestUser member = newUser();
        UUID gym = homegym(owner);
        String token = share(owner, gym, "edit", null);
        perform(member, post("/api/gym-shares/join"), Map.of("token", token)).andExpect(status().isOk());
        UUID membership = jdbc.queryForObject("select id from gym_member where owner_id = ? and gym_id = ?", UUID.class, member.ownerId(), gym);

        // Nicht mehr mitnutzen (auch offline über die Warteschlange); Wiederholung bestätigt nur
        assertThat(push(member, op("gym-member", membership, "DELETE", null)).get("status").asString()).isEqualTo("APPLIED");
        assertThat(push(member, op("gym-member", membership, "DELETE", null)).get("status").asString()).isEqualTo("APPLIED");
        perform(member, get("/api/gyms/" + gym), null).andExpect(status().isNotFound());
        assertThat(push(member, op("gym-member", membership, "CREATE", Map.of("gymId", gym.toString()))).get("status").asString()).isEqualTo("REJECTED");

        // Wieder mitnutzen, dann löscht der Eigentümer: für alle weg, nur als gelöscht markiert
        perform(member, post("/api/gym-shares/join"), Map.of("token", token)).andExpect(status().isOk());
        assertThat(push(member, community(gym, Map.of("action", "delete"))).get("status").asString()).isEqualTo("REJECTED");
        assertThat(push(owner, community(gym, Map.of("action", "delete"))).get("status").asString()).isEqualTo("APPLIED");
        perform(owner, get("/api/gyms/" + gym), null).andExpect(status().isNotFound());
        perform(member, get("/api/gyms/" + gym), null).andExpect(status().isNotFound());
        perform(member, post("/api/gym-shares/preview"), Map.of("token", token)).andExpect(status().isNotFound());
        assertThat(jdbc.queryForObject("select count(*) from gym where id = ? and deleted_at is not null", Long.class, gym)).isOne();
        assertThat(jdbc.queryForObject("select count(*) from gym_member where gym_id = ?", Long.class, gym)).isZero();
        // Wiederholung des Löschens bestätigt nur
        assertThat(push(owner, community(gym, Map.of("action", "delete"))).get("status").asString()).isEqualTo("APPLIED");
    }

    private UUID homegym(TestUser owner) throws Exception {
        UUID gym = UUID.randomUUID();
        JsonNode created = push(owner, community(gym, Map.of("kind", "home", "name", "Homegym " + word(), "timeZone", "Europe/Berlin")));
        assertThat(created.get("status").asString()).as(created.toString()).isEqualTo("APPLIED");
        return gym;
    }

    private UUID publicGym(TestUser user) throws Exception {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("name", "Studio " + word());
        body.put("city", "Ort " + word());
        body.put("country", "DE");
        body.put("createDespiteDuplicates", true);
        return UUID.fromString(read(perform(user, post("/api/gyms"), body).andExpect(status().isCreated())).get("id").asString());
    }

    private UUID device(TestUser user, UUID gym, String name) throws Exception {
        Map<String, Object> model = new LinkedHashMap<>();
        model.put("name", name);
        model.put("typeId", "eq-machine");
        model.put("exerciseIds", List.of(ROW));
        UUID modelId = UUID.fromString(read(perform(user, post("/api/equipment-models"), model).andExpect(status().isCreated())).get("model").get("id").asString());
        return UUID.fromString(read(perform(user, post("/api/gyms/" + gym + "/equipment"), Map.of("modelId", modelId)).andExpect(status().isCreated())).get("id").asString());
    }

    private String share(TestUser owner, UUID gym, String permission, Instant expiresAt) throws Exception {
        return share(owner, gym, permission, expiresAt, UUID.randomUUID());
    }

    private String share(TestUser owner, UUID gym, String permission, Instant expiresAt, UUID id) throws Exception {
        String token = token();
        JsonNode result = push(owner, op("gym-share", id, "CREATE", shareFields(gym, hash(token), permission, expiresAt)));
        assertThat(result.get("status").asString()).as(result.toString()).isEqualTo("APPLIED");
        assertThat(result.get("server").has("tokenHash")).isFalse();
        return token;
    }

    private static Map<String, Object> shareFields(UUID gym, String hash, String permission, Instant expiresAt) {
        Map<String, Object> fields = new LinkedHashMap<>();
        fields.put("gymId", gym.toString());
        fields.put("tokenHash", hash);
        fields.put("permission", permission);
        fields.put("expiresAt", expiresAt == null ? null : expiresAt.toString());
        fields.put("revoked", false);
        return fields;
    }

    private static String token() {
        byte[] bytes = new byte[16];
        ThreadLocalRandom.current().nextBytes(bytes);
        return Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);
    }

    private static String hash(String token) throws Exception {
        return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(token.getBytes(StandardCharsets.UTF_8)));
    }

    private static String word() {
        StringBuilder word = new StringBuilder();
        for (int i = 0; i < 8; i++) {
            word.append((char) ('a' + ThreadLocalRandom.current().nextInt(26)));
        }
        return word.toString();
    }

    private static List<UUID> ids(JsonNode gyms) {
        List<UUID> ids = new ArrayList<>();
        gyms.forEach(gym -> ids.add(UUID.fromString(gym.get("id").asString())));
        return ids;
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

    private static Map<String, Object> community(UUID id, Map<String, Object> patch) {
        return op("gym", id, "COMMUNITY", patch);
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
}
