package app.gymprint.ai.anonymization;

import static org.assertj.core.api.Assertions.assertThat;

import app.gymprint.account.service.UserProfileService;
import app.gymprint.ai.AiTestSupport;
import app.gymprint.ai.domain.AiTask;
import app.gymprint.ai.repository.AiModelConfigRepository;
import app.gymprint.ai.repository.AiPlatformSettingRepository;
import app.gymprint.ai.service.AiGateway;
import app.gymprint.config.WireMockTestcontainer;
import app.gymprint.gym.domain.Gym;
import app.gymprint.gym.domain.Provider;
import app.gymprint.gym.domain.UserGymPreference;
import app.gymprint.gym.repository.GymRepository;
import app.gymprint.gym.repository.ProviderRepository;
import app.gymprint.gym.repository.UserGymPreferenceRepository;
import app.gymprint.test.AbstractRepositoryIT;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.EnumSource;
import org.springframework.ai.tool.function.FunctionToolCallback;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.security.oauth2.core.oidc.OidcIdToken;
import org.springframework.security.oauth2.core.oidc.user.DefaultOidcUser;
import tools.jackson.databind.json.JsonMapper;

/**
 * Kanarientest für Abnahmekriterium 24 (#97): Eine Person mit eindeutigen Markierungen in Konto und Gym (Name,
 * E-Mail, Gym, Anbieter, Adresse, Ort) schreibt Freitext mit weiteren Markierungen (Telefon, IBAN, URL, Datumsangaben,
 * IDs). Für jede Aufgabe geht die Anfrage über {@link AiGateway} an den falschen Mistral (WireMock), der jede Anfrage
 * aufzeichnet; in keinem Rumpf darf eine Markierung stehen, auch nicht nach Werkzeugaufrufen.
 */
class AnonymizationIT extends AbstractRepositoryIT {

    private static final String COMPLETIONS = "/v1/chat/completions";
    private static final List<String> MAPPINGS = new ArrayList<>();
    private static final JsonMapper JSON = JsonMapper.builder().build();

    @Autowired
    private AiGateway gateway;

    @Autowired
    private AiModelConfigRepository configs;

    @Autowired
    private AiPlatformSettingRepository platform;

    @Autowired
    private UserProfileService profiles;

    @Autowired
    private GymRepository gyms;

    @Autowired
    private ProviderRepository providers;

    @Autowired
    private UserGymPreferenceRepository preferences;

    @Autowired
    private app.gymprint.profile.service.HealthConsentService healthConsents;

    @Autowired
    private app.gymprint.profile.repository.FitnessProfileRepository fitnessProfiles;

    @Autowired
    private app.gymprint.profile.repository.LimitationRepository limitations;

    @Autowired
    private app.gymprint.profile.repository.TrainingNoteRepository trainingNotes;

    @Autowired
    private app.gymprint.plan.service.CoachPlanService coachPlans;

    @Autowired
    private app.gymprint.program.service.ProgramService programs;

    @jakarta.persistence.PersistenceContext
    private jakarta.persistence.EntityManager entityManager;

    void stubProvider() throws Exception {
        if (!MAPPINGS.isEmpty()) {
            return;
        }
        WireMockTestcontainer.resetScenarios();
        // Jede Aufgabe ihr eigenes Modell „canary-<aufgabe>“, damit die Anfragen auseinanderzuhalten sind
        MAPPINGS.add(WireMockTestcontainer.addMapping(mapping(5, "\"canary-", null, null, null, text("[Name], ich habe nur Masken erhalten."))));
        // Werkzeugschleife: erst ein Werkzeugaufruf mit Platzhalter, dann Text
        MAPPINGS.add(WireMockTestcontainer.addMapping(mapping(1, "\"tools-known-", "canary-known", "Started", "answered", toolCall("{\"plan\":\"P1\"}"))));
        MAPPINGS.add(WireMockTestcontainer.addMapping(mapping(1, "\"tools-known-", "canary-known", "answered", null, text("Erledigt."))));
        MAPPINGS.add(WireMockTestcontainer.addMapping(mapping(1, "\"tools-unknown-", "canary-unknown", "Started", "answered", toolCall("{\"plan\":\"P9\"}"))));
        MAPPINGS.add(WireMockTestcontainer.addMapping(mapping(1, "\"tools-unknown-", "canary-unknown", "answered", null, text("Kenne ich nicht."))));
        // Werkzeuge des Trainers (#99): je Werkzeug ein Aufruf, dann Text
        for (Map.Entry<String, String> tool : COACH_TOOLS.entrySet()) {
            String prefix = "\"coach-" + tool.getKey() + "-";
            MAPPINGS.add(WireMockTestcontainer.addMapping(mapping(1, prefix, "coach-" + tool.getKey(), "Started", "answered", toolCall(tool.getKey(), tool.getValue()))));
            MAPPINGS.add(WireMockTestcontainer.addMapping(mapping(1, prefix, "coach-" + tool.getKey(), "answered", null, text("Fertig."))));
        }
        // Dasselbe in der Anfrageform von Claude (#252): /v1/messages, Antworten mit Denkblock
        MAPPINGS.add(WireMockTestcontainer.addMapping(claudeMapping(5, "\"claude-canary-", null, null, null, claudeText("[Name], ich habe nur Masken erhalten."))));
        MAPPINGS.add(WireMockTestcontainer.addMapping(claudeMapping(1, "\"claude-tools-known-", "claude-known", "Started", "answered", claudeToolCall("canary_lookup", "{\"plan\":\"P1\"}"))));
        MAPPINGS.add(WireMockTestcontainer.addMapping(claudeMapping(1, "\"claude-tools-known-", "claude-known", "answered", null, claudeText("Erledigt."))));
        for (Map.Entry<String, String> tool : COACH_TOOLS.entrySet()) {
            String prefix = "\"claude-coach-" + tool.getKey() + "-";
            MAPPINGS.add(WireMockTestcontainer.addMapping(claudeMapping(1, prefix, "claude-coach-" + tool.getKey(), "Started", "answered", claudeToolCall(tool.getKey(), tool.getValue()))));
            MAPPINGS.add(WireMockTestcontainer.addMapping(claudeMapping(1, prefix, "claude-coach-" + tool.getKey(), "answered", null, claudeText("Fertig."))));
        }
    }

