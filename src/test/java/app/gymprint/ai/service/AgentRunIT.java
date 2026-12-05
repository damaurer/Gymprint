package app.gymprint.ai.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.ai.AiTestSupport;
import app.gymprint.ai.domain.AgentRun;
import app.gymprint.ai.domain.AgentRunStatus;
import app.gymprint.ai.domain.AiModelConfig;
import app.gymprint.ai.domain.AiPurpose;
import app.gymprint.ai.domain.AiTask;
import app.gymprint.ai.domain.ChatMessage;
import app.gymprint.ai.domain.ChatMessageStatus;
import app.gymprint.ai.domain.ChatRole;
import app.gymprint.ai.domain.Conversation;
import app.gymprint.ai.repository.AgentRunRepository;
import app.gymprint.ai.repository.AiModelConfigRepository;
import app.gymprint.ai.repository.AiPlatformSettingRepository;
import app.gymprint.ai.repository.ChatMessageRepository;
import app.gymprint.ai.repository.ConversationRepository;
import app.gymprint.config.PhotonStubTestcontainer;
import app.gymprint.notification.service.PushSubscriptionService;
import app.gymprint.settings.domain.UserSettings;
import app.gymprint.settings.repository.UserSettingsRepository;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import com.sun.net.httpserver.HttpServer;
import io.micrometer.core.instrument.MeterRegistry;
import java.math.BigDecimal;
import java.net.InetSocketAddress;
import java.security.KeyPairGenerator;
import java.security.interfaces.ECPublicKey;
import java.security.spec.ECGenParameterSpec;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.Base64;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.MvcResult;

/**
 * Akzeptanzkriterien aus #98 gegen {@code ReplayChatModel} mit künstlichen Verzögerungen ({@code ai/replay/0100-*})
 * und den falschen Mistral (WireMock): Strom bis zum Client, Abriss und Wiederaufnahme, Push ohne Verbindung, ein Lauf
 * je Person, Kontingent, Warteschlange, Zeitlimit, Abbruch, gestörter Anbieter, ausgeschalteter Trainer, „Verlauf
 * leeren“, Aufbewahrung und Eigentümerprinzip. Die Testperson heißt „Test Person“: diese Wörter maskiert die
 * Anonymisierung, deshalb kommen sie in keiner Nachricht vor.
 */
@ExtendWith(OutputCaptureExtension.class)
class AgentRunIT extends AbstractRepositoryIT {

    private static final String FAST = "Beintraining schnell bitte";
    private static final String FAST_ANSWER = "Mach Kniebeugen und Ausfallschritte, je drei Sätze.";
    private static final String SLOW = "Beintraining langsam bitte";
    private static final String SLOW_ANSWER = "Langsam: Satz1 Satz2 Satz3 Satz4 Satz5 Satz6 Satz7 Satz8 Satz9 Satz10 Satz11 Satz12 Ende.";
    private static final String ENDLESS = "Beintraining endlos bitte";
    private static final String COMPLETIONS = "/v1/chat/completions";
    private static final List<String> MAPPINGS = new ArrayList<>();
    private static HttpServer pushServer;
    private static final AtomicInteger PUSHES = new AtomicInteger();

    @Autowired
    private AgentRunService service;

    @Autowired
    private app.gymprint.retention.RetentionJob retention;

    @Autowired
    private AiModelConfigRepository configs;

    @Autowired
    private AiPlatformSettingRepository platform;

    @Autowired
    private AgentRunRepository runs;

    @Autowired
    private ChatMessageRepository messages;

    @Autowired
    private ConversationRepository conversations;

    @Autowired
    private UserSettingsRepository userSettings;

    @Autowired
    private PushSubscriptionService pushSubscriptions;

    @Autowired
    private MeterRegistry meters;

    @Autowired
    private JdbcTemplate jdbc;

    @Autowired
    private app.gymprint.ai.repository.AiUsageStore usage;

    @Autowired
    private app.gymprint.account.service.UserProfileService profiles;

    @jakarta.persistence.PersistenceContext
    private jakarta.persistence.EntityManager entityManager;

    @BeforeAll
    static void startPushService() throws Exception {
        pushServer = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        pushServer.createContext("/push/", exchange -> {
            exchange.getRequestBody().readAllBytes();
            PUSHES.incrementAndGet();
            exchange.sendResponseHeaders(201, -1);
            exchange.close();
        });
        pushServer.start();
    }

    @AfterAll
    static void stop() throws Exception {
        pushServer.stop(0);
        for (String id : MAPPINGS) {
            PhotonStubTestcontainer.removeMapping(id);
        }
        MAPPINGS.clear();
    }

