package app.gymprint.ai;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.oidcLogin;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.ai.domain.AiPurpose;
import app.gymprint.ai.repository.AiModelConfigRepository;
import app.gymprint.ai.repository.AiPlatformSettingRepository;
import app.gymprint.security.AuthoritiesConstants;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import com.jayway.jsonpath.JsonPath;
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.test.web.servlet.request.RequestPostProcessor;

/**
 * KI-Konfiguration in der Administration (#96, FA-ADM-02): je Zweck anlegen, „Verbindung testen“, erst danach
 * aktivieren, Umschalten, globaler Schalter, Änderungsprotokoll; der API-Schlüssel erscheint nie.
 */
class AiAdminIT extends AbstractRepositoryIT {

    private static final String BASE = "/api/admin/ai";

    @Autowired
    private AiModelConfigRepository configs;

    @Autowired
    private AiPlatformSettingRepository platform;

    private TestUser admin;

    @BeforeEach
    void setUp() {
        AiTestSupport.reset(tx, configs, platform);
        admin = newUser();
    }

    @Test
    void onlyAdminsConfigureTheAi() throws Exception {
        mockMvc.perform(get(BASE).with(newUser().login())).andExpect(status().isForbidden());
        mockMvc.perform(get(BASE)).andExpect(status().isUnauthorized());
        mockMvc
            .perform(post(BASE + "/configs").with(newUser().login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(create("chat", replay())))
            .andExpect(status().isForbidden());
        mockMvc.perform(get("/api/admin/overview").with(admin(admin))).andExpect(jsonPath("$.areas[?(@.key == 'ai')]").exists());
    }

    @Test
    void activationNeedsAPassedConnectionTestAndReplacesThePreviousConfiguration() throws Exception {
        String first = id(createConfig("chat", replay()).andExpect(status().isCreated()).andExpect(jsonPath("$.tested").value(false)));

        activate(first).andExpect(status().isConflict()).andExpect(jsonPath("$.errorKey").value("error.ai.notTested"));

        mockMvc
            .perform(post(BASE + "/configs/{id}/test", first).with(admin(admin)).with(csrf()))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.passed").value(true))
            .andExpect(jsonPath("$.checks[0].check").value("reachable"))
            .andExpect(jsonPath("$.checks[0].status").value("passed"))
            .andExpect(jsonPath("$.checks[0].durationMs").isNumber())
            .andExpect(jsonPath("$.checks[1].check").value("tool_call"))
            .andExpect(jsonPath("$.checks[1].status").value("passed"))
            .andExpect(jsonPath("$.checks[2].check").value("structured_output"))
            .andExpect(jsonPath("$.checks[2].status").value("passed"))
            .andExpect(jsonPath("$.checks[3].check").value("anonymization"))
            .andExpect(jsonPath("$.checks[3].status").value("passed"))
            .andExpect(jsonPath("$.config.tested").value(true));

        activate(first).andExpect(status().isOk()).andExpect(jsonPath("$.active").value(true));

        // Eine zweite Konfiguration für denselben Zweck löst die erste ab
        String second = id(createConfig("chat", replay().replace("\"fixtures\"", "\"fixtures-2\"")));
        mockMvc.perform(post(BASE + "/configs/{id}/test", second).with(admin(admin)).with(csrf())).andExpect(jsonPath("$.passed").value(true));
        activate(second).andExpect(jsonPath("$.active").value(true));
        mockMvc
            .perform(get(BASE).with(admin(admin)))
            .andExpect(jsonPath("$.configs[?(@.id == '" + first + "')].active").value(false))
            .andExpect(jsonPath("$.configs[?(@.id == '" + second + "')].active").value(true))
            .andExpect(jsonPath("$.log[?(@.action == 'ai.config.activate')]").exists());

        // Die aktive darf nur Felder ändern, die den Test nicht berühren
        long version = version(second);
        change(second, version, replay().replace("\"fixtures\"", "\"fixtures-2\"").replace("\"dailyQuota\":10", "\"dailyQuota\":25")).andExpect(status().isOk()).andExpect(jsonPath("$.dailyQuota").value(25));
        change(second, version(second), replay().replace("\"fixtures\"", "\"other\"")).andExpect(status().isConflict()).andExpect(jsonPath("$.errorKey").value("error.ai.activeNeedsTest"));

        // Aktive lassen sich nicht löschen, andere schon
        mockMvc.perform(delete(BASE + "/configs/{id}", second).param("version", Long.toString(version(second))).with(admin(admin)).with(csrf())).andExpect(status().isConflict());
        mockMvc.perform(delete(BASE + "/configs/{id}", first).param("version", Long.toString(version(first))).with(admin(admin)).with(csrf())).andExpect(status().isNoContent());
    }

    @Test
    void changingTestedFieldsInvalidatesTheTest() throws Exception {
        String id = id(createConfig("voice", replay()));
        mockMvc.perform(post(BASE + "/configs/{id}/test", id).with(admin(admin)).with(csrf())).andExpect(jsonPath("$.passed").value(true));
        change(id, version(id), replay().replace("\"temperature\":0.2", "\"temperature\":0.7")).andExpect(jsonPath("$.tested").value(false));
        activate(id).andExpect(status().isConflict()).andExpect(jsonPath("$.errorKey").value("error.ai.notTested"));
    }

    @Test
    void theKeyItselfNeverAppears() throws Exception {
        String body = mistral("GYMPRINT_AI_KEY_TEST");
        String created = createConfig("chat", body)
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.apiKeyRef").value("GYMPRINT_AI_KEY_TEST"))
            .andExpect(jsonPath("$.apiKeyPresent").value(true))
            .andReturn()
            .getResponse()
            .getContentAsString();
        assertThat(created).doesNotContain(AiTestSupport.KEY_VALUE);
        String overview = mockMvc.perform(get(BASE).with(admin(admin))).andReturn().getResponse().getContentAsString();
        assertThat(overview).doesNotContain(AiTestSupport.KEY_VALUE).doesNotContain("GYMPRINT_AI_KEY_TEST\",\"detail");

        // Nur Referenzen mit GYMPRINT_AI_KEY_; andere Geheimnisse lassen sich nicht ansprechen
        createConfig("chat", mistral("GYMPRINT_OIDC_CLIENT_SECRET")).andExpect(status().isBadRequest()).andExpect(jsonPath("$.errorKey").value("error.ai.keyReferenceInvalid"));

        // Fehlt der Wert im Geheimnisspeicher, scheitert schon die Erreichbarkeit, ohne Aufruf
        String missing = id(createConfig("chat", mistral("GYMPRINT_AI_KEY_MISSING")).andExpect(jsonPath("$.apiKeyPresent").value(false)));
        mockMvc
            .perform(post(BASE + "/configs/{id}/test", missing).with(admin(admin)).with(csrf()))
            .andExpect(jsonPath("$.passed").value(false))
            .andExpect(jsonPath("$.checks[0].status").value("failed"))
            .andExpect(jsonPath("$.checks[0].errorKey").value("error.ai.keyMissing"))
            .andExpect(jsonPath("$.checks[1].status").value("skipped"));
    }

    @Test
    void everyPurposeCanBeConfigured() throws Exception {
        // #253 brachte equipment_photo, die Anfrage ließ aber nur chat und voice zu (400 error.field.pattern)
        for (AiPurpose purpose : AiPurpose.values()) {
            createConfig(purpose.wire(), replay()).andExpect(status().isCreated()).andExpect(jsonPath("$.purpose").value(purpose.wire()));
        }
    }

    @Test
    void unknownProvidersAndRegionsAreRejected() throws Exception {
        createConfig("chat", replay().replace("\"replay\"", "\"openai\"")).andExpect(status().isBadRequest()).andExpect(jsonPath("$.errorKey").value("error.ai.providerUnknown"));
        createConfig("chat", replay().replace("\"local\"", "\"us\"")).andExpect(status().isBadRequest()).andExpect(jsonPath("$.errorKey").value("error.ai.regionUnknown"));
        createConfig("other", replay()).andExpect(status().isBadRequest()).andExpect(jsonPath("$.errorKey").value("error.ai.purposeUnknown"));
        createConfig("chat", replay().replace("\"temperature\":0.2", "\"temperature\":3")).andExpect(status().isBadRequest());
    }

    @Test
    void theGlobalSwitchIsLogged() throws Exception {
        mockMvc
            .perform(put(BASE + "/coach").with(admin(admin)).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"enabled\":false}"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.enabled").value(false));
        mockMvc
            .perform(get(BASE).with(admin(admin)))
            .andExpect(jsonPath("$.coachEnabled").value(false))
            .andExpect(jsonPath("$.log[0].action").value("ai.coach.disable"))
            .andExpect(jsonPath("$.providers[?(@.key == 'replay')].allowed").value(true))
            .andExpect(jsonPath("$.today[?(@.purpose == 'chat')]").exists());
        mockMvc.perform(put(BASE + "/coach").with(admin(admin)).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"enabled\":true}")).andExpect(jsonPath("$.enabled").value(true));
    }

    @Test
    void unknownConfigurationsAreNotFound() throws Exception {
        mockMvc.perform(post(BASE + "/configs/{id}/test", UUID.randomUUID()).with(admin(admin)).with(csrf())).andExpect(status().isNotFound());
    }

    // --- Hilfen ---

    private static String replay() {
        return """
            {"provider":"replay","model":"fixtures","apiKeyRef":null,"region":"local","contextWindow":32000,"temperature":0.2,
             "maxIterations":8,"dailyQuota":10,"concurrency":2,"debugAllowed":false}""";
    }

    private static String mistral(String keyRef) {
        return """
            {"provider":"mistral","model":"mistral-medium-3-5","apiKeyRef":"%s","region":"test","contextWindow":128000,"temperature":0.3,
             "maxIterations":8,"dailyQuota":10,"concurrency":2,"debugAllowed":false}""".formatted(keyRef);
    }

    private static String create(String purpose, String config) {
        return "{\"purpose\":\"" + purpose + "\",\"config\":" + config + "}";
    }

    private ResultActions createConfig(String purpose, String config) throws Exception {
        return mockMvc.perform(post(BASE + "/configs").with(admin(admin)).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(create(purpose, config)));
    }

    private ResultActions change(String id, long version, String config) throws Exception {
        return mockMvc.perform(
            put(BASE + "/configs/{id}", id).with(admin(admin)).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"version\":" + version + ",\"config\":" + config + "}")
        );
    }

    private ResultActions activate(String id) throws Exception {
        return mockMvc.perform(
            post(BASE + "/configs/{id}/activate", id).with(admin(admin)).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"version\":" + version(id) + "}")
        );
    }

    private long version(String id) {
        return configs.findById(UUID.fromString(id)).orElseThrow().getVersion();
    }

    private static String id(ResultActions result) throws Exception {
        return JsonPath.read(result.andReturn().getResponse().getContentAsString(), "$.id");
    }

    private static RequestPostProcessor admin(TestUser user) {
        return oidcLogin()
            .idToken(token -> token.subject(user.subject()).claim("preferred_username", "test-" + user.subject()))
            .authorities(new SimpleGrantedAuthority(AuthoritiesConstants.USER), new SimpleGrantedAuthority(AuthoritiesConstants.ADMIN));
    }
}