    private static final String MESSAGES = "/v1/messages";

    private static Map<String, Object> claudeText(String text) {
        return claudeMessage(List.of(Map.of("type", "thinking", "thinking", "", "signature", "sig-canary"), Map.of("type", "text", "text", text)), "end_turn");
    }

    private static Map<String, Object> claudeToolCall(String name, String arguments) {
        Map<String, Object> input = JSON.readValue(arguments, new tools.jackson.core.type.TypeReference<Map<String, Object>>() {});
        return claudeMessage(
            List.of(Map.of("type", "thinking", "thinking", "", "signature", "sig-canary"), Map.of("type", "tool_use", "id", "toolu_canary", "name", name, "input", input)),
            "tool_use"
        );
    }

    private static Map<String, Object> claudeMessage(List<Map<String, Object>> content, String stopReason) {
        return Map.of(
            "id",
            "msg_canary",
            "type",
            "message",
            "role",
            "assistant",
            "model",
            "m",
            "content",
            content,
            "stop_reason",
            stopReason,
            "usage",
            Map.of("input_tokens", 5, "output_tokens", 1)
        );
    }

    private static String claudeMapping(int priority, String bodyContains, String scenario, String state, String next, Map<String, Object> body) {
        return mapping(priority, bodyContains, scenario, state, next, body).replace("\"" + COMPLETIONS + "\"", "\"" + MESSAGES + "\"");
    }

    private static List<String> sentToClaudeWith(String model) throws Exception {
        return WireMockTestcontainer.requestBodies(MESSAGES).stream().filter(body -> body.contains("\"" + model + "\"")).toList();
    }

    /** Wie {@link #noMarkerLeavesTheServerForAnyTask}, in der Anfrageform von Claude (#252). */
    @ParameterizedTest
    @EnumSource(value = AiTask.class, names = "CONNECTION_TEST", mode = EnumSource.Mode.EXCLUDE)
    void noMarkerLeavesTheServerForAnyTaskWithClaude(AiTask task) throws Exception {
        UUID owner = canaryPerson();
        String model = "claude-canary-" + task.wire() + "-" + modelSuffix();
        AiTestSupport.activate(tx, entityManager, configs, task.purpose(), AiTestSupport.claude(model));

        String answer;
        try (AiGateway.Client client = gateway.client(owner, task)) {
            answer = client.prompt().system(profile(client.run())).user(AiCanary.prompt(client.run())).call().content();
        }

        assertThat(answer).contains("Masken");
        List<String> sent = sentToClaudeWith(model);
        assertThat(sent).hasSize(1);
        assertThat(AiCanary.leaks(sent, today())).as("Markierungen bei Claude").isEmpty();
        assertThat(sent.getFirst()).contains("[Name]").contains("[Gym]").contains("vor 3 Tagen").contains("P1");
    }

    /** Werkzeugschleife mit Claude: Ergebnisse anonymisiert, Denkblock geht unverändert mit dem Werkzeugaufruf zurück. */
    @Test
    void toolResultsAreAnonymizedWithClaudeAndThinkingGoesBack() throws Exception {
        UUID owner = canaryPerson();
        String model = "claude-tools-known-" + modelSuffix();
        AiTestSupport.activate(tx, entityManager, configs, AiTask.CHAT.purpose(), AiTestSupport.claude(model));
        AtomicReference<String> received = new AtomicReference<>();
        String answer;
        try (AiGateway.Client client = gateway.client(owner, AiTask.CHAT)) {
            client.run().ref(ReferenceKind.PLAN, AiCanary.PLAN_ID);
            answer = client.prompt().user("Wie lief mein Plan P1?").toolCallbacks(client.tools(lookup(received))).call().content();
        }

        assertThat(answer).isEqualTo("Erledigt.");
        assertThat(received.get()).isEqualTo(AiCanary.PLAN_ID.toString());
        List<String> sent = sentToClaudeWith(model);
        assertThat(sent).hasSize(2);
        assertThat(AiCanary.leaks(sent, today())).isEmpty();
        assertThat(sent.get(1)).contains("[E-Mail]").contains("[Gym]").contains("[ID]").contains("sig-canary").contains("tool_result");
    }