    @BeforeEach
    void replayActive() throws Exception {
        if (MAPPINGS.isEmpty()) {
            // Gestörter Anbieter: jede Anfrage mit einem Modell „broken-…“ scheitert mit 500
            MAPPINGS.add(
                PhotonStubTestcontainer.addMapping(
                    """
                    {"priority": 1, "request": {"method": "POST", "urlPath": "%s", "bodyPatterns": [{"contains": "\\"broken-"}]},
                     "response": {"status": 500, "fixedDelayMilliseconds": 200, "headers": {"Content-Type": "application/json"}, "body": "{\\"message\\":\\"down\\"}"}}
                    """.formatted(COMPLETIONS)
                )
            );
            // Strom wie bei Mistral (SSE), für den Kanarientest der Chat-Aufgabe
            MAPPINGS.add(
                PhotonStubTestcontainer.addMapping(
                    """
                    {"priority": 1, "request": {"method": "POST", "urlPath": "%s", "bodyPatterns": [{"contains": "\\"stream-chat-"}]},
                     "response": {"status": 200, "headers": {"Content-Type": "text/event-stream"}, "body": "%s"}}
                    """.formatted(COMPLETIONS, sse("Hallo ", "[Name]!"))
                )
            );
        }
        AiTestSupport.reset(tx, configs, platform);
        activate(10, 2, false);
    }

    // --- Strom, Speicherung, Wiederaufnahme --------------------------------------------------------------------------

    @Test
    void aMessageBecomesARunWhoseAnswerArrivesAsAStream() throws Exception {
        TestUser user = newUser();
        UUID conversation = UUID.randomUUID();
        AgentRunService.StartedRun started = send(user, conversation, FAST);
        Collector client = new Collector(false);
        service.subscribe(user.ownerId(), started.runId(), client, null);

        await().atMost(Duration.ofSeconds(10)).until(client::completed);

        assertThat(client.text()).isEqualTo(FAST_ANSWER);
        assertThat(client.types()).contains("token").last().isEqualTo("done");
        assertThat(client.ids()).isSorted().doesNotHaveDuplicates();
        AgentRun run = tx.execute(status -> runs.requireOwned(started.runId(), user.ownerId()));
        assertThat(run.getStatus()).isEqualTo(AgentRunStatus.DONE);
        assertThat(run.getFirstTokenMs()).isNotNull().isLessThan(3_000);
        assertThat(run.getIterations()).isEqualTo(1);
        assertThat(run.getCompletionTokens()).isPositive();
        ChatMessage answer = tx.execute(status -> messages.requireOwned(started.assistantMessageId(), user.ownerId()));
        assertThat(answer.getContent()).isEqualTo(FAST_ANSWER);
        assertThat(answer.getStatus()).isEqualTo(ChatMessageStatus.DONE);
        assertThat(answer.getRunId()).isEqualTo(started.runId());
        ChatMessage question = tx.execute(status -> messages.requireOwned(started.userMessageId(), user.ownerId()));
        assertThat(question.getRole()).isEqualTo(ChatRole.USER);
        assertThat(question.getContent()).isEqualTo(FAST);
        assertThat(meters.find("gymprint.ai.run.first-token").timer()).isNotNull();
        // Konversation und Nachrichten stehen in der Änderungsfolge (auf allen Geräten sichtbar)
        assertThat(syncChanges(user.ownerId(), "chat-message")).isGreaterThanOrEqualTo(3);
        assertThat(syncChanges(user.ownerId(), "conversation")).isGreaterThanOrEqualTo(1);
    }

    @Test
    void theStreamReachesTheClientOverHttpWithHeartbeatsAndHeaders() throws Exception {
        TestUser user = newUser();
        String body = mockMvc
            .perform(post("/api/ai/conversations/{id}/messages", UUID.randomUUID()).with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"text\":\"" + SLOW + "\"}"))
            .andExpect(status().isAccepted())
            .andExpect(jsonPath("$.runId").isNotEmpty())
            .andReturn()
            .getResponse()
            .getContentAsString();
        String runId = body.replaceAll(".*\"runId\":\"([^\"]+)\".*", "$1");

        MvcResult events = mockMvc
            .perform(get("/api/ai/runs/{id}/events", runId).with(user.login()).accept(MediaType.TEXT_EVENT_STREAM))
            .andExpect(status().isOk())
            .andExpect(header().string("X-Accel-Buffering", "no"))
            .andExpect(header().string("Cache-Control", org.hamcrest.Matchers.containsString("no-cache")))
            .andReturn();
        await().atMost(Duration.ofSeconds(15)).until(() -> events.getResponse().getContentAsString().contains("event:done"));

