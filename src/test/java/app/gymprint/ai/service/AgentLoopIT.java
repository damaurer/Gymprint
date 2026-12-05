package app.gymprint.ai.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.ai.AiTestSupport;
import app.gymprint.ai.domain.AgentRun;
import app.gymprint.ai.domain.AgentRunStatus;
import app.gymprint.ai.domain.AiModelConfig;
import app.gymprint.ai.domain.AiPurpose;
import app.gymprint.ai.domain.ChatMessage;
import app.gymprint.ai.domain.ToolInvocation;
import app.gymprint.ai.repository.AgentRunRepository;
import app.gymprint.ai.repository.AiModelConfigRepository;
import app.gymprint.ai.repository.AiPlatformSettingRepository;
import app.gymprint.ai.repository.ChatMessageRepository;
import app.gymprint.ai.repository.ToolInvocationRepository;
import app.gymprint.exercise.domain.Exercise;
import app.gymprint.plan.service.CoachPlanService;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CopyOnWriteArrayList;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.http.MediaType;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Agentenschleife mit Werkzeugen (#99) gegen {@code ReplayChatModel} ({@code ai/replay/0101-agent-tools.json}):
 * Wissensfrage, Verlauf (auch leer, FA-AI-05), Statistik, Übung hinzufügen und fehlende anlegen, doppelter Aufruf,
 * Kontextbudget, fremde ID, Höchstzahl der Schritte, Textprotokoll (Tags, Zaun, bloßes JSON, {@code <|im_end|>},
 * ungültig), Chips und gespeicherte Werkzeugaufrufe. Die Wörter „Test“ und „Person“ maskiert die Anonymisierung,
 * deshalb kommen sie in keiner Nachricht vor.
 */
@ExtendWith(OutputCaptureExtension.class)
class AgentLoopIT extends AbstractRepositoryIT {

    @Autowired
    private AgentRunService service;

    @Autowired
    private AiModelConfigRepository configs;

    @Autowired
    private AiPlatformSettingRepository platform;

    @Autowired
    private AgentRunRepository runs;

    @Autowired
    private ChatMessageRepository messages;

    @Autowired
    private ToolInvocationRepository invocations;

    @Autowired
    private CoachPlanService plans;

    @Autowired
    private ChatMessageSyncHandler chatMessages;

    @Autowired
    private JsonMapper json;

    @jakarta.persistence.PersistenceContext
    private jakarta.persistence.EntityManager entityManager;

    @BeforeEach
    void replayActive() {
        AiTestSupport.reset(tx, configs, platform);
        activate(32_000, 8, false);
    }

    @Test
    void aKnowledgeQuestionIsAnsweredWithoutTools() {
        Finished run = run(newUser(), "Wie oft Waden trainieren?");
        assertThat(run.content).isEqualTo("Zwei bis drei Einheiten pro Woche reichen für die Waden.");
        assertThat(run.client.types()).doesNotContain(RunEvent.TOOL_STARTED, RunEvent.TOOL_FINISHED);
        assertThat(run.run.getIterations()).isEqualTo(1);
        assertThat(run.invocations).isEmpty();
    }

    @Test
    void aCodeBlockWithoutAToolIsPartOfTheNativeAnswer() {
        Finished run = run(newUser(), "Wie sieht ein Satz als JSON aus?");
        assertThat(run.content).isEqualTo("So könnte ein Satz aussehen:\n```json\n{\"reps\": 10, \"weightKg\": 60}\n```\nDanach 90 Sekunden Pause.");
        assertThat(run.client.text()).isEqualTo(run.content);
        assertThat(run.run.getIterations()).isEqualTo(1);
        assertThat(run.invocations).isEmpty();
    }

    @Test
    void anEmptyHistoryIsReadAndNothingIsInvented(CapturedOutput output) {
        Finished run = run(newUser(), "Wie lief mein letztes Training?");
        assertThat(run.content).isEqualTo("Du hast noch kein Training abgeschlossen. Starte heute mit einer kurzen Einheit!");
        assertThat(run.run.getStatus()).isEqualTo(AgentRunStatus.DONE);
        assertThat(run.run.getIterations()).isEqualTo(2);
        // Chips: gestartet und fertig mit Name, Text und Erfolg; danach erst die Antwort
        RunEvent started = run.client.first(RunEvent.TOOL_STARTED);
        assertThat(started.data()).containsEntry("name", "get_workout_history").containsEntry("label", "Trainingsverlauf gelesen");
        RunEvent finished = run.client.first(RunEvent.TOOL_FINISHED);
        assertThat(finished.data()).containsEntry("name", "get_workout_history").containsEntry("success", true);
        assertThat(run.client.types()).containsSubsequence(RunEvent.TOOL_STARTED, RunEvent.TOOL_FINISHED, RunEvent.TOKEN, RunEvent.DONE);
        assertThat(run.invocations).singleElement().satisfies(invocation -> {
            assertThat(invocation.getToolName()).isEqualTo("get_workout_history");
            assertThat(invocation.getMessageId()).isEqualTo(run.message.getId());
            assertThat(invocation.isSuccess()).isTrue();
            assertThat(invocation.getArguments()).contains("\"limit\":3");
            assertThat(invocation.getResult()).contains("Do not invent");
            assertThat(invocation.getDurationMs()).isNotNull();
        });
        assertThat(output.getAll()).doesNotContain("Do not invent", "Wie lief mein letztes Training");
    }

    @Test
    void theStatisticsQuestionUsesGetStatistics() {
        Finished run = run(newUser(), "Wie lief Bankdrücken letzte drei Monate?");
        assertThat(run.content).isEqualTo("In den letzten drei Monaten hast du beim Bankdrücken zugelegt.");
        assertThat(run.invocations).singleElement().satisfies(invocation -> {
            assertThat(invocation.getToolName()).isEqualTo("get_statistics");
            assertThat(invocation.isSuccess()).as(invocation.getResult()).isTrue();
            assertThat(invocation.getResult()).contains("\"id\":\"ex-bench-press\"");
        });
    }

    @Test
    void aMissingExerciseIsCreatedAndAddedToTheNamedPlan() throws Exception {
        TestUser user = newUser();
        pushPlan(user, "Schulter Tag");
        Finished run = run(user, "Pack Face Pulls in meinen Plan");
        // Platzhalter P1 kommt in der Antwort als Name des Plans zurück
        assertThat(run.content).isEqualTo("Erledigt: Face Pulls am Seil stehen jetzt in Schulter Tag.");
        assertThat(run.client.all(RunEvent.TOOL_FINISHED)).extracting(event -> event.data().get("name"), event -> event.data().get("success")).containsExactly(
            org.assertj.core.groups.Tuple.tuple("get_existing_plans", true),
            org.assertj.core.groups.Tuple.tuple("add_exercise_to_plan", true)
        );
        assertThat(run.invocations).extracting(ToolInvocation::getToolName).containsExactly("get_existing_plans", "add_exercise_to_plan");
        assertThat(run.invocations.get(1).getArguments()).contains("\"planId\":\"P1\"").doesNotContain(planIds(user).getFirst().toString());
        CoachPlanService.PlanOverview plan = tx.execute(status -> plans.overview(user.ownerId()).getFirst());
        assertThat(plan.exerciseIds()).hasSize(2);
        assertThat(plan.exerciseIds().getLast()).isNotEqualTo(Exercise.libraryId("ex-bench-press"));
    }

    @Test
    void aRepeatedCallGetsAHintAndTheThirdEndsTheLoop() {
        Finished run = run(newUser(), "Zeig meine Ernährung immer wieder");
        assertThat(run.content).startsWith("Ich habe diese Daten bereits mit denselben Angaben gelesen.");
        assertThat(run.run.getIterations()).isEqualTo(3);
        // nur der erste Aufruf läuft wirklich, der zweite bekommt den Hinweis, der dritte beendet
        assertThat(run.client.all(RunEvent.TOOL_STARTED)).hasSize(1);
        assertThat(run.invocations).hasSize(1);
        assertThat(run.run.getStatus()).isEqualTo(AgentRunStatus.DONE);
    }

    @Test
    void theContextBudgetStopsBeforeTheNextIteration() {
        activate(1_000, 8, true);
        Finished run = run(newUser(), "Knappes Budget Verlauf bitte");
        // die erste Iteration läuft immer, danach ist das Budget erschöpft
        assertThat(run.run.getIterations()).isEqualTo(1);
        assertThat(run.invocations).hasSize(1);
        assertThat(run.content).isEqualTo("Ich bin für diese Anfrage an meine Grenze gekommen. Stell die Frage bitte etwas genauer.");
        assertThat(run.run.getDebug()).contains("prompt_limit");
    }

    @Test
    void theIterationLimitEndsTheLoop() {
        activate(32_000, 2, false);
        Finished run = run(newUser(), "Grenze der Schritte");
        assertThat(run.run.getIterations()).isEqualTo(2);
        assertThat(run.invocations).hasSize(2);
        assertThat(run.content).startsWith("Ich bin für diese Anfrage an meine Grenze gekommen.");
    }

    @Test
    void aForeignIdIsAToolErrorAndChangesNothing() throws Exception {
        TestUser owner = newUser();
        pushPlan(owner, "Fremder Plan");
        Finished run = run(newUser(), "Fremden Plan ergänzen");
        assertThat(run.content).isEqualTo("Diesen Plan finde ich nicht. Welchen meinst du?");
        assertThat(run.client.first(RunEvent.TOOL_FINISHED).data()).containsEntry("success", false);
        assertThat(run.invocations).singleElement().satisfies(invocation -> {
            assertThat(invocation.isSuccess()).isFalse();
            assertThat(invocation.getResult()).contains("unknown_reference");
        });
        List<UUID> untouched = tx.execute(status -> plans.overview(owner.ownerId()).getFirst().exerciseIds());
        assertThat(untouched).hasSize(1);
    }

    @Test
    void theTextProtocolIsAFallbackForModelsWithoutNativeTools() {
        activate(32_000, 8, true);
        Finished tagged = run(newUser(), "Textprotokoll Pläne");
        assertThat(tagged.content).isEqualTo("Du hast noch keine Pläne. Soll ich dir einen vorschlagen?");
        assertThat(tagged.client.text()).doesNotContain("tool_call");
        assertThat(tagged.invocations).extracting(ToolInvocation::getToolName).containsExactly("get_existing_plans");
        JsonNode debug = json.readTree(tagged.run.getDebug());
        assertThat(debug.get("toolMode").asString()).isEqualTo("text");
        assertThat(debug.get("promptVersion").asInt()).isEqualTo(CoachPrompt.VERSION);
        assertThat(debug.get("trace").toString()).contains("tool_call", "tool_result");

        Finished fenced = run(newUser(), "Zaun Verlauf");
        assertThat(fenced.content).isEqualTo("Ich schaue nach.\n\nNoch keine Einheiten erfasst.");
        assertThat(fenced.invocations).extracting(ToolInvocation::getArguments).containsExactly("{\"limit\":2}");

        Finished bare = run(newUser(), "Nackte Statistik");
        assertThat(bare.content).isEqualTo("Vier Wochen ohne Training, Zeit für einen Neustart.");
        assertThat(bare.invocations).extracting(ToolInvocation::getToolName).containsExactly("get_statistics");

        Finished broken = run(newUser(), "Kaputter Aufruf");
        assertThat(broken.content).isEqualTo("[Tool-Aufruf konnte nicht verarbeitet werden]");
        assertThat(broken.invocations).hasSize(1);
        assertThat(broken.run.getDebug()).contains("invalid_tool_call");
    }

    // --- Hilfen ------------------------------------------------------------------------------------------------------

    // --- Planerzeugung (#100) ---------------------------------------------------------------------------------------

    @Test
    void acceptanceCriterionThreeRoutesThePlanRequestAndSavesAnAiPlan(CapturedOutput output) {
        TestUser user = newUser();
        long started = System.nanoTime();
        Finished run = run(user, "Erstelle mir einen Push-Tag für Muskelaufbau mit Kurzhanteln");
        assertThat(Duration.ofNanos(System.nanoTime() - started)).as("NFA-03").isLessThan(Duration.ofSeconds(30));
        assertThat(run.content).isEqualTo("Dein Push-Tag mit Kurzhanteln steht: fünf Übungen für Brust, Schultern und Trizeps.");
        // Weiche: das Werkzeug läuft vor dem ersten Schritt, das Modell fasst nur noch zusammen
        assertThat(run.run.getIterations()).isEqualTo(1);
        assertThat(run.invocations).singleElement().satisfies(invocation -> {
            assertThat(invocation.getToolName()).isEqualTo("generate_workout_plan");
            assertThat(invocation.getArguments()).contains("Push-Tag für Muskelaufbau mit Kurzhanteln");
            assertThat(invocation.isSuccess()).isTrue();
        });
        RunEvent finished = run.client.first(RunEvent.TOOL_FINISHED);
        assertThat(finished.data()).containsEntry("name", "generate_workout_plan").containsEntry("label", "Trainingsplan erstellt").containsEntry("success", true);
        CoachPlanService.PlanOverview plan = tx.execute(status -> plans.overview(user.ownerId())).getFirst();
        assertThat(finished.data()).as("Chip öffnet den Plan").containsEntry("planId", plan.id().toString());
        // Chip auch aus dem Spiegel (#101): andere Geräte und nach dem Neuladen
        Map<String, Object> mirrored = tx.execute(status -> chatMessages.read(user.ownerId(), run.message.getId())).orElseThrow();
        assertThat(mirrored.get("actions")).isEqualTo(List.of(Map.of("name", "generate_workout_plan", "success", true, "planId", plan.id())));
        List<Map<String, Object>> snapshot = new java.util.ArrayList<>();
        tx.executeWithoutResult(status -> chatMessages.snapshot(user.ownerId(), snapshot::add));
        assertThat(snapshot).filteredOn(state -> run.message.getId().equals(state.get("id"))).singleElement().isEqualTo(mirrored);
        assertThat(snapshot).filteredOn(state -> "user".equals(state.get("role"))).allSatisfy(state -> assertThat(state.get("actions")).isEqualTo(List.of()));
        assertThat(plan.name()).isEqualTo("Push mit Kurzhanteln");
        assertThat(plan.origin()).isEqualTo("ai_plan");
        assertThat(plan.exerciseIds()).containsExactly(
            Exercise.libraryId("ex-incline"),
            Exercise.libraryId("ex-arnold"),
            Exercise.libraryId("ex-db-kickback"),
            Exercise.libraryId("ex-fly"),
            Exercise.libraryId("ex-lateral")
        );
        assertThat(output.getAll()).doesNotContain("Push-Tag für Muskelaufbau", "Push mit Kurzhanteln");
    }

    @Test
    void afterTheRouteTheModelCannotCreateASecondPlan() {
        TestUser user = newUser();
        Finished run = run(user, "Mach mir ein Bauch-Workout");
        assertThat(run.content).isEqualTo("Dein Bauch-Workout ist gespeichert.");
        assertThat(run.invocations).extracting(ToolInvocation::getToolName).containsExactly("generate_workout_plan");
        List<CoachPlanService.PlanOverview> saved = tx.execute(status -> plans.overview(user.ownerId()));
        assertThat(saved).singleElement().satisfies(plan -> assertThat(plan.origin()).isEqualTo("ai_plan"));
    }

    @Test
    void theRoutedCallHasAToolCallIdMistralAccepts() {
        assertThat(AgentLoop.ROUTE_CALL_ID).matches("[a-zA-Z0-9]{9}");
    }

    @Test
    void severalSplitsLeaveTheDecisionToTheModelAndGiveOnePlanEach() {
        TestUser user = newUser();
        Finished run = run(user, "Bitte Push, Pull und Beine mit Kurzhanteln anlegen");
        assertThat(run.content).isEqualTo("Drei Pläne sind gespeichert: Push, Pull und Beine.");
        assertThat(run.invocations).extracting(ToolInvocation::getToolName).containsExactly("generate_workout_plan", "generate_workout_plan", "generate_workout_plan");
        assertThat(run.invocations).allSatisfy(invocation -> assertThat(invocation.isSuccess()).as(invocation.getResult()).isTrue());
        List<CoachPlanService.PlanOverview> saved = tx.execute(status -> plans.overview(user.ownerId()));
        assertThat(saved).extracting(CoachPlanService.PlanOverview::name).containsExactlyInAnyOrder("KI-Plan: Brust, Schultern, Trizeps", "KI-Plan: Rücken, Bizeps", "KI-Plan: Beine, Gesäß");
        assertThat(saved).allSatisfy(plan -> {
            assertThat(plan.origin()).isEqualTo("ai_plan");
            assertThat(plan.exerciseIds()).hasSize(5);
        });
        assertThat(run.client.all(RunEvent.TOOL_FINISHED)).allSatisfy(event -> assertThat(event.data()).containsKey("planId"));
    }

    private record Finished(AgentRun run, ChatMessage message, String content, Collector client, List<ToolInvocation> invocations) {}

    private Finished run(TestUser user, String text) {
        // Als Administrator, damit die Tests bei erlaubtem Debug die Debug-Daten sehen (#103)
        AgentRunService.StartedRun started = service.send(user.ownerId(), UUID.randomUUID(), text, true);
        Collector client = new Collector();
        service.subscribe(user.ownerId(), started.runId(), client, null);
        await().atMost(Duration.ofSeconds(15)).until(client::completed);
        return tx.execute(status -> {
            entityManager.clear();
            AgentRun run = runs.requireOwned(started.runId(), user.ownerId());
            ChatMessage message = messages.requireOwned(started.assistantMessageId(), user.ownerId());
            List<ToolInvocation> calls = invocations.findAllByOwnerIdOrderByCreatedAtAscIdAsc(user.ownerId());
            return new Finished(run, message, message.getContent(), client, calls);
        });
    }

    private void activate(int contextWindow, int maxIterations, boolean debug) {
        AiTestSupport.activate(
            tx,
            entityManager,
            configs,
            AiPurpose.CHAT,
            new AiModelConfig.Settings("replay", "fixtures", null, "local", contextWindow, new BigDecimal("0.20"), maxIterations, 100, 4, debug)
        );
    }

    private List<UUID> planIds(TestUser user) {
        return tx.execute(status -> plans.overview(user.ownerId()).stream().map(CoachPlanService.PlanOverview::id).toList());
    }

    private void pushPlan(TestUser user, String name) throws Exception {
        Map<String, Object> patch = new LinkedHashMap<>();
        patch.put("name", name);
        patch.put(
            "exercises",
            List.of(Map.of("id", UUID.randomUUID(), "exerciseId", Exercise.libraryId("ex-bench-press"), "sets", List.of(Map.of("weightKg", 60, "reps", 8, "restSeconds", 90))))
        );
        Map<String, Object> operation = new LinkedHashMap<>();
        operation.put("idempotencyKey", UUID.randomUUID());
        operation.put("entity", "plan");
        operation.put("id", UUID.randomUUID());
        operation.put("op", "CREATE");
        operation.put("patch", patch);
        operation.put("clientTs", Instant.now());
        String body = mockMvc
            .perform(post("/api/sync/push").with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(Map.of("operations", List.of(operation)))))
            .andExpect(status().isOk())
            .andReturn()
            .getResponse()
            .getContentAsString();
        assertThat(json.readTree(body).get("results").get(0).get("status").asString()).isEqualTo("APPLIED");
    }

    static final class Collector implements RunSubscriber {

        final List<RunEvent> events = new CopyOnWriteArrayList<>();
        private volatile boolean completed;

        @Override
        public boolean offer(RunEvent event) {
            events.add(event);
            return true;
        }

        @Override
        public boolean heartbeat() {
            return true;
        }

        @Override
        public void complete() {
            completed = true;
        }

        @Override
        public boolean admin() {
            return false;
        }

        boolean completed() {
            return completed;
        }

        List<String> types() {
            return events.stream().map(RunEvent::type).toList();
        }

        RunEvent first(String type) {
            return all(type).getFirst();
        }

        List<RunEvent> all(String type) {
            return events.stream().filter(event -> event.type().equals(type)).toList();
        }

        String text() {
            return all(RunEvent.TOKEN).stream().map(event -> (String) event.data().get("text")).reduce("", String::concat);
        }
    }
}
