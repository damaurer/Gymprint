package app.gymprint.rival;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.account.data.ImportMode;
import app.gymprint.account.data.ImportResult;
import app.gymprint.account.data.UserDataDocument;
import app.gymprint.account.data.UserDataRegistry;
import app.gymprint.rival.repository.RivalProfileRepository;
import app.gymprint.rival.service.RivalAccessPolicy;
import app.gymprint.rival.service.RivalStatus;
import app.gymprint.sync.service.SyncFeedService;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import java.time.Instant;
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

/** Akzeptanzkriterien aus #115 auf dem Server: Einwilligung, neue Fassung, Pausieren, Widerruf, Vorschau, Datenvertrag. */
class RivalIT extends AbstractRepositoryIT {

    private static final String ENTITY = "rival-profile";

    @Autowired
    private JsonMapper json;

    @Autowired
    private JdbcTemplate jdbc;

    @Autowired
    private RivalAccessPolicy access;

    @Autowired
    private RivalProfileRepository profiles;

    @Autowired
    private SyncFeedService feed;

    @Autowired
    private UserDataRegistry registry;

    @Test
    void withoutConsentEveryActionOfTheModuleIsRejected() throws Exception {
        TestUser user = newUser();
        assertThat(access.status(user.ownerId())).isEqualTo(RivalStatus.NONE);
        assertThat(access.isActive(user.ownerId())).isFalse();

        mockMvc.perform(get("/api/rivals").with(user.login())).andExpect(status().isForbidden()).andExpect(jsonPath("$.errorKey").value("error.rival.consentRequired"));
        // Kein Profil ohne Einwilligung: weder anlegen noch ändern über die Warteschlange
        assertThat(errorKey(push(user, op(user.ownerId(), "UPDATE", Map.of("active", true))))).isEqualTo("error.rival.consentRequired");
        assertThat(errorKey(push(user, op(user.ownerId(), "CREATE", Map.of("active", true))))).isEqualTo("error.sync.operationNotAllowed");
        assertThat(profiles.findByIdAndOwnerId(user.ownerId(), user.ownerId())).isEmpty();
        // Widerruf ohne Einwilligung: ohne Wirkung
        mockMvc.perform(post("/api/rivals/consent/revoke").with(user.login()).with(csrf())).andExpect(status().isNoContent());
        // Ohne Einwilligung in die Datenschutzhinweise wie jede Fachschnittstelle gesperrt
        mockMvc.perform(get("/api/rivals/preview").with(newUserWithoutConsent().login())).andExpect(status().isForbidden()).andExpect(jsonPath("$.errorKey").value("error.privacy.consentRequired"));
    }

    @Test
    void consentTurnsTheModeOnOnlyInTheCurrentVersion() throws Exception {
        TestUser user = newUser();
        consent(user, access.consentVersion() + 1, true).andExpect(status().isConflict()).andExpect(jsonPath("$.errorKey").value("error.rival.consentOutdated"));
        consent(user, 0, true).andExpect(status().isBadRequest());

        consent(user, access.consentVersion(), false)
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.status").value("active"))
            .andExpect(jsonPath("$.active").value(true))
            .andExpect(jsonPath("$.shareValues").value(false))
            .andExpect(jsonPath("$.consentVersion").value(access.consentVersion()));
        assertThat(access.isActive(user.ownerId())).isTrue();
        mockMvc.perform(get("/api/rivals").with(user.login())).andExpect(status().isOk()).andExpect(jsonPath("$.status").value("active")).andExpect(jsonPath("$.rivals").value(0));

        // Der Stand kommt auf alle Geräte; Einwilligung und Ausschluss nur zum Lesen
        var change = feed.changes(user.ownerId(), 0, null).changes().stream().filter(c -> c.entity().equals(ENTITY)).reduce((first, second) -> second).orElseThrow();
        JsonNode state = json.valueToTree(change.data());
        assertThat(state.get("consentVersion").asInt()).isEqualTo(access.consentVersion());
        assertThat(state.get("excludedAt").isNull()).isTrue();
        assertThat(errorKey(push(user, op(user.ownerId(), "UPDATE", Map.of("consentVersion", 7))))).isEqualTo("error.sync.unknownField");

        // Einstellungen über die Warteschlange; ungültige Werte und fremde IDs
        JsonNode changed = push(user, op(user.ownerId(), "UPDATE", Map.of("hideDetails", true, "quietFrom", "22:00", "quietTo", "07:00", "shareValues", true)));
        assertThat(changed.get("status").asString()).as(changed.toString()).isEqualTo("APPLIED");
        assertThat(changed.get("server").get("quietFrom").asString()).isEqualTo("22:00");
        assertThat(errorKey(push(user, op(user.ownerId(), "UPDATE", Map.of("quietFrom", "24:00"))))).isEqualTo("error.validation");
        assertThat(errorKey(push(user, op(user.ownerId(), "UPDATE", field("hideDetails", null))))).isEqualTo("error.validation");
        assertThat(errorKey(push(user, op(user.ownerId(), "DELETE", null)))).isEqualTo("error.sync.operationNotAllowed");
        TestUser other = newUser();
        assertThat(errorKey(push(other, op(user.ownerId(), "UPDATE", Map.of("active", false))))).isEqualTo("error.notFound");
    }