    /** Wie {@link #noMarkerLeavesTheServerThroughACoachTool}, in der Anfrageform von Claude (#252). */
    @ParameterizedTest
    @org.junit.jupiter.params.provider.MethodSource("coachToolNames")
    void noMarkerLeavesTheServerThroughACoachToolWithClaude(String tool) throws Exception {
        UUID owner = canaryPerson();
        String model = "claude-coach-" + tool + "-" + modelSuffix();
        AiTestSupport.activate(tx, entityManager, configs, AiTask.CHAT.purpose(), AiTestSupport.claude(model));
        String answer;
        try (AiGateway.Client client = gateway.client(owner, AiTask.CHAT)) {
            answer = client.prompt().user(AiCanary.prompt(client.run())).toolCallbacks(client.tools(registry.callbacks(owner, client.run()))).call().content();
        }

        assertThat(answer).isEqualTo("Fertig.");
        List<String> sent = sentToClaudeWith(model);
        // Folgeaufrufe im Hintergrund (Wunsch eines Programmvorschlags) landen je nach Takt mit im Protokoll; geprüft
        // werden alle auf Markierungen, gezählt nur die beiden Runden der Schleife
        List<String> loop = sent.stream().filter(body -> body.contains("Gymprint anonymization test")).toList();
        assertThat(loop).hasSize(2);
        assertThat(AiCanary.leaks(sent, today())).as("Markierungen bei Claude").isEmpty();
        assertThat(loop.get(1)).doesNotContain(owner.toString());
    }

    static java.util.stream.Stream<String> coachToolNames() {
        // Dieselbe Auswahl wie im Mistral-Fall (search_exercise_web ist dort ebenfalls nicht dabei)
        return COACH_TOOLS.keySet().stream().filter(name -> !"search_exercise_web".equals(name));
    }

    /** Alle Werkzeuge des Trainers mit Argumenten, die Markierungen zurückspielen könnten. */
    private static final Map<String, String> COACH_TOOLS = coachTools();

    private static Map<String, String> coachTools() {
        Map<String, String> tools = new java.util.LinkedHashMap<>();
        tools.put("get_exercise_library", "{\"query\":\"" + AiCanary.NAME + "\"}");
        tools.put("create_exercise", "{\"name\":\"Curl " + AiCanary.NAME + "\",\"description\":\"Mail an " + AiCanary.EMAIL + "\"}");
        tools.put("get_workout_history", "{}");
        tools.put("get_existing_plans", "{}");
        tools.put("generate_workout_plan", "{\"goal\":\"Push-Tag für " + AiCanary.NAME + " mit Kurzhanteln\"}");
        tools.put("add_exercise_to_plan", "{\"planId\":\"" + AiCanary.PLAN_ID + "\",\"name\":\"Curl " + AiCanary.NAME + "\"}");
        tools.put("get_nutrition_summary", "{}");
        tools.put("get_gym_equipment", "{}");
        tools.put("get_statistics", "{\"period\":\"all\"}");
        tools.put("get_fitness_profile", "{}");
        tools.put("search_exercise_web", "{\"name\":\"Curl " + AiCanary.NAME + "\"}");
        tools.put("get_active_program", "{}");
        tools.put("request_program_proposal", "{\"wish\":\"Mehr Beine für " + AiCanary.NAME + ", Mail an " + AiCanary.EMAIL + "\"}");
        tools.put("adapt_today_workout", "{\"minutes\":30}");
        return tools;
    }

    @Autowired
    private app.gymprint.ai.tool.ToolRegistry registry;

    @Test
    void theCanaryCoversEveryCoachTool() {
        assertThat(registry.tools().stream().map(app.gymprint.ai.tool.CoachTool::name).toList()).containsExactlyInAnyOrderElementsOf(COACH_TOOLS.keySet());
    }

    @ParameterizedTest
    @org.junit.jupiter.params.provider.ValueSource(
        strings = {
            "get_exercise_library",
            "create_exercise",
            "get_workout_history",
            "get_existing_plans",
            "generate_workout_plan",
            "add_exercise_to_plan",
            "get_nutrition_summary",
            "get_gym_equipment",
            "get_statistics",
            "get_fitness_profile",
            "get_active_program",
            "request_program_proposal",
            "adapt_today_workout",
        }
    )
    void noMarkerLeavesTheServerThroughACoachTool(String tool) throws Exception {
        UUID owner = canaryPerson();
        String model = "coach-" + tool + "-" + modelSuffix();
        AiTestSupport.activate(tx, entityManager, configs, AiTask.CHAT.purpose(), AiTestSupport.mistral(model));
        String answer;
        try (AiGateway.Client client = gateway.client(owner, AiTask.CHAT)) {
            answer = client.prompt().user(AiCanary.prompt(client.run())).toolCallbacks(client.tools(registry.callbacks(owner, client.run()))).call().content();
        }

        assertThat(answer).isEqualTo("Fertig.");
        List<String> sent = sentWith(model);
        // wie unten: Hintergrundaufrufe mitprüfen, aber nur die Runden der Schleife zählen
        List<String> loop = sent.stream().filter(body -> body.contains("Gymprint anonymization test")).toList();
        assertThat(loop).hasSize(2);
        assertThat(AiCanary.leaks(sent, today())).as("Markierungen beim Anbieter").isEmpty();
        assertThat(loop.get(1)).doesNotContain(owner.toString());
    }