        String stream = events.getResponse().getContentAsString();
        assertThat(stream).contains("event:snapshot").contains("event:token").contains("id:").contains(":heartbeat");
        assertThat(stream).doesNotContain("event:debug");
    }

    @Test
    void aDroppedConnectionResumesWithTheMissedEventsAndAFreshOneGetsTheStoredState() {
        TestUser user = newUser();
        AgentRunService.StartedRun started = send(user, UUID.randomUUID(), SLOW);
        Collector first = new Collector(false);
        service.subscribe(user.ownerId(), started.runId(), first, null);
        await().atMost(Duration.ofSeconds(10)).until(() -> first.tokens() >= 3);
        // Verbindung bricht ab, der Lauf geht weiter
        service.unsubscribe(started.runId(), first);
        first.close();
        long lastSeen = first.lastId();
        String seen = first.text();

        await().atMost(Duration.ofSeconds(10)).until(() -> stored(user, started.assistantMessageId()).length() > seen.length());
        Collector resumed = new Collector(false);
        service.subscribe(user.ownerId(), started.runId(), resumed, lastSeen);
        Collector fresh = new Collector(false);
        service.subscribe(user.ownerId(), started.runId(), fresh, null);
        await().atMost(Duration.ofSeconds(10)).until(() -> resumed.completed() && fresh.completed());

        assertThat(seen + resumed.text()).as("verpasste Ereignisse lückenlos").isEqualTo(SLOW_ANSWER);
        assertThat(resumed.types()).doesNotContain("snapshot");
        assertThat(fresh.types().getFirst()).isEqualTo("snapshot");
        String snapshot = (String) fresh.events.getFirst().data().get("content");
        assertThat(snapshot).isNotEmpty();
        assertThat(snapshot + fresh.text()).isEqualTo(SLOW_ANSWER);

        // Nach dem Ende: gespeicherter Stand und abschließendes Ereignis
        Collector late = new Collector(false);
        service.subscribe(user.ownerId(), started.runId(), late, null);
        assertThat(late.types()).containsExactly("snapshot", "done");
        assertThat(late.events.getFirst().data()).containsEntry("content", SLOW_ANSWER).containsEntry("status", "done");
    }

    @Test
    void withoutAConnectedClientTheRunFinishesAndSendsAPush() throws Exception {
        TestUser user = newUser();
        registerDevice(user);
        int before = PUSHES.get();
        AgentRunService.StartedRun started = send(user, UUID.randomUUID(), FAST);

        await().atMost(Duration.ofSeconds(10)).until(() -> runStatus(user, started.runId()) == AgentRunStatus.DONE);
        await().atMost(Duration.ofSeconds(10)).until(() -> PUSHES.get() == before + 1);

        // Mit verbundenem Client kein Push
        AgentRunService.StartedRun watched = send(user, UUID.randomUUID(), SLOW);
        Collector client = new Collector(false);
        service.subscribe(user.ownerId(), watched.runId(), client, null);
        await().atMost(Duration.ofSeconds(10)).until(client::completed);
        Thread.sleep(500);
        assertThat(PUSHES.get()).isEqualTo(before + 1);

        // App mitten im Strom geschlossen (Verbindung weg, ohne Abmeldung): Lauf endet, Push kommt
        AgentRunService.StartedRun closed = send(user, UUID.randomUUID(), SLOW);
        Collector gone = new Collector(false);
        service.subscribe(user.ownerId(), closed.runId(), gone, null);
        await().atMost(Duration.ofSeconds(10)).until(() -> gone.tokens() >= 2);
        gone.close();
        await().atMost(Duration.ofSeconds(15)).until(() -> runStatus(user, closed.runId()) == AgentRunStatus.DONE);
        await().atMost(Duration.ofSeconds(10)).until(() -> PUSHES.get() == before + 2);
    }

    // --- Grenzen -----------------------------------------------------------------------------------------------------

    @Test
    void aSecondRunOfTheSamePersonIsRejectedUntilTheFirstIsDone() throws Exception {
        TestUser user = newUser();
        AgentRunService.StartedRun started = send(user, UUID.randomUUID(), SLOW);

        mockMvc
            .perform(post("/api/ai/conversations/{id}/messages", UUID.randomUUID()).with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"text\":\"" + FAST + "\"}"))
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.errorKey").value("error.ai.busy"))
            .andExpect(jsonPath("$.runId").value(started.runId().toString()));
        // Eine andere Person arbeitet unabhängig
        send(newUser(), UUID.randomUUID(), FAST);

        await().atMost(Duration.ofSeconds(10)).until(() -> runStatus(user, started.runId()) == AgentRunStatus.DONE);
        send(user, started.conversationId(), FAST);
    }

    @Test
    void theDailyQuotaRejectsWithTheTimeOfRelease() throws Exception {
        activate(2, 2, false);
        TestUser user = newUser();
        UUID conversation = UUID.randomUUID();
        for (int i = 0; i < 2; i++) {
            AgentRunService.StartedRun started = send(user, conversation, FAST);
            await().atMost(Duration.ofSeconds(10)).until(() -> runStatus(user, started.runId()) == AgentRunStatus.DONE);
        }

        mockMvc
            .perform(post("/api/ai/conversations/{id}/messages", conversation).with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"text\":\"" + FAST + "\"}"))
            .andExpect(status().isTooManyRequests())
            .andExpect(jsonPath("$.errorKey").value("error.ai.quotaExceeded"))
            .andExpect(jsonPath("$.resetAt").isNotEmpty())
            .andExpect(header().exists("Retry-After"));
        assertThat(jdbc.queryForObject("select runs from ai_usage_day where owner_id = ?", Integer.class, user.ownerId())).isEqualTo(2);
    }

    @Test
    void waitingRunsSeeTheirPositionAndStartInOrder() {
        activate(10, 1, false);
        TestUser first = newUser();
        TestUser second = newUser();
        TestUser third = newUser();
        AgentRunService.StartedRun running = send(first, UUID.randomUUID(), SLOW);
        AgentRunService.StartedRun waiting = send(second, UUID.randomUUID(), FAST);
        AgentRunService.StartedRun last = send(third, UUID.randomUUID(), FAST);
        Collector secondClient = new Collector(false);
        service.subscribe(second.ownerId(), waiting.runId(), secondClient, null);
        Collector thirdClient = new Collector(false);
        service.subscribe(third.ownerId(), last.runId(), thirdClient, null);

        assertThat(secondClient.positions()).first().isEqualTo(1);
        assertThat(thirdClient.positions()).first().isEqualTo(2);
        assertThat(runStatus(second, waiting.runId())).isEqualTo(AgentRunStatus.QUEUED);

        await().atMost(Duration.ofSeconds(20)).until(() -> secondClient.completed() && thirdClient.completed());
        assertThat(thirdClient.positions()).contains(1);
        AgentRun firstRun = tx.execute(status -> runs.requireOwned(running.runId(), first.ownerId()));
        AgentRun secondRun = tx.execute(status -> runs.requireOwned(waiting.runId(), second.ownerId()));
        assertThat(secondRun.getStartedAt()).isAfterOrEqualTo(firstRun.getFinishedAt());
    }

    @Test
    void theTimeLimitEndsTheRunWithErrorAndKeepsThePartialAnswer() {
        TestUser user = newUser();
        AgentRunService.StartedRun started = send(user, UUID.randomUUID(), ENDLESS);
        Collector client = new Collector(false);
        service.subscribe(user.ownerId(), started.runId(), client, null);

        await().atMost(Duration.ofSeconds(10)).until(client::completed);

        assertThat(client.types()).last().isEqualTo("error");
        assertThat(client.events.getLast().data()).containsEntry("reason", "timeout");
        AgentRun run = tx.execute(status -> runs.requireOwned(started.runId(), user.ownerId()));
        assertThat(run.getStatus()).isEqualTo(AgentRunStatus.ERROR);
        assertThat(run.getErrorKey()).isEqualTo("timeout");
        assertThat(Duration.between(run.getStartedAt(), run.getFinishedAt())).isLessThan(Duration.ofSeconds(5));
        ChatMessage answer = tx.execute(status -> messages.requireOwned(started.assistantMessageId(), user.ownerId()));
        assertThat(answer.getStatus()).isEqualTo(ChatMessageStatus.ERROR);
        assertThat(answer.getErrorKey()).isEqualTo("timeout");
        assertThat(answer.getContent()).startsWith("Wort1 ");
    }

    @Test
    void cancellingEndsTheRunAsCancelled() throws Exception {
        TestUser user = newUser();
        AgentRunService.StartedRun started = send(user, UUID.randomUUID(), SLOW);
        Collector client = new Collector(false);
        service.subscribe(user.ownerId(), started.runId(), client, null);
        await().atMost(Duration.ofSeconds(10)).until(() -> client.tokens() >= 2);

        mockMvc.perform(post("/api/ai/runs/{id}/cancel", started.runId()).with(user.login()).with(csrf())).andExpect(status().isNoContent());
        await().atMost(Duration.ofSeconds(10)).until(client::completed);

        assertThat(client.events.getLast().data()).containsEntry("status", "cancelled");
        assertThat(runStatus(user, started.runId())).isEqualTo(AgentRunStatus.CANCELLED);
        ChatMessage answer = tx.execute(status -> messages.requireOwned(started.assistantMessageId(), user.ownerId()));
        assertThat(answer.getStatus()).isEqualTo(ChatMessageStatus.DONE);
        assertThat(answer.getContent()).isNotEmpty().isNotEqualTo(SLOW_ANSWER);
        // Ein zweites Mal ändert nichts
        mockMvc.perform(post("/api/ai/runs/{id}/cancel", started.runId()).with(user.login()).with(csrf())).andExpect(status().isNoContent());
    }

    @Test
    void cancellingAWaitingRunReturnsTheQuota() {
        activate(10, 1, false);
        TestUser busy = newUser();
        TestUser user = newUser();
        send(busy, UUID.randomUUID(), SLOW);
        AgentRunService.StartedRun waiting = send(user, UUID.randomUUID(), FAST);

        service.cancel(user.ownerId(), waiting.runId());

        assertThat(runStatus(user, waiting.runId())).isEqualTo(AgentRunStatus.CANCELLED);
        assertThat(jdbc.queryForObject("select runs from ai_usage_day where owner_id = ?", Integer.class, user.ownerId())).isZero();
        ChatMessage answer = tx.execute(status -> messages.requireOwned(waiting.assistantMessageId(), user.ownerId()));
        assertThat(answer.getStatus()).isEqualTo(ChatMessageStatus.ERROR);
        assertThat(answer.getErrorKey()).isEqualTo("cancelled");
    }

    @Test
    void aRunEndedBeforeItStartsClosesTheStreamOfConnectedClients() {
        activate(10, 1, false);
        TestUser busy = newUser();
        TestUser user = newUser();
        AgentRunService.StartedRun running = send(busy, UUID.randomUUID(), SLOW);
        AgentRunService.StartedRun waiting = send(user, UUID.randomUUID(), FAST);
        Collector client = new Collector(false);
        service.subscribe(user.ownerId(), waiting.runId(), client, null);
        // Anderswo beendet, während er noch wartet (z. B. Abbruch zwischen Speichern und Einreihen)
        jdbc.update("update agent_run set status = 'cancelled', finished_at = now() where id = ?", waiting.runId());

        await().atMost(Duration.ofSeconds(20)).until(() -> runStatus(busy, running.runId()) == AgentRunStatus.DONE);
        await().atMost(Duration.ofSeconds(5)).until(client::completed);

        assertThat(client.types()).last().isEqualTo("done");
        assertThat(client.events.getLast().data()).containsEntry("status", "cancelled");
    }

    // --- Anbieter, Schalter ------------------------------------------------------------------------------------------

    @Test
    void aFailingProviderEndsRunsQuicklyAndTheRestOfTheAppAnswers(CapturedOutput output) throws Exception {
        AiTestSupport.activate(tx, entityManager, configs, AiPurpose.CHAT, new AiModelConfig.Settings("mistral", "broken-" + UUID.randomUUID(), AiTestSupport.KEY_REF, "test", 128_000, new BigDecimal("0.30"), 8, 10, 2, false));
        TestUser user = newUser();
        // Drei Fehlschläge öffnen den Ausfallschutz (failure-threshold im Profil test)
        for (int i = 0; i < 3; i++) {
            AgentRunService.StartedRun started = send(user, UUID.randomUUID(), "Bitte um einen Rat " + i);
            AtomicBoolean answered = new AtomicBoolean();
            // Während der Lauf beim Anbieter hängt, antwortet die übrige App sofort
            long before = System.nanoTime();
            mockMvc.perform(get("/api/push/vapid-public-key").with(user.login())).andExpect(status().isOk());
            answered.set(Duration.ofNanos(System.nanoTime() - before).toMillis() < 1_000);
            assertThat(answered).isTrue();
            await().atMost(Duration.ofSeconds(10)).until(() -> runStatus(user, started.runId()) == AgentRunStatus.ERROR);
            assertThat(inTx(() -> runs.requireOwned(started.runId(), user.ownerId())).getErrorKey()).isEqualTo("provider_error");
        }
        int sent = PhotonStubTestcontainer.countRequests(COMPLETIONS);
        AgentRunService.StartedRun rejected = send(user, UUID.randomUUID(), "Bitte um einen Rat 4");
        await().atMost(Duration.ofSeconds(5)).until(() -> runStatus(user, rejected.runId()) == AgentRunStatus.ERROR);

        AgentRun run = tx.execute(status -> runs.requireOwned(rejected.runId(), user.ownerId()));
        assertThat(run.getErrorKey()).isEqualTo("provider_failing");
        assertThat(PhotonStubTestcontainer.countRequests(COMPLETIONS)).as("offener Ausfallschutz sendet nichts").isEqualTo(sent);
        assertThat(jdbc.queryForObject("select runs from ai_usage_day where owner_id = ?", Integer.class, user.ownerId())).as("abgelehnter Lauf zählt nicht").isEqualTo(3);
        assertThat(output.getAll()).doesNotContain("Bitte um einen Rat");
    }

    @Test
    void aFailedRunOfAnAdministratorKeepsItsDebugData() throws Exception {
        // #103: gerade ein gescheiterter Lauf braucht die Debug-Ansicht; die gesendete anonymisierte Fassung bleibt
        AiTestSupport.activate(tx, entityManager, configs, AiPurpose.CHAT, new AiModelConfig.Settings("mistral", "broken-" + UUID.randomUUID(), AiTestSupport.KEY_REF, "test", 128_000, new BigDecimal("0.30"), 8, 10, 2, true));
        TestUser user = newUser();
        AgentRunService.StartedRun started = service.send(user.ownerId(), UUID.randomUUID(), "Bitte um einen Rat für Test Person", true);
        await().atMost(Duration.ofSeconds(10)).until(() -> runStatus(user, started.runId()) == AgentRunStatus.ERROR);

        AgentRun run = inTx(() -> runs.requireOwned(started.runId(), user.ownerId()));
        assertThat(run.getErrorKey()).isEqualTo("provider_error");
        assertThat(run.getDebug()).contains("\"kind\":\"request\"", "Bitte um einen Rat").doesNotContain("Test Person");
    }

    @Test
    void theChatStreamOverMistralIsAnonymized() throws Exception {
        String model = "stream-chat-" + UUID.randomUUID();
        AiTestSupport.activate(tx, entityManager, configs, AiPurpose.CHAT, new AiModelConfig.Settings("mistral", model, AiTestSupport.KEY_REF, "test", 128_000, new BigDecimal("0.30"), 8, 10, 2, false));
        TestUser user = newUser();
        AgentRunService.StartedRun started = send(user, UUID.randomUUID(), "Hallo, ich bin Test Person, schreib an mail@example.org oder +49 170 1234567.");
        Collector client = new Collector(false);
        service.subscribe(user.ownerId(), started.runId(), client, null);
        await().atMost(Duration.ofSeconds(10)).until(client::completed);

        assertThat(client.text()).isEqualTo("Hallo [Name]!");
        List<String> sent = PhotonStubTestcontainer.requestBodies(COMPLETIONS).stream().filter(body -> body.contains(model)).toList();
        assertThat(sent).hasSize(1);
        assertThat(sent.getFirst()).contains("\"stream\":true").doesNotContain("Test Person").doesNotContain("mail@example.org").doesNotContain("1234567");
        assertThat(inTx(() -> runs.requireOwned(started.runId(), user.ownerId())).getPromptTokens()).isEqualTo(12);
    }

    @Test
    void nothingIsCreatedWhenTheCoachIsOff() throws Exception {
        TestUser user = newUser();
        tx.executeWithoutResult(status -> {
            UserSettings settings = new UserSettings(user.ownerId());
            settings.changeAiEnabled(false);
            userSettings.save(settings);
        });
        int before = PhotonStubTestcontainer.countRequests(COMPLETIONS);

        mockMvc
            .perform(post("/api/ai/conversations/{id}/messages", UUID.randomUUID()).with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"text\":\"" + FAST + "\"}"))
            .andExpect(status().isServiceUnavailable())
            .andExpect(jsonPath("$.reason").value("user_disabled"));

        assertThat(inTx(() -> runs.findAllByOwnerIdOrderByQueuedAtAscIdAsc(user.ownerId()))).isEmpty();
        assertThat(inTx(() -> conversations.countByOwnerId(user.ownerId()))).isZero();
        assertThat(PhotonStubTestcontainer.countRequests(COMPLETIONS)).isEqualTo(before);

        TestUser other = newUser();
        tx.executeWithoutResult(status -> platform.findById(app.gymprint.ai.domain.AiPlatformSetting.ID).orElseThrow().changeCoachEnabled(false));
        mockMvc
            .perform(post("/api/ai/conversations/{id}/messages", UUID.randomUUID()).with(other.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"text\":\"" + FAST + "\"}"))
            .andExpect(status().isServiceUnavailable())
            .andExpect(jsonPath("$.reason").value("globally_disabled"));
        assertThat(inTx(() -> runs.findAllByOwnerIdOrderByQueuedAtAscIdAsc(other.ownerId()))).isEmpty();
    }

    @Test
    void debugEventsOnlyForAdministratorsWhenAllowed() {
        activate(10, 2, true);
        TestUser user = newUser();
        // Lauf eines Administrators (#103: Rolle und Freigabe prüft der Server beim Absenden)
        AgentRunService.StartedRun started = service.send(user.ownerId(), UUID.randomUUID(), SLOW, true);
        Collector admin = new Collector(true);
        Collector person = new Collector(false);
        service.subscribe(user.ownerId(), started.runId(), admin, null);
        service.subscribe(user.ownerId(), started.runId(), person, null);
        await().atMost(Duration.ofSeconds(10)).until(() -> admin.completed() && person.completed());

        assertThat(admin.types()).contains("debug");
        assertThat(person.types()).doesNotContain("debug");
        assertThat(inTx(() -> runs.requireOwned(started.runId(), user.ownerId())).getDebug()).contains("Beintraining langsam");
    }

    // --- Verlauf, Aufbewahrung, Eigentümer ---------------------------------------------------------------------------

    @Test
    void clearingTheHistoryRemovesConversationMessagesAndRuns() throws Exception {
        TestUser user = newUser();
        AgentRunService.StartedRun started = send(user, UUID.randomUUID(), FAST);
        await().atMost(Duration.ofSeconds(10)).until(() -> runStatus(user, started.runId()) == AgentRunStatus.DONE);
        AgentRunService.StartedRun busy = send(user, UUID.randomUUID(), SLOW);

        mockMvc.perform(delete("/api/ai/conversations/{id}", busy.conversationId()).with(user.login()).with(csrf())).andExpect(status().isConflict());
        expectNotFoundForOtherUser(delete("/api/ai/conversations/{id}", started.conversationId()));
        mockMvc.perform(delete("/api/ai/conversations/{id}", started.conversationId()).with(user.login()).with(csrf())).andExpect(status().isNoContent());

        assertThat(inTx(() -> conversations.existsByIdAndOwnerId(started.conversationId(), user.ownerId()))).isFalse();
        assertThat(inTx(() -> messages.existsByIdAndOwnerId(started.assistantMessageId(), user.ownerId()))).isFalse();
        assertThat(inTx(() -> runs.existsByIdAndOwnerId(started.runId(), user.ownerId()))).isFalse();
        assertThat(jdbc.queryForObject("select count(*) from sync_change where owner_id = ? and entity = 'chat-message' and kind = 'DELETED'", Integer.class, user.ownerId())).isEqualTo(2);

        await().atMost(Duration.ofSeconds(10)).until(() -> runStatus(user, busy.runId()) == AgentRunStatus.DONE);
        mockMvc.perform(delete("/api/ai/conversations").with(user.login()).with(csrf())).andExpect(status().isNoContent());
        assertThat(inTx(() -> conversations.countByOwnerId(user.ownerId()))).isZero();
    }

    @Test
    void runsToolCallsAndDebugDataOlderThan90DaysAreDeleted() {
        activate(10, 2, true);
        TestUser user = newUser();
        // Lauf eines Administrators mit Debug-Daten (#103)
        AgentRunService.StartedRun old = service.send(user.ownerId(), UUID.randomUUID(), FAST, true);
        await().atMost(Duration.ofSeconds(10)).until(() -> runStatus(user, old.runId()) == AgentRunStatus.DONE);
        assertThat(inTx(() -> runs.requireOwned(old.runId(), user.ownerId())).getDebug()).isNotBlank();
        LocalDate oldDay = LocalDate.now().minusDays(120);
        jdbc.update("insert into daily_counter (day, name, value) values (?, 'test.old', 1) on conflict do nothing", java.sql.Date.valueOf(oldDay));
        jdbc.update("insert into daily_counter (day, name, value) values (?, 'test.recent', 1) on conflict do nothing", java.sql.Date.valueOf(LocalDate.now()));
        AgentRunService.StartedRun recent = send(user, UUID.randomUUID(), FAST);
        await().atMost(Duration.ofSeconds(10)).until(() -> runStatus(user, recent.runId()) == AgentRunStatus.DONE);
        UUID tool = UUID.randomUUID();
        jdbc.update(
            "insert into tool_invocation (id, version, created_at, updated_at, owner_id, message_id, tool_name, success) values (?, 0, ?, ?, ?, ?, 'get_plans', true)",
            tool,
            java.sql.Timestamp.from(Instant.now().minus(Duration.ofDays(91))),
            java.sql.Timestamp.from(Instant.now()),
            user.ownerId(),
            old.assistantMessageId()
        );
        jdbc.update("update agent_run set created_at = ? where id = ?", java.sql.Timestamp.from(Instant.now().minus(Duration.ofDays(91))), old.runId());

        retention.run(app.gymprint.retention.RetentionPolicy.Cadence.DAILY);

        assertThat(inTx(() -> runs.existsByIdAndOwnerId(old.runId(), user.ownerId()))).isFalse();
        assertThat(inTx(() -> runs.existsByIdAndOwnerId(recent.runId(), user.ownerId()))).isTrue();
        assertThat(jdbc.queryForObject("select count(*) from tool_invocation where id = ?", Integer.class, tool)).isZero();
        // Kennzahlen-Tage (#103): dieselbe Frist
        assertThat(jdbc.queryForObject("select count(*) from daily_counter where name = 'test.old'", Integer.class)).isZero();
        assertThat(jdbc.queryForObject("select count(*) from daily_counter where name = 'test.recent'", Integer.class)).isOne();
        // Die Konversation bleibt bis „Verlauf leeren“
        assertThat(inTx(() -> messages.existsByIdAndOwnerId(old.assistantMessageId(), user.ownerId()))).isTrue();
    }

    @Test
    void runsInterruptedByARestartEndWithError() {
        UUID owner = newOwner();
        UUID conversation = UUID.randomUUID();
        UUID message = UUID.randomUUID();
        UUID runId = UUID.randomUUID();
        tx.executeWithoutResult(status -> {
            conversations.saveAndFlush(new Conversation(conversation, owner, Instant.now()));
            ChatMessage answer = new ChatMessage(message, owner, conversation, ChatRole.ASSISTANT, Instant.now());
            answer.assignRun(runId);
            answer.changeContent("Halb fer");
            messages.saveAndFlush(answer);
            AgentRun run = new AgentRun(runId, owner, conversation, message, AiTask.CHAT, AgentRun.PRIORITY_CHAT, Instant.now());
            run.start(Instant.now());
            runs.saveAndFlush(run);
        });

        service.recoverInterrupted();

        AgentRun run = tx.execute(status -> runs.requireOwned(runId, owner));
        assertThat(run.getStatus()).isEqualTo(AgentRunStatus.ERROR);
        assertThat(run.getErrorKey()).isEqualTo("interrupted");
        ChatMessage answer = tx.execute(status -> messages.requireOwned(message, owner));
        assertThat(answer.getStatus()).isEqualTo(ChatMessageStatus.ERROR);
        assertThat(answer.getContent()).isEqualTo("Halb fer");
    }

    @Test
    void aWaitingRunInterruptedByARestartReturnsTheQuota() {
        UUID owner = newOwner();
        UUID conversation = UUID.randomUUID();
        UUID message = UUID.randomUUID();
        UUID runId = UUID.randomUUID();
        Instant queued = Instant.now();
        tx.executeWithoutResult(status -> {
            conversations.saveAndFlush(new Conversation(conversation, owner, queued));
            ChatMessage answer = new ChatMessage(message, owner, conversation, ChatRole.ASSISTANT, queued);
            answer.assignRun(runId);
            messages.saveAndFlush(answer);
            runs.saveAndFlush(new AgentRun(runId, owner, conversation, message, AiTask.CHAT, AgentRun.PRIORITY_CHAT, queued));
        });
        ZoneId zone = profiles.timeZone(owner) == null ? AiUsage.ZONE : profiles.timeZone(owner);
        LocalDate day = LocalDate.ofInstant(queued, zone);
        assertThat(usage.reserve(owner, day, 10, queued)).isTrue();

        service.recoverInterrupted();

        AgentRunStatus ended = tx.execute(status -> runs.requireOwned(runId, owner).getStatus());
        assertThat(ended).isEqualTo(AgentRunStatus.ERROR);
        assertThat(usage.runs(owner, day)).isZero();
    }

    @Test
    void otherPeopleGet404ForRunsAndConversations() throws Exception {
        TestUser user = newUser();
        AgentRunService.StartedRun started = send(user, UUID.randomUUID(), FAST);

        expectNotFoundForOtherUser(get("/api/ai/runs/{id}/events", started.runId()));
        expectNotFoundForOtherUser(post("/api/ai/runs/{id}/cancel", started.runId()));
        await().atMost(Duration.ofSeconds(10)).until(() -> runStatus(user, started.runId()) == AgentRunStatus.DONE);
        expectNotFoundForOtherUser(post("/api/ai/conversations/{id}/messages", started.conversationId()).contentType(MediaType.APPLICATION_JSON).content("{\"text\":\"" + FAST + "\"}"));
        mockMvc
            .perform(post("/api/ai/conversations/{id}/messages", UUID.randomUUID()).with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"text\":\"  \"}"))
            .andExpect(status().isBadRequest());
    }

    // --- Hilfen ------------------------------------------------------------------------------------------------------

    private void activate(int quota, int concurrency, boolean debug) {
        AiTestSupport.activate(tx, entityManager, configs, AiPurpose.CHAT, new AiModelConfig.Settings("replay", "fixtures", null, "local", 32_000, new BigDecimal("0.20"), 8, quota, concurrency, debug));
    }

    private <T> T inTx(java.util.function.Supplier<T> work) {
        return tx.execute(status -> work.get());
    }

    private AgentRunService.StartedRun send(TestUser user, UUID conversation, String text) {
        return service.send(user.ownerId(), conversation, text);
    }

    private AgentRunStatus runStatus(TestUser user, UUID runId) {
        return tx.execute(status -> runs.requireOwned(runId, user.ownerId()).getStatus());
    }

    private String stored(TestUser user, UUID messageId) {
        return tx.execute(status -> {
            entityManager.clear();
            return messages.requireOwned(messageId, user.ownerId()).getContent();
        });
    }

    private int syncChanges(UUID owner, String entity) {
        return jdbc.queryForObject("select count(*) from sync_change where owner_id = ? and entity = ?", Integer.class, owner, entity);
    }

    private void registerDevice(TestUser user) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("EC");
        generator.initialize(new ECGenParameterSpec("secp256r1"));
        ECPublicKey key = (ECPublicKey) generator.generateKeyPair().getPublic();
        byte[] raw = new byte[65];
        raw[0] = 4;
        copy(key.getW().getAffineX(), raw, 1);
        copy(key.getW().getAffineY(), raw, 33);
        byte[] auth = new byte[16];
        new java.security.SecureRandom().nextBytes(auth);
        String endpoint = "http://127.0.0.1:" + pushServer.getAddress().getPort() + "/push/" + UUID.randomUUID();
        pushSubscriptions.register(
            user.ownerId(),
            new PushSubscriptionService.Registration(null, endpoint, b64(raw), b64(auth), "Laptop", "linux", "de", null)
        );
    }

    private static void copy(java.math.BigInteger value, byte[] target, int offset) {
        byte[] bytes = value.toByteArray();
        int start = Math.max(0, bytes.length - 32);
        int length = bytes.length - start;
        System.arraycopy(bytes, start, target, offset + 32 - length, length);
    }

    private static String b64(byte[] bytes) {
        return Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);
    }

    /** Antwort als Strom im Format von Mistral, mit Tokens im letzten Teil. */
    private static String sse(String... parts) {
        StringBuilder body = new StringBuilder();
        for (int i = 0; i < parts.length; i++) {
            boolean last = i == parts.length - 1;
            String chunk =
                "{\"id\":\"c\",\"object\":\"chat.completion.chunk\",\"created\":1,\"model\":\"m\",\"choices\":[{\"index\":0,\"delta\":{\"role\":\"assistant\",\"content\":\"" +
                parts[i] +
                "\"},\"finish_reason\":" +
                (last ? "\"stop\"" : "null") +
                "}]" +
                (last ? ",\"usage\":{\"prompt_tokens\":12,\"completion_tokens\":3,\"total_tokens\":15}" : "") +
                "}";
            body.append("data: ").append(chunk).append("\n\n");
        }
        body.append("data: [DONE]\n\n");
        return body.toString().replace("\\", "\\\\").replace("\"", "\\\"").replace("\n", "\\n");
    }

    /** Ein Client, der alle Ereignisse mitschreibt. */
    static final class Collector implements RunSubscriber {

        final List<RunEvent> events = new CopyOnWriteArrayList<>();
        private final boolean admin;
        private volatile boolean completed;
        private volatile boolean open = true;

        Collector(boolean admin) {
            this.admin = admin;
        }

        @Override
        public boolean offer(RunEvent event) {
            if (!open) {
                return false;
            }
            events.add(event);
            return true;
        }

        @Override
        public boolean heartbeat() {
            return open;
        }

        @Override
        public boolean connected() {
            return open;
        }

        @Override
        public void complete() {
            completed = true;
        }

        @Override
        public boolean admin() {
            return admin;
        }

        void close() {
            open = false;
        }

        boolean completed() {
            return completed;
        }

        List<String> types() {
            return events.stream().map(RunEvent::type).toList();
        }

        List<Long> ids() {
            return events.stream().filter(event -> !event.type().equals(RunEvent.QUEUED)).map(RunEvent::id).toList();
        }

        long tokens() {
            return events.stream().filter(event -> event.type().equals(RunEvent.TOKEN)).count();
        }

        long lastId() {
            return events.getLast().id();
        }

        List<Integer> positions() {
            return events.stream().filter(event -> event.type().equals(RunEvent.QUEUED)).map(event -> (Integer) event.data().get("position")).toList();
        }

        String text() {
            return events.stream().filter(event -> event.type().equals(RunEvent.TOKEN)).map(event -> (String) event.data().get("text")).reduce("", String::concat);
        }
    }
}