    @Test
    void pausingKeepsEverythingAndOnlyStopsTheMode() throws Exception {
        TestUser user = newUser();
        consent(user, access.consentVersion(), true).andExpect(status().isOk());

        JsonNode paused = push(user, op(user.ownerId(), "UPDATE", Map.of("active", false)));
        assertThat(paused.get("server").get("active").asBoolean()).isFalse();
        assertThat(access.status(user.ownerId())).isEqualTo(RivalStatus.PAUSED);
        assertThat(access.isActive(user.ownerId())).isFalse();
        // Verlauf und Einstellungen bleiben zugänglich, Einwilligung bleibt bestehen
        mockMvc.perform(get("/api/rivals").with(user.login())).andExpect(status().isOk()).andExpect(jsonPath("$.status").value("paused"));
        assertThat(access.canRead(user.ownerId(), user.ownerId())).isTrue();
        assertThat(push(user, op(user.ownerId(), "UPDATE", Map.of("shareValues", false))).get("status").asString()).isEqualTo("APPLIED");

        assertThat(push(user, op(user.ownerId(), "UPDATE", Map.of("active", true))).get("server").get("active").asBoolean()).isTrue();
        assertThat(access.isActive(user.ownerId())).isTrue();
        // Ein älteres „aus“ eines anderen Geräts verliert gegen das neuere „an“
        JsonNode older = push(user, op(user.ownerId(), "UPDATE", Map.of("active", false), Instant.now().minusSeconds(120)));
        assertThat(older.get("discardedFields")).extracting(JsonNode::asString).containsExactly("active");
    }

    @Test
    void aNewConsentVersionLetsTheModeRestUntilAgreed() throws Exception {
        TestUser user = newUser();
        consent(user, access.consentVersion(), true).andExpect(status().isOk());
        // Die Person hat einer älteren Fassung zugestimmt (die Fassung ist inzwischen gestiegen)
        jdbc.update("update rival_profile set consent_version = ? where id = ?", access.consentVersion() - 1, user.ownerId());

        assertThat(access.status(user.ownerId())).isEqualTo(RivalStatus.OUTDATED);
        assertThat(access.isActive(user.ownerId())).isFalse();
        mockMvc.perform(get("/api/rivals").with(user.login())).andExpect(status().isConflict()).andExpect(jsonPath("$.errorKey").value("error.rival.consentOutdated"));
        assertThat(errorKey(push(user, op(user.ownerId(), "UPDATE", Map.of("active", true))))).isEqualTo("error.rival.consentOutdated");
        // Ausschalten geht immer
        assertThat(push(user, op(user.ownerId(), "UPDATE", Map.of("active", false))).get("status").asString()).isEqualTo("APPLIED");

        consent(user, access.consentVersion(), true).andExpect(status().isOk()).andExpect(jsonPath("$.status").value("active"));
        assertThat(access.isActive(user.ownerId())).isTrue();
    }