    @Autowired
    private org.springframework.jdbc.core.JdbcTemplate jdbc;

    /** Markierungen nur in Daten des Kontrahenten-Modus (#122): Name des Kontrahenten, Mitteilungen, Reaktionen. */
    private static final List<String> RIVAL_MARKERS = List.of("Rivalia", "Zebrafink", "Lerchentag", "177.5", "177,5");

    /**
     * Abgrenzung zur KI zur Laufzeit (#122, FA-RIVAL-23, zusätzlich zur ArchUnit-Regel): Die Person hat einen Kontrahenten
     * mit Mitteilungen, Bestleistung und Reaktionen in beide Richtungen; in keiner aufgezeichneten Anfrage des Agenten
     * (Systemprompt, Nachrichten, Werkzeugergebnisse) steht etwas davon.
     */
    @ParameterizedTest
    @org.junit.jupiter.params.provider.ValueSource(
        strings = {
            "get_exercise_library",
            "get_workout_history",
            "get_existing_plans",
            "generate_workout_plan",
            "get_nutrition_summary",
            "get_gym_equipment",
            "get_statistics",
            "get_fitness_profile",
            "get_active_program",
            "request_program_proposal",
            "adapt_today_workout",
        }
    )
    void noRivalDataReachesTheAgent(String tool) throws Exception {
        UUID owner = canaryPerson();
        rivalData(owner);
        String model = "coach-" + tool + "-" + modelSuffix();
        AiTestSupport.activate(tx, entityManager, configs, AiTask.CHAT.purpose(), AiTestSupport.mistral(model));
        try (AiGateway.Client client = gateway.client(owner, AiTask.CHAT)) {
            client.prompt().user("Wie stehe ich im Vergleich zu meinen Kontrahenten?").toolCallbacks(client.tools(registry.callbacks(owner, client.run()))).call().content();
        }

        List<String> sent = sentWith(model);
        assertThat(withoutBackgroundJobs(sent)).hasSize(2);
        for (String body : sent) {
            assertThat(body).as("Kontrahenten-Daten beim Anbieter").doesNotContain(RIVAL_MARKERS);
        }
    }

    /** Kontrahent mit Start, Bestleistung, Zustellungen und Reaktionen in beide Richtungen, wie aus dem Modul {@code rival}. */
    private void rivalData(UUID owner) {
        UUID rival = newUser().ownerId();
        jdbc.update("update user_profile set display_name = 'Rivalia Zebrafink' where id = ?", rival);
        for (UUID person : List.of(owner, rival)) {
            jdbc.update(
                "insert into rival_profile (id, version, created_at, updated_at, owner_id, active, consent_version, consented_at, share_values, hide_details) values (?, 0, now(), now(), ?, true, 1, now(), true, false) on conflict do nothing",
                person,
                person
            );
        }
        UUID[] pair = app.gymprint.rival.repository.RivalConnectionStore.order(owner, rival);
        jdbc.update("insert into rival_connection (id, person_a, person_b, status, connected_at, created_at, updated_at) values (?, ?, ?, 'confirmed', now(), now(), now())", UUID.randomUUID(), pair[0], pair[1]);
        UUID theirStart = UUID.randomUUID();
        UUID theirRecord = UUID.randomUUID();
        UUID ownStart = UUID.randomUUID();
        String event = "insert into rival_event (id, owner_id, kind, workout_id, occurred_at, data, status, published_at, created_at) values (?, ?, ?, ?, now(), ?, 'published', now(), now())";
        jdbc.update(event, theirStart, rival, "started", UUID.randomUUID(), "{\"planName\":\"Zebrafinktag\",\"exerciseCount\":3}");
        jdbc.update(event, theirRecord, rival, "record", UUID.randomUUID(), "{}");
        jdbc.update(event, ownStart, owner, "started", UUID.randomUUID(), "{\"planName\":\"Lerchentag\",\"exerciseCount\":2}");
        jdbc.update(
            "insert into rival_event_record (id, event_id, owner_id, set_id, kind, exercise_id, exercise_name, reps, value, unit, position) values (?, ?, ?, ?, 'heaviest_weight', ?, 'Zebrafink-Curl', 5, 177.5, 'kg', 0)",
            UUID.randomUUID(),
            theirRecord,
            rival,
            UUID.randomUUID(),
            app.gymprint.exercise.domain.Exercise.libraryId("ex-bench-press")
        );
        String delivery = "insert into rival_delivery (id, event_id, recipient_id, status, created_at) values (?, ?, ?, 'sent', now())";
        jdbc.update(delivery, UUID.randomUUID(), theirStart, owner);
        jdbc.update(delivery, UUID.randomUUID(), theirRecord, owner);
        jdbc.update(delivery, UUID.randomUUID(), ownStart, rival);
        String reaction =
            "insert into rival_reaction (id, event_id, owner_id, template_id, variant, emoji, text_de, text_en, version, status, reacted_at, created_at) values (?, ?, ?, '5a1c0001-0000-4000-8000-000000000001', 'neutral', null, ?, ?, 1, 'sent', now(), now())";
        jdbc.update(reaction, UUID.randomUUID(), ownStart, rival, "Zebrafink jubelt", "Zebrafink cheers");
        jdbc.update(reaction, UUID.randomUUID(), theirStart, owner, "Weiter so, Zebrafink", "Keep going, Zebrafink");
    }

