package app.gymprint.ai.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.oidcLogin;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.ai.AiTestSupport;
import app.gymprint.ai.domain.AgentRun;
import app.gymprint.ai.domain.AgentRunStatus;
import app.gymprint.ai.domain.AiModelConfig;
import app.gymprint.ai.domain.AiPurpose;
import app.gymprint.ai.repository.AgentRunRepository;
import app.gymprint.ai.repository.AiModelConfigRepository;
import app.gymprint.ai.repository.AiPlatformSettingRepository;
import app.gymprint.security.AuthoritiesConstants;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import com.jayway.jsonpath.JsonPath;
import java.math.BigDecimal;
import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.request.RequestPostProcessor;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Debug-Ansicht des Trainers und Liste fremder Läufe (#103, FA-AI-17): Debug-Daten entstehen nur bei Freigabe in der
 * Konfiguration und mit ROLE_ADMIN, zeigen je Iteration die anonymisierte Anfrage, rohe Ausgabe und Tokens, enthalten
 * nie Originale oder Prüfdaten der Anonymisierung und sind nur für die Person abrufbar, die den Lauf gestartet hat. Die
 * Liste der Läufe in der Administration enthält nur technische Angaben.
 */
class CoachDebugIT extends AbstractRepositoryIT {

    private static final String FAST = "Beintraining schnell bitte";
    private static final String EMAIL = "quirinus.zabelkamp@kanarien.example";
    private static final String PHONE = "+49 151 99887766";

    @Autowired
    private AiModelConfigRepository configs;

    @Autowired
    private AiPlatformSettingRepository platform;

    @Autowired
    private AgentRunRepository runs;

    @Autowired
    private JdbcTemplate jdbc;

    @Autowired
    private JsonMapper json;

    @jakarta.persistence.PersistenceContext
    private jakarta.persistence.EntityManager entityManager;

    @BeforeEach
    void replayActive() {
        AiTestSupport.reset(tx, configs, platform);
        activate(true);
    }

    @Test
    void anAdministratorSeesTheAnonymizedIterationsOfTheOwnAnswer() throws Exception {
        TestUser admin = newUser();
        mockMvc.perform(get("/api/ai/debug").with(admin(admin))).andExpect(status().isOk()).andExpect(jsonPath("$.available").value(true));
        Started started = send(admin(admin), FAST + ", erreichbar unter " + EMAIL + " oder " + PHONE);
        await().atMost(Duration.ofSeconds(10)).until(() -> runStatus(admin, started.runId()) == AgentRunStatus.DONE);

        String body = mockMvc
            .perform(get("/api/ai/messages/{id}/debug", started.messageId()).with(admin(admin)))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.format").value(AgentRunService.DEBUG_FORMAT))
            .andExpect(jsonPath("$.toolMode").value("native"))
            .andExpect(jsonPath("$.stop").value("done"))
            .andExpect(jsonPath("$.iterations").value(1))
            .andReturn()
            .getResponse()
            .getContentAsString();
        JsonNode debug = json.readTree(body);
        assertThat(debug.get("trace").valueStream().map(entry -> entry.get("kind").asString())).containsSubsequence("request", "completion");
        JsonNode request = debug.get("trace").valueStream().filter(entry -> "request".equals(entry.get("kind").asString())).findFirst().orElseThrow();
        assertThat(request.get("iteration").asInt()).isEqualTo(1);
        assertThat(request.get("content").asString()).contains("Beintraining schnell");
        JsonNode completion = debug.get("trace").valueStream().filter(entry -> "completion".equals(entry.get("kind").asString())).findFirst().orElseThrow();
        assertThat(completion.get("content").asString()).contains("Kniebeugen");
        assertThat(completion.get("durationMs").isNumber()).isTrue();
        assertThat(completion.get("completionTokens").isNumber()).isTrue();
        // Keine Originale und keine Prüfdaten der Anonymisierung (Zuordnung der Platzhalter, IDs, Angaben zur Person)
        assertThat(body)
            .doesNotContain(EMAIL, PHONE, "Test Person", admin.ownerId().toString(), started.conversationId().toString(), started.messageId().toString(), started.runId().toString());
    }

    @Test
    void withoutReleaseOrRoleNoDebugDataIsCreatedOrShown() throws Exception {
        TestUser person = newUser();
        Started own = send(person.login(), FAST);
        await().atMost(Duration.ofSeconds(10)).until(() -> runStatus(person, own.runId()) == AgentRunStatus.DONE);
        AgentRun run = run(person, own.runId());
        assertThat(run.isDebugEnabled()).isFalse();
        assertThat(run.getDebug()).isNull();
        mockMvc.perform(get("/api/ai/debug").with(person.login())).andExpect(jsonPath("$.available").value(false));
        mockMvc.perform(get("/api/ai/messages/{id}/debug", own.messageId()).with(person.login())).andExpect(status().isNotFound());

        // Debug in der Konfiguration aus: auch ein Administrator schreibt keine Debug-Daten
        activate(false);
        TestUser admin = newUser();
        mockMvc.perform(get("/api/ai/debug").with(admin(admin))).andExpect(jsonPath("$.available").value(false));
        Started off = send(admin(admin), FAST);
        await().atMost(Duration.ofSeconds(10)).until(() -> runStatus(admin, off.runId()) == AgentRunStatus.DONE);
        assertThat(run(admin, off.runId()).getDebug()).isNull();
        mockMvc.perform(get("/api/ai/messages/{id}/debug", off.messageId()).with(admin(admin))).andExpect(status().isNotFound());
    }

    @Test
    void debugDataOfOthersIsNotReachableThroughAnyApi() throws Exception {
        TestUser admin = newUser();
        Started started = send(admin(admin), FAST);
        await().atMost(Duration.ofSeconds(10)).until(() -> runStatus(admin, started.runId()) == AgentRunStatus.DONE);
        mockMvc.perform(get("/api/ai/messages/{id}/debug", started.messageId()).with(admin(admin))).andExpect(status().isOk());

        // Ein zweiter Administrator und eine Person ohne Rolle: 404 wie bei fremden Daten
        mockMvc.perform(get("/api/ai/messages/{id}/debug", started.messageId()).with(admin(newUser()))).andExpect(status().isNotFound());
        mockMvc.perform(get("/api/ai/messages/{id}/debug", started.messageId()).with(newUser().login())).andExpect(status().isNotFound());
        // Ohne Rolle sieht auch die eigene Anmeldung die Daten nicht
        mockMvc.perform(get("/api/ai/messages/{id}/debug", started.messageId()).with(admin.login())).andExpect(status().isNotFound());
        // Freigabe später entzogen: die gespeicherten Daten erscheinen nicht mehr
        activate(false);
        mockMvc.perform(get("/api/ai/messages/{id}/debug", started.messageId()).with(admin(admin))).andExpect(status().isNotFound());

        // Die Liste der Läufe zeigt keine Inhalte, keine Person und keine IDs
        String list = mockMvc.perform(get("/api/admin/ai/runs").with(admin(newUser()))).andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        String ref = AgentRunAdminService.ref(started.runId().toString());
        assertThat(list).contains(ref).doesNotContain(admin.ownerId().toString(), started.runId().toString(), started.messageId().toString(), "Kniebeugen", "Beintraining", "debug\":{");
        JsonNode entry = json.readTree(list).valueStream().filter(node -> ref.equals(node.get("ref").asString())).findFirst().orElseThrow();
        assertThat(entry.propertyNames()).containsExactlyInAnyOrder(
            "ref",
            "queuedAt",
            "purpose",
            "status",
            "errorKey",
            "iterations",
            "tools",
            "toolErrors",
            "queueWaitMs",
            "durationMs",
            "firstTokenMs",
            "promptTokens",
            "completionTokens"
        );
        assertThat(entry.get("purpose").asString()).isEqualTo("chat");
        assertThat(entry.get("status").asString()).isEqualTo("done");
        mockMvc.perform(get("/api/admin/ai/runs").with(newUser().login())).andExpect(status().isForbidden());
    }

    @Test
    void toolNamesAndErrorCodesAppearWithoutArgumentsOrResults() throws Exception {
        TestUser admin = newUser();
        Started started = send(admin(admin), FAST);
        await().atMost(Duration.ofSeconds(10)).until(() -> runStatus(admin, started.runId()) == AgentRunStatus.DONE);
        jdbc.update(
            "insert into tool_invocation (id, version, created_at, updated_at, owner_id, message_id, tool_name, arguments, result, success) values (?, 0, now(), now(), ?, ?, 'generate_workout_plan', ?, ?, false)",
            UUID.randomUUID(),
            admin.ownerId(),
            started.messageId(),
            "{\"goal\":\"Geheimes Ziel\"}",
            "{\"error\":\"too_few_exercises\",\"hint\":\"Geheimer Hinweis\"}"
        );
        String list = mockMvc.perform(get("/api/admin/ai/runs").with(admin(admin))).andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        String ref = AgentRunAdminService.ref(started.runId().toString());
        JsonNode entry = json.readTree(list).valueStream().filter(node -> ref.equals(node.get("ref").asString())).findFirst().orElseThrow();
        assertThat(entry.get("tools").toString()).isEqualTo("[\"generate_workout_plan\"]");
        assertThat(entry.get("toolErrors").toString()).isEqualTo("[\"too_few_exercises\"]");
        assertThat(list).doesNotContain("Geheim");
    }

    @Test
    void theExportContainsTheOwnDebugData() throws Exception {
        TestUser admin = newUser();
        Started started = send(admin(admin), FAST);
        await().atMost(Duration.ofSeconds(10)).until(() -> runStatus(admin, started.runId()) == AgentRunStatus.DONE);
        String export = mockMvc.perform(get("/api/account/export").with(admin.login())).andReturn().getResponse().getContentAsString();
        assertThat(export).contains("\"debug\":{\"format\":" + AgentRunService.DEBUG_FORMAT);
    }

    // --- Hilfen ------------------------------------------------------------------------------------------------------

    private record Started(UUID conversationId, UUID messageId, UUID runId) {}

    private Started send(RequestPostProcessor login, String text) throws Exception {
        UUID conversation = UUID.randomUUID();
        String body = mockMvc
            .perform(
                post("/api/ai/conversations/{id}/messages", conversation)
                    .with(login)
                    .with(csrf())
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(json.writeValueAsString(java.util.Map.of("text", text)))
            )
            .andExpect(status().isAccepted())
            .andReturn()
            .getResponse()
            .getContentAsString();
        return new Started(
            conversation,
            UUID.fromString(JsonPath.read(body, "$.assistantMessageId")),
            UUID.fromString(JsonPath.read(body, "$.runId"))
        );
    }

    private AgentRunStatus runStatus(TestUser user, UUID runId) {
        return run(user, runId).getStatus();
    }

    private AgentRun run(TestUser user, UUID runId) {
        return tx.execute(state -> {
            entityManager.clear();
            return runs.requireOwned(runId, user.ownerId());
        });
    }

    private void activate(boolean debug) {
        AiTestSupport.activate(tx, entityManager, configs, AiPurpose.CHAT, new AiModelConfig.Settings("replay", "fixtures", null, "local", 32_000, new BigDecimal("0.20"), 8, 100, 4, debug));
    }

    private static RequestPostProcessor admin(TestUser user) {
        return oidcLogin()
            .idToken(token -> token.subject(user.subject()).claim("preferred_username", "test-" + user.subject()))
            .authorities(new SimpleGrantedAuthority(AuthoritiesConstants.USER), new SimpleGrantedAuthority(AuthoritiesConstants.ADMIN));
    }
}