    @Test
    void revokingEndsTheModeAndDeletesTheConsent() throws Exception {
        TestUser user = newUser();
        consent(user, access.consentVersion(), true).andExpect(status().isOk());
        push(user, op(user.ownerId(), "UPDATE", Map.of("quietFrom", "22:00", "quietTo", "07:00")));

        mockMvc.perform(post("/api/rivals/consent/revoke").with(user.login()).with(csrf())).andExpect(status().isNoContent());
        var profile = profiles.findByIdAndOwnerId(user.ownerId(), user.ownerId()).orElseThrow();
        assertThat(profile.getConsentVersion()).isNull();
        assertThat(profile.getConsentedAt()).isNull();
        assertThat(profile.isActive()).isFalse();
        assertThat(access.status(user.ownerId())).isEqualTo(RivalStatus.NONE);
        assertThat(access.canRead(user.ownerId(), user.ownerId())).isFalse();
        mockMvc.perform(get("/api/rivals").with(user.login())).andExpect(status().isForbidden());
        // Für neue Verbindungen braucht es eine neue Einwilligung; einschalten über die Warteschlange geht nicht
        assertThat(errorKey(push(user, op(user.ownerId(), "UPDATE", Map.of("active", true))))).isEqualTo("error.rival.consentRequired");
        consent(user, access.consentVersion(), true).andExpect(status().isOk()).andExpect(jsonPath("$.status").value("active"));
    }

    @Test
    void excludedPersonsCanNeitherConsentNorTurnOn() throws Exception {
        TestUser user = newUser();
        consent(user, access.consentVersion(), true).andExpect(status().isOk());
        jdbc.update("update rival_profile set excluded_at = now(), excluded_reason = 'Test' where id = ?", user.ownerId());

        assertThat(access.status(user.ownerId())).isEqualTo(RivalStatus.EXCLUDED);
        assertThat(access.isActive(user.ownerId())).isFalse();
        mockMvc.perform(get("/api/rivals").with(user.login())).andExpect(status().isForbidden()).andExpect(jsonPath("$.errorKey").value("error.rival.excluded"));
        consent(user, access.consentVersion(), true).andExpect(status().isForbidden()).andExpect(jsonPath("$.errorKey").value("error.rival.excluded"));
        assertThat(errorKey(push(user, op(user.ownerId(), "UPDATE", Map.of("hideDetails", true))))).isEqualTo("error.rival.excluded");
        assertThat(push(user, op(user.ownerId(), "UPDATE", Map.of("active", false))).get("status").asString()).isEqualTo("APPLIED");

        // Widerrufen geht auch nach einem Ausschluss (Art. 7 Abs. 3 DSGVO); der Ausschluss bleibt
        mockMvc.perform(post("/api/rivals/consent/revoke").with(user.login()).with(csrf())).andExpect(status().isNoContent());
        assertThat(jdbc.queryForObject("select consent_version from rival_profile where id = ?", Integer.class, user.ownerId())).isNull();
        assertThat(access.status(user.ownerId())).isEqualTo(RivalStatus.EXCLUDED);
    }

    @Test
    void previewShowsTheRealNameAndTheOwnFormButNeverTheSex() throws Exception {
        TestUser user = newUser();
        String neutral = mockMvc.perform(get("/api/rivals/preview").with(user.login())).andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        JsonNode preview = json.readTree(neutral);
        assertThat(preview.get("reaction").asString()).isEqualTo("Heute bist du vorn!");
        assertThat(preview.get("sender").asString()).isEqualTo("Sam");
        assertThat(preview.has("name")).isTrue();

        push(user, Map.of("idempotencyKey", UUID.randomUUID(), "entity", "fitness-profile", "id", user.ownerId(), "op", "CREATE", "patch", Map.of("sex", "female"), "clientTs", Instant.now()));
        String female = mockMvc.perform(get("/api/rivals/preview").with(user.login())).andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        assertThat(json.readTree(female).get("reaction").asString()).isEqualTo("Heute bist du die Stärkere!");
        assertThat(json.readTree(female).get("form").asString()).isEqualTo("Form: weiblich, aus deinem Fitnessprofil");
        String english = mockMvc.perform(get("/api/rivals/preview").param("language", "en").with(user.login())).andReturn().getResponse().getContentAsString();
        assertThat(json.readTree(english).get("reaction").asString()).isEqualTo("You're the stronger one today!");
        // Kein Feld und kein Wert verrät das Geschlecht (NFA-14)
        for (String body : List.of(neutral, female, english)) {
            assertThat(json.readTree(body).propertyNames()).containsExactlyInAnyOrder("name", "sender", "reaction", "form");
            assertThat(body).doesNotContain("\"female\"", "\"FEMALE\"", "\"sex\"");
        }
        mockMvc.perform(get("/api/rivals/preview").param("language", "fr").with(user.login())).andExpect(status().isBadRequest());
        String consented = consent(user, access.consentVersion(), true).andReturn().getResponse().getContentAsString();
        assertThat(consented).doesNotContain("female", "FEMALE", "sex");
    }