    @AfterAll
    static void removeStubs() throws Exception {
        for (String id : MAPPINGS) {
            WireMockTestcontainer.removeMapping(id);
        }
        MAPPINGS.clear();
    }

    @BeforeEach
    void allOff() throws Exception {
        stubProvider();
        WireMockTestcontainer.resetScenarios();
        AiTestSupport.reset(tx, configs, platform);
    }

    @ParameterizedTest
    @EnumSource(value = AiTask.class, names = "CONNECTION_TEST", mode = EnumSource.Mode.EXCLUDE)
    void noMarkerLeavesTheServerForAnyTask(AiTask task) throws Exception {
        UUID owner = canaryPerson();
        String model = "canary-" + task.wire() + "-" + modelSuffix();
        AiTestSupport.activate(tx, entityManager, configs, task.purpose(), AiTestSupport.mistral(model));

        String answer;
        try (AiGateway.Client client = gateway.client(owner, task)) {
            answer = client.prompt().system(profile(client.run())).user(AiCanary.prompt(client.run())).call().content();
        }

        assertThat(answer).contains("Masken");
        List<String> sent = sentWith(model);
        assertThat(sent).hasSize(1);
        assertThat(AiCanary.leaks(sent, today())).as("Markierungen beim Anbieter").isEmpty();
        assertThat(sent.getFirst()).contains("[Name]").contains("[Gym]").contains("vor 3 Tagen").contains("P1");
    }

    /**
     * Bilder (#253): nur die Geräteerkennung und der Plan vom Foto (ADR 0122) dürfen sie senden und nur, wenn der Lauf sie selbst angemeldet hat; ein
     * fremdes Bild (z. B. ungeprüft aus der Anfrage) oder Ton sperrt die Anfrage, bevor etwas hinausgeht.
     */
    @Test
    void onlyImagesRegisteredByThePhotoRunLeaveTheServer() throws Exception {
        UUID owner = canaryPerson();
        String model = "canary-image-" + modelSuffix();
        AiTestSupport.activate(tx, entityManager, configs, AiTask.EQUIPMENT_PHOTO.purpose(), AiTestSupport.mistral(model));
        byte[] jpeg = app.gymprint.ai.service.EquipmentPhotoIT.jpeg(64, 48, false);

        try (AiGateway.Client client = gateway.client(owner, AiTask.EQUIPMENT_PHOTO)) {
            org.springframework.ai.content.Media foreign = org.springframework.ai.content.Media.builder().mimeType(org.springframework.util.MimeTypeUtils.IMAGE_JPEG).data(jpeg.clone()).build();
            org.assertj.core.api.Assertions.assertThatThrownBy(() -> client.prompt().user(user -> user.text("Welches Gerät?").media(foreign)).call().content())
                .isInstanceOf(app.gymprint.ai.service.AiUnavailableException.class);
            org.springframework.ai.content.Media audio = org.springframework.ai.content.Media.builder().mimeType(org.springframework.util.MimeType.valueOf("audio/wav")).data(jpeg).build();
            org.assertj.core.api.Assertions.assertThatThrownBy(() -> client.prompt().user(user -> user.text("Welches Gerät?").media(audio)).call().content())
                .isInstanceOf(app.gymprint.ai.service.AiUnavailableException.class);
        }
        assertThat(sentWith(model)).isEmpty();

        // Angemeldet geht es hinaus, der Text daneben bleibt anonymisiert
        try (AiGateway.Client client = gateway.client(owner, AiTask.EQUIPMENT_PHOTO)) {
            org.springframework.ai.content.Media image = client.run().image(jpeg);
            client.prompt().system(profile(client.run())).user(user -> user.text(AiCanary.prompt(client.run())).media(image)).call().content();
            org.assertj.core.api.Assertions.assertThatThrownBy(() -> client.run().image(jpeg)).as("höchstens ein Bild je Lauf").isInstanceOf(IllegalStateException.class);
        }
        List<String> sent = sentWith(model);
        assertThat(sent).hasSize(1);
        assertThat(sent.getFirst()).contains("data:image/jpeg;base64,");
        assertThat(AiCanary.leaks(sent, today())).isEmpty();

        // Studio erfassen (ADR 0125): bis zu 20 angemeldete Bilder in einem Aufruf, das 21. nicht
        try (AiGateway.Client client = gateway.client(owner, AiTask.EQUIPMENT_SURVEY)) {
            org.springframework.ai.content.Media[] images = new org.springframework.ai.content.Media[app.gymprint.ai.anonymization.AiRun.MAX_SURVEY_IMAGES];
            for (int i = 0; i < images.length; i++) {
                images[i] = client.run().image(jpeg.clone());
            }
            org.assertj.core.api.Assertions.assertThatThrownBy(() -> client.run().image(jpeg.clone())).as("höchstens 20 Bilder je Lauf").isInstanceOf(IllegalStateException.class);
            org.springframework.ai.content.Media foreign = org.springframework.ai.content.Media.builder().mimeType(org.springframework.util.MimeTypeUtils.IMAGE_JPEG).data(jpeg.clone()).build();
            org.assertj.core.api.Assertions.assertThatThrownBy(() -> client.prompt().user(user -> user.text("Welche Geräte?").media(images[0], foreign)).call().content())
                .isInstanceOf(app.gymprint.ai.service.AiUnavailableException.class);
            client.prompt().system(profile(client.run())).user(user -> user.text(AiCanary.prompt(client.run())).media(images)).call().content();
        }
        List<String> surveySent = sentWith(model);
        assertThat(surveySent).hasSize(2);
        assertThat(surveySent.get(1).split("data:image/jpeg;base64,", -1)).hasSize(app.gymprint.ai.anonymization.AiRun.MAX_SURVEY_IMAGES + 1);
        assertThat(AiCanary.leaks(surveySent, today())).isEmpty();

        // Andere Aufgaben dürfen gar keine Bilder anmelden
        AiTestSupport.activate(tx, entityManager, configs, AiTask.CHAT.purpose(), AiTestSupport.mistral(model + "-chat"));
        try (AiGateway.Client client = gateway.client(owner, AiTask.CHAT)) {
            org.assertj.core.api.Assertions.assertThatThrownBy(() -> client.run().image(jpeg)).isInstanceOf(IllegalStateException.class);
        }

        // Trainingsplan vom Foto (ADR 0122): über das Modell des Chats, sonst dieselben Regeln
        try (AiGateway.Client client = gateway.client(owner, AiTask.PLAN_PHOTO)) {
            org.springframework.ai.content.Media foreign = org.springframework.ai.content.Media.builder().mimeType(org.springframework.util.MimeTypeUtils.IMAGE_JPEG).data(jpeg.clone()).build();
            org.assertj.core.api.Assertions.assertThatThrownBy(() -> client.prompt().user(user -> user.text("Welcher Plan?").media(foreign)).call().content())
                .isInstanceOf(app.gymprint.ai.service.AiUnavailableException.class);
        }
        assertThat(sentWith(model + "-chat")).isEmpty();
        try (AiGateway.Client client = gateway.client(owner, AiTask.PLAN_PHOTO)) {
            org.springframework.ai.content.Media image = client.run().image(jpeg);
            client.prompt().system(profile(client.run())).user(user -> user.text(AiCanary.prompt(client.run())).media(image)).call().content();
            org.assertj.core.api.Assertions.assertThatThrownBy(() -> client.run().image(jpeg)).as("höchstens ein Bild je Lauf").isInstanceOf(IllegalStateException.class);
        }
        List<String> planSent = sentWith(model + "-chat");
        assertThat(planSent).hasSize(1);
        assertThat(planSent.getFirst()).contains("data:image/jpeg;base64,");
        assertThat(AiCanary.leaks(planSent, today())).isEmpty();

        // Essen per Foto (ADR 0128): dieselben Regeln
        try (AiGateway.Client client = gateway.client(owner, AiTask.FOOD_PHOTO)) {
            org.springframework.ai.content.Media foreign = org.springframework.ai.content.Media.builder().mimeType(org.springframework.util.MimeTypeUtils.IMAGE_JPEG).data(jpeg.clone()).build();
            org.assertj.core.api.Assertions.assertThatThrownBy(() -> client.prompt().user(user -> user.text("Welches Essen?").media(foreign)).call().content())
                .isInstanceOf(app.gymprint.ai.service.AiUnavailableException.class);
            org.springframework.ai.content.Media image = client.run().image(jpeg);
            client.prompt().system(profile(client.run())).user(user -> user.text(AiCanary.prompt(client.run())).media(image)).call().content();
            org.assertj.core.api.Assertions.assertThatThrownBy(() -> client.run().image(jpeg)).as("höchstens ein Bild je Lauf").isInstanceOf(IllegalStateException.class);
        }
        List<String> foodSent = sentWith(model + "-chat");
        assertThat(foodSent).hasSize(2);
        assertThat(AiCanary.leaks(foodSent, today())).isEmpty();
    }

    /** {@code stream()} durchläuft nur Stream-Advisor: auch dort darf keine Markierung hinaus. */
    @Test
    void streamingRequestsAreAnonymizedToo() throws Exception {
        UUID owner = canaryPerson();
        String model = "canary-stream-" + modelSuffix();
        AiTestSupport.activate(tx, entityManager, configs, AiTask.CHAT.purpose(), AiTestSupport.mistral(model));

        try (AiGateway.Client client = gateway.client(owner, AiTask.CHAT)) {
            // Der falsche Anbieter antwortet nicht als Ereignisstrom; es zählt nur, was bei ihm ankam
            client.prompt().system(profile(client.run())).user(AiCanary.prompt(client.run())).stream().content().onErrorResume(e -> reactor.core.publisher.Flux.empty()).blockLast();
        }

        List<String> sent = sentWith(model);
        assertThat(sent).isNotEmpty();
        assertThat(AiCanary.leaks(sent, today())).as("Markierungen beim Anbieter").isEmpty();
        assertThat(sent.getFirst()).contains("[Name]").contains("[Gym]");
    }