    @Test
    void dataContractExportsTheProfileAndImportsOnlySettings() throws Exception {
        TestUser user = newUser();
        consent(user, access.consentVersion(), false).andExpect(status().isOk());
        push(user, op(user.ownerId(), "UPDATE", Map.of("hideDetails", true, "quietFrom", "21:30", "quietTo", "06:45")));

        UserDataDocument document = registry.export(user.ownerId());
        JsonNode exported = json.valueToTree(document.sections()).get("rival").get("rivalProfile").get(0);
        assertThat(exported.get("consentVersion").asInt()).isEqualTo(access.consentVersion());
        assertThat(exported.get("quietFrom").asString()).isEqualTo("21:30");
        assertThat(registry.count(user.ownerId())).containsEntry("rival", 1L);

        // Import bei einer anderen Person: Einstellungen ja, Einwilligung und Modus nie
        TestUser other = newUser();
        Map<String, ImportResult> results = byS(registry.importData(other.ownerId(), document, ImportMode.APPLY));
        assertThat(results.get("rival").created()).isEqualTo(1);
        var imported = profiles.findByIdAndOwnerId(other.ownerId(), other.ownerId()).orElseThrow();
        assertThat(imported.getConsentVersion()).isNull();
        assertThat(imported.isActive()).isFalse();
        assertThat(imported.isHideDetails()).isTrue();
        assertThat(imported.getQuietTo()).isEqualTo("06:45");
        assertThat(access.status(other.ownerId())).isEqualTo(RivalStatus.NONE);
        // Erneut: vorhanden und gleich
        assertThat(byS(registry.importData(other.ownerId(), document, ImportMode.APPLY)).get("rival").existing()).isEqualTo(1);

        registry.deleteAll(user.ownerId());
        assertThat(profiles.findByIdAndOwnerId(user.ownerId(), user.ownerId())).isEmpty();
    }

    private static Map<String, ImportResult> byS(List<ImportResult> results) {
        Map<String, ImportResult> bySection = new LinkedHashMap<>();
        results.forEach(result -> bySection.put(result.section(), result));
        return bySection;
    }

    private org.springframework.test.web.servlet.ResultActions consent(TestUser user, int version, boolean shareValues) throws Exception {
        return mockMvc.perform(
            post("/api/rivals/consent")
                .with(user.login())
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content(json.writeValueAsString(Map.of("version", version, "shareValues", shareValues)))
        );
    }

    private static Map<String, Object> field(String name, Object value) {
        Map<String, Object> patch = new LinkedHashMap<>();
        patch.put(name, value);
        return patch;
    }

    private static String errorKey(JsonNode result) {
        return result.get("errorKey") == null ? null : result.get("errorKey").asString();
    }

    private static Map<String, Object> op(UUID id, String type, Map<String, Object> patch) {
        return op(id, type, patch, Instant.now());
    }

    private static Map<String, Object> op(UUID id, String type, Map<String, Object> patch, Instant clientTs) {
        Map<String, Object> op = new LinkedHashMap<>();
        op.put("idempotencyKey", UUID.randomUUID());
        op.put("entity", ENTITY);
        op.put("id", id);
        op.put("op", type);
        if (patch != null) {
            op.put("patch", patch);
        }
        op.put("clientTs", clientTs);
        return op;
    }

    private JsonNode push(TestUser user, Map<String, Object> operation) throws Exception {
        String body = mockMvc
            .perform(post("/api/sync/push").with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(Map.of("operations", List.of(operation)))))
            .andExpect(status().isOk())
            .andReturn()
            .getResponse()
            .getContentAsString();
        return json.readTree(body).get("results").get(0);
    }
}