    @Test
    void toolResultsAreAnonymizedAndPlaceholdersComeBackAsRealIds() throws Exception {
        UUID owner = canaryPerson();
        String model = "tools-known-" + modelSuffix();
        AiTestSupport.activate(tx, entityManager, configs, AiTask.CHAT.purpose(), AiTestSupport.mistral(model));
        AtomicReference<String> received = new AtomicReference<>();
        String answer;
        try (AiGateway.Client client = gateway.client(owner, AiTask.CHAT)) {
            client.run().ref(ReferenceKind.PLAN, AiCanary.PLAN_ID);
            answer = client.prompt().user("Wie lief mein Plan P1?").toolCallbacks(client.tools(lookup(received))).call().content();
        }

        assertThat(answer).isEqualTo("Erledigt.");
        assertThat(received.get()).as("Werkzeug erhält die echte ID").isEqualTo(AiCanary.PLAN_ID.toString());
        List<String> sent = sentWith(model);
        assertThat(sent).hasSize(2);
        assertThat(AiCanary.leaks(sent, today())).isEmpty();
        assertThat(sent.get(1)).contains("[E-Mail]").contains("[Gym]").contains("[ID]");
    }

    @Test
    void unknownPlaceholdersNeverReachTheTool() throws Exception {
        UUID owner = canaryPerson();
        String model = "tools-unknown-" + modelSuffix();
        AiTestSupport.activate(tx, entityManager, configs, AiTask.CHAT.purpose(), AiTestSupport.mistral(model));
        AtomicReference<String> received = new AtomicReference<>();
        try (AiGateway.Client client = gateway.client(owner, AiTask.CHAT)) {
            client.run().ref(ReferenceKind.PLAN, AiCanary.PLAN_ID);
            client.prompt().user("Wie lief mein Plan P1?").toolCallbacks(client.tools(lookup(received))).call().content();
        }

        assertThat(received.get()).isNull();
        List<String> sent = sentWith(model);
        assertThat(sent).hasSize(2);
        assertThat(sent.get(1)).contains("unknown_reference");
    }

    record Lookup(String plan) {}

    /** Werkzeug, dessen Ergebnis voller Angaben zur Person ist, wie es ein nachlässiges Werkzeug liefern könnte. */
    private static FunctionToolCallback<Lookup, Map<String, Object>> lookup(AtomicReference<String> received) {
        return FunctionToolCallback.builder("canary_lookup", (Lookup input) -> {
            received.set(input.plan());
            return Map.<String, Object>of(
                "plan",
                input.plan(),
                "owner",
                AiCanary.ACCOUNT_ID.toString(),
                "contact",
                AiCanary.EMAIL,
                "gym",
                AiCanary.GYM + ", " + AiCanary.STREET,
                "lastSession",
                Instant.now().toString(),
                "latitude",
                Double.parseDouble(AiCanary.LATITUDE),
                "longitude",
                Double.parseDouble(AiCanary.LONGITUDE)
            );
        })
            .description("Looks up a plan.")
            .inputType(Lookup.class)
            .build();
    }

    /** Systemtext, wie ihn ein Aufrufer bauen könnte, der versehentlich Rohdaten einsetzt. */
    private static String profile(AiRun run) {
        return (
            "Profil: " + AiCanary.NAME + " <" + AiCanary.EMAIL + ">, Gym " + AiCanary.GYM + " (" + AiCanary.PROVIDER + ", " + AiCanary.STREET + ", " +
            AiCanary.POSTAL_CODE + " " + AiCanary.CITY + "), letzte Einheit " + AiCanary.dates(run.today()).getFirst() + ", Konto " + AiCanary.ACCOUNT_ID
        );
    }

    /** Person mit den Markierungen in Konto und festem Gym, wie nach Anmeldung und Gym-Wahl. */
    private UUID canaryPerson() {
        OidcIdToken token = OidcIdToken.withTokenValue("canary")
            .subject(UUID.randomUUID().toString())
            .claim("name", AiCanary.NAME)
            .claim("email", AiCanary.EMAIL)
            .issuedAt(Instant.now())
            .expiresAt(Instant.now().plusSeconds(300))
            .build();
        UUID owner = profiles.profileIdFor(new DefaultOidcUser(List.of(), token));
        tx.executeWithoutResult(status -> {
            Provider provider = providers.saveAndFlush(new Provider(UUID.randomUUID(), AiCanary.PROVIDER));
            Gym gym = new Gym(UUID.randomUUID(), AiCanary.GYM, AiCanary.CITY, "DE", "Europe/Berlin", null);
            gym.changeProviderId(provider.getId());
            gym.changeAddress(AiCanary.STREET);
            gym.changePostalCode(AiCanary.POSTAL_CODE);
            gyms.saveAndFlush(gym);
            UserGymPreference preference = new UserGymPreference(owner);
            preference.changeHomeGymId(gym.getId());
            preferences.saveAndFlush(preference);
        });
        // Fitnessprofil (#105): Einwilligung, Geburtsjahr, Notiz und Einschränkung mit Markierungen im Freitext
        healthConsents.grant(owner, app.gymprint.profile.domain.HealthDataConsent.CURRENT_VERSION);
        tx.executeWithoutResult(status -> {
            app.gymprint.profile.domain.FitnessProfile fitness = new app.gymprint.profile.domain.FitnessProfile(owner);
            fitness.changeBirthYear(Integer.parseInt(AiCanary.BIRTH_YEAR));
            fitness.changeMainGoal("strength");
            fitnessProfiles.saveAndFlush(fitness);
            app.gymprint.profile.domain.Limitation limitation = new app.gymprint.profile.domain.Limitation(owner);
            limitation.changeBodyAreas("knee_left");
            limitation.changeNote(AiCanary.NAME + " hat seit dem Sturz in " + AiCanary.CITY + " Knieschmerzen, Tel. " + AiCanary.PHONE);
            limitations.saveAndFlush(limitation);
            app.gymprint.profile.domain.TrainingNote note = new app.gymprint.profile.domain.TrainingNote(UUID.randomUUID(), owner);
            note.changeText("Hindernislauf mit " + AiCanary.NAME + ", Fragen an " + AiCanary.EMAIL);
            note.changeOrigin("manual");
            trainingNotes.saveAndFlush(note);
        });
        // Programm (#106): Name, Erklärung und Tagesbezeichnung mit Markierungen
        UUID plan = coachPlans
            .createProgramPlan(owner, "Push " + AiCanary.NAME, null, List.of(new app.gymprint.plan.service.CoachPlanService.NewPlanExercise(app.gymprint.exercise.domain.Exercise.libraryId("ex-bench-press"), 3, 8, 120)))
            .planId();
        programs.activate(
            owner,
            new app.gymprint.program.service.ProgramService.ProgramDraft(
                "Programm von " + AiCanary.NAME,
                "Für " + AiCanary.NAME + " aus " + AiCanary.CITY + ", Fragen an " + AiCanary.EMAIL,
                "full_body",
                null,
                "agent",
                null,
                List.of(new app.gymprint.program.service.ProgramService.DayDraft("Tag " + AiCanary.NAME, 1, plan))
            )
        );
        return owner;
    }

    private static java.time.LocalDate today() {
        return java.time.LocalDate.now(java.time.ZoneId.of("Europe/Berlin"));
    }

    /** Zufälliger Teil des Modellnamens (steht in jeder Anfrage) ohne Markierung, sonst schlägt etwa „1987“ in der UUID an. */
    private static String modelSuffix() {
        String suffix;
        do {
            suffix = UUID.randomUUID().toString();
        } while (!AiCanary.leaks(List.of(suffix), today()).isEmpty());
        return suffix;
    }

    /**
     * Ohne die Anfragen von Hintergrundaufgaben, die ein Werkzeug anstößt (Wunsch-Auswertung des Programmvorschlags,
     * {@code ProgramProposalJob}). Ob sie vor der Prüfung schon gesendet sind, hängt vom Zeitpunkt ab; auf Markierungen
     * werden sie trotzdem geprüft.
     */
    private static List<String> withoutBackgroundJobs(List<String> sent) {
        return sent.stream().filter(body -> !body.contains("Leite aus dem Wunsch der Person") && !body.contains("Extract conditions for a training program")).toList();
    }

    private static List<String> sentWith(String model) throws Exception {
        return WireMockTestcontainer.requestBodies(COMPLETIONS).stream().filter(body -> body.contains("\"" + model + "\"")).toList();
    }

    private static Map<String, Object> text(String content) {
        return completion(Map.of("role", "assistant", "content", content), "stop");
    }

    private static Map<String, Object> toolCall(String arguments) {
        return toolCall("canary_lookup", arguments);
    }

    private static Map<String, Object> toolCall(String name, String arguments) {
        Map<String, Object> call = Map.of("id", "call1", "type", "function", "function", Map.of("name", name, "arguments", arguments));
        return completion(Map.of("role", "assistant", "content", "", "tool_calls", List.of(call)), "tool_calls");
    }

    private static Map<String, Object> completion(Map<String, Object> message, String finish) {
        return Map.of(
            "id",
            "cmpl-canary",
            "object",
            "chat.completion",
            "created",
            1,
            "model",
            "m",
            "choices",
            List.of(Map.of("index", 0, "message", message, "finish_reason", finish)),
            "usage",
            Map.of("prompt_tokens", 5, "completion_tokens", 1, "total_tokens", 6)
        );
    }

    private static String mapping(int priority, String bodyContains, String scenario, String state, String next, Map<String, Object> body) {
        Map<String, Object> mapping = new java.util.LinkedHashMap<>();
        mapping.put("priority", priority);
        if (scenario != null) {
            mapping.put("scenarioName", scenario);
            mapping.put("requiredScenarioState", state);
            if (next != null) {
                mapping.put("newScenarioState", next);
            }
        }
        mapping.put("request", Map.of("method", "POST", "urlPath", COMPLETIONS, "bodyPatterns", List.of(Map.of("contains", bodyContains))));
        mapping.put("response", Map.of("status", 200, "headers", Map.of("Content-Type", "application/json"), "jsonBody", body));
        return JSON.writeValueAsString(mapping);
    }
}
