package app.gymprint.ai.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.ai.AiTestSupport;
import app.gymprint.ai.anonymization.AiAnonymizer;
import app.gymprint.ai.anonymization.AiRun;
import app.gymprint.ai.domain.AiModelConfig;
import app.gymprint.ai.domain.AiPurpose;
import app.gymprint.ai.domain.AiTask;
import app.gymprint.ai.repository.AiModelConfigRepository;
import app.gymprint.ai.repository.AiPlatformSettingRepository;
import app.gymprint.ai.tool.ProgramProposalJob;
import app.gymprint.ai.tool.ToolModel;
import app.gymprint.exercise.domain.Exercise;
import app.gymprint.plan.service.CoachPlanService;
import app.gymprint.program.service.ProgramProposalService;
import app.gymprint.program.service.ProgramService;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import app.gymprint.web.rest.errors.GymprintException;
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.node.ArrayNode;
import tools.jackson.databind.node.ObjectNode;

/**
 * Akzeptanzkriterien aus #107 (docs/02 §3.7.9): Programmvorschlag aus Momentaufnahme, Rahmen, Auswahl und Prüfung.
 * Die Auswahl übernimmt entweder ein Testmodell, das aus dem JSON-Schema die ersten erlaubten Werte wählt (Inhalt des
 * Rahmens: Abnahmekriterien 8, 11, 26), oder {@code ReplayChatModel} mit {@code ai/replay/0107-program-proposal.json}
 * (ganzer Weg über Endpunkt, Warteschlange und Anonymisierung, Fehlschlag nach zwei Versuchen).
 */
class ProgramProposalIT extends AbstractRepositoryIT {

    private static final UUID BENCH = Exercise.libraryId("ex-bench-press");
    private static final UUID ROW = Exercise.libraryId("ex-row");
    private static final UUID SQUAT = Exercise.libraryId("ex-squat");

    @Autowired
    private ProgramProposalService proposalService;

    @Autowired
    private ProgramProposalJob job;

    @Autowired
    private ProgramProposals proposals;

    @Autowired
    private AiAnonymizer anonymizer;

    @Autowired
    private CoachPlanService plans;

    @Autowired
    private ProgramService programs;

    @Autowired
    private app.gymprint.profile.service.HealthConsentService healthConsents;

    @Autowired
    private AiModelConfigRepository configs;

    @Autowired
    private AiPlatformSettingRepository platform;

    @Autowired
    private JdbcTemplate jdbc;

    @Autowired
    private JsonMapper json;

    @jakarta.persistence.PersistenceContext
    private jakarta.persistence.EntityManager entityManager;

    @BeforeEach
    void replayActive() {
        AiTestSupport.reset(tx, configs, platform);
        AiTestSupport.activate(
            tx,
            entityManager,
            configs,
            AiPurpose.CHAT,
            new AiModelConfig.Settings("replay", "fixtures", null, "local", 32_000, new BigDecimal("0.20"), 8, 100, 4, false)
        );
    }

    /**
     * Abnahmekriterium 8: Gym ohne Langhantel, mit Kabelzug, Kurzhanteln bis 30 kg und Beinpresse; „Muskelaufbau, 3 Tage, 60
     * Minuten, Fortgeschritten“. Drei Ganzkörpertage nur mit dort ausführbaren Übungen, Zielgewichte in den Grenzen des
     * Geräts, je Tag ein Grund mit vorhandenen Fakten.
     */
    @Test
    void acceptanceCriterionEightUsesOnlyExercisesOfTheGym() throws Exception {
        TestUser user = newUser();
        profile(user, "hypertrophy", "advanced", 3, 60);
        UUID gym = publicGym(user);
        List<UUID> dumbbell = library("dumbbell", 50);
        List<UUID> legPress = jdbc.queryForList("select id from exercise where owner_id is null and slug like 'ex-leg-press%'", UUID.class);
        adopt(user, gym, model(user, "Kurzhanteln " + word(), "eq-free-weight", dumbbell), Map.of("weightMin", 2, "weightMax", 30, "weightStep", 2));
        adopt(user, gym, model(user, "Beinpresse " + word(), "eq-machine", legPress), Map.of());
        List<UUID> cable = library("cable", 30);
        adopt(user, gym, model(user, "Kabelzug " + word(), "eq-cable", cable), Map.of("weightMin", 5, "weightMax", 100, "weightStep", 5));
        preference(user, gym);
        // Bisher 40 kg bei Kurzhantel-Bankdrücken: das Ziel bleibt bei 30 kg (Grenze des Geräts)
        UUID heavy = dumbbell.stream().filter(id -> jdbc.queryForObject("select count(*) from exercise where id = ? and movement_pattern = 'horizontal_press'", Integer.class, id) > 0).findFirst().orElseThrow();
        session(user, heavy, 40, 8);
        // als Favorit kommt sie sicher in den Katalog und an den Anfang ihrer Position
        assertThat(
            push(user, "exercise-preference", app.gymprint.profile.service.ProfileIds.exercisePreference(user.ownerId(), heavy), "CREATE", Map.of("exerciseId", heavy.toString(), "kind", "favorite"))
                .get("status")
                .asString()
        ).isEqualTo("APPLIED");

        assertThat(proposalService.gymOptions(user.ownerId()).defaultGymId()).isEqualTo(gym);
        Picker picker = new Picker(json);
        Outcome result = run(user, ProgramProposalService.GymRequest.DEFAULT, picker);
        assertThat(result.outcome().status()).as(result.outcome().toString()).isEqualTo("open");

        ProgramProposalService.ProposalView view = proposalService.find(user.ownerId(), result.proposalId()).orElseThrow();
        assertThat(view.status()).isEqualTo("open");
        assertThat(view.kind()).isEqualTo("new");
        assertThat(view.gymId()).isEqualTo(gym);
        assertThat(view.validUntil()).isAfter(Instant.now().plus(Duration.ofDays(13)));
        assertThat(view.explanation()).isNotBlank();

        String[] documents = proposalService.documents(user.ownerId(), result.proposalId()).orElseThrow();
        JsonNode version = json.readTree(documents[0]);
        JsonNode basis = json.readTree(documents[1]);
        assertThat(version.get("split").asString()).isEqualTo("full_body");
        assertThat(version.get("gymChecked").asBoolean()).isTrue();
        assertThat(version.get("days")).hasSize(3);
        Set<UUID> executable = new HashSet<>();
        read(perform(user, get("/api/gyms/" + gym + "/executable-exercises"), null).andExpect(status().isOk()))
            .get("exercises")
            .forEach(item -> executable.add(UUID.fromString(item.get("exerciseId").asString())));
        List<Integer> weekdays = new ArrayList<>();
        for (JsonNode day : version.get("days")) {
            weekdays.add(day.get("weekday").asInt());
            assertThat(day.get("exercises").size()).isBetween(3, 8);
            for (JsonNode exercise : day.get("exercises")) {
                UUID id = UUID.fromString(exercise.get("exerciseId").asString());
                assertThat(executable).contains(id);
                String equipment = jdbc.queryForObject("select equipment from exercise where id = ?", String.class, id);
                assertThat(equipment).isNotIn("barbell", "ez_bar", "trap_bar");
                assertThat(exercise.get("sets").asInt()).isBetween(2, 5);
                if (!exercise.get("targetWeightKg").isNull()) {
                    assertThat(exercise.get("targetWeightKg").decimalValue()).isLessThanOrEqualTo(new BigDecimal("30"));
                }
            }
        }
        assertThat(weekdays).containsExactly(1, 3, 5);
        // Ganzkörper A, B und C sind nicht gleich
        assertThat(version.at("/days/0/exercises").toString()).isNotEqualTo(version.at("/days/1/exercises").toString());
        assertThat(version.toString()).contains("\"exerciseId\":\"" + heavy + "\"");
        JsonNode heavyItem = find(version, heavy);
        assertThat(heavyItem.get("targetWeightKg").decimalValue()).isEqualByComparingTo("30");

        // je Tag ein Grund mit Fakten aus der Momentaufnahme (TNFA-12)
        List<ProgramProposalService.ChangeDraft> changes = proposalService.changes(user.ownerId(), result.proposalId());
        assertThat(changes).hasSize(3).allMatch(c -> c.kind().equals("day") && c.reason().equals("new_program") && !c.facts().isEmpty());
        Set<String> facts = new HashSet<>();
        basis.get("facts").forEach(f -> facts.add(f.get("id").asString()));
        changes.forEach(c -> assertThat(facts).containsAll(c.facts()));
        assertThat(basis.get("facts").toString()).contains("Gym festgelegt").doesNotContain("\"section\":\"health\"");
        assertThat(basis.has("health")).isFalse();
        // ein Modellaufruf für die Auswahl, höchstens 40 Kandidaten je Tagestyp
        assertThat(picker.prompts).hasSize(1);
        assertThat(basis.at("/frame/days/0/positions").size()).isBetween(3, 8);
    }

    /** Abnahmekriterium 11: ohne Einwilligung keine Gesundheitsangaben im Prompt; mit Einwilligung meidet der Rahmen Konflikte. */
    @Test
    void acceptanceCriterionElevenSendsHealthOnlyWithConsent() throws Exception {
        TestUser user = newUser();
        profile(user, "hypertrophy", "intermediate", 2, 45);
        Picker without = new Picker(json);
        assertThat(run(user, new ProgramProposalService.GymRequest(null, true), without).outcome().status()).isEqualTo("open");
        String prompt = without.prompts.getFirst();
        assertThat(prompt).doesNotContainIgnoringCase("eingeschränkt").doesNotContainIgnoringCase("Meidet Bewegung").contains("Kein Gym festgelegt");

        UUID consent = healthConsents.grant(user.ownerId(), app.gymprint.profile.domain.HealthDataConsent.CURRENT_VERSION).id();
        Map<String, Object> limitation = new LinkedHashMap<>();
        limitation.put("bodyAreas", List.of("knee_left", "lower_back"));
        limitation.put("avoidedMovements", List.of("jumping"));
        limitation.put("note", "Knie seit dem Skiunfall");
        assertThat(push(user, "limitation", user.ownerId(), "CREATE", limitation).get("status").asString()).isEqualTo("APPLIED");
        Picker with = new Picker(json);
        Outcome second = run(user, new ProgramProposalService.GymRequest(null, true), with);
        assertThat(second.outcome().status()).isEqualTo("open");
        assertThat(with.prompts.getFirst()).contains("Knie eingeschränkt").contains("unterer Rücken eingeschränkt").doesNotContain("Skiunfall");
        JsonNode version = json.readTree(proposalService.documents(user.ownerId(), second.proposalId()).orElseThrow()[0]);
        for (JsonNode day : version.get("days")) {
            for (JsonNode exercise : day.get("exercises")) {
                String pattern = jdbc.queryForObject("select movement_pattern from exercise where id = ?", String.class, UUID.fromString(exercise.get("exerciseId").asString()));
                assertThat(pattern).isNotIn("hinge", "lunge", "jump", "olympic_lift");
            }
        }
        // FR-12: der neue Vorschlag ersetzt den offenen
        assertThat(jdbc.queryForObject("select count(*) from plan_proposal where owner_id = ? and status = 'open'", Integer.class, user.ownerId())).isOne();
        assertThat(jdbc.queryForObject("select count(*) from plan_proposal where owner_id = ? and status = 'superseded'", Integer.class, user.ownerId())).isOne();

        // Widerruf schwärzt die Gesundheitsfakten der Grundlage
        assertThat(push(user, "health-data-consent", consent, "UPDATE", Map.of("revoked", true)).get("status").asString()).isEqualTo("APPLIED");
        String basis = proposalService.documents(user.ownerId(), second.proposalId()).orElseThrow()[1];
        assertThat(basis).doesNotContain("\"section\":\"health\"").doesNotContain("Knie eingeschränkt");
    }

    /** Abnahmekriterium 26: ein mitgenutztes Homegym ist wählbar, ein fremdes nicht (404). */
    @Test
    void acceptanceCriterionTwentySixOffersSharedHomegyms() throws Exception {
        TestUser owner = newUser();
        TestUser member = newUser();
        UUID home = UUID.randomUUID();
        assertThat(push(owner, "gym", home, "COMMUNITY", Map.of("kind", "home", "name", "Garage " + word(), "timeZone", "Europe/Berlin")).get("status").asString()).isEqualTo("APPLIED");
        String token = word() + word() + word();
        Map<String, Object> share = new LinkedHashMap<>();
        share.put("gymId", home.toString());
        share.put("tokenHash", java.util.HexFormat.of().formatHex(java.security.MessageDigest.getInstance("SHA-256").digest(token.getBytes(java.nio.charset.StandardCharsets.UTF_8))));
        share.put("permission", "view");
        share.put("expiresAt", null);
        share.put("revoked", false);
        assertThat(push(owner, "gym-share", UUID.randomUUID(), "CREATE", share).get("status").asString()).isEqualTo("APPLIED");

        // vor dem Mitnutzen: nicht wählbar
        assertThat(json.readTree(read(perform(member, get("/api/program/proposals/gyms"), null).andExpect(status().isOk())).toString()).get("options")).isEmpty();
        assertThatThrownBy(() -> proposalService.begin(member.ownerId(), ProgramProposalService.Trigger.INITIAL, new ProgramProposalService.GymRequest(home, false), null)).isInstanceOf(
            app.gymprint.web.rest.errors.NotFoundException.class
        );
        perform(member, post("/api/gym-shares/join"), Map.of("token", token)).andExpect(status().isOk());
        JsonNode options = read(perform(member, get("/api/program/proposals/gyms"), null).andExpect(status().isOk()));
        assertThat(options.get("options").get(0).get("gymId").asString()).isEqualTo(home.toString());
        assertThat(options.get("options").get(0).get("source").asString()).isEqualTo("home");
        profile(member, "hypertrophy", "beginner", 1, 30);
        Outcome result = run(member, new ProgramProposalService.GymRequest(home, false), new Picker(json));
        assertThat(result.outcome().status()).as(result.outcome().toString()).isIn("open", "failed");
        assertThat(proposalService.find(member.ownerId(), result.proposalId()).orElseThrow().gymId()).isEqualTo(home);
        // das Gym ist im Programm hinterlegt
        assertThat(jdbc.queryForObject("select gym_id from program_settings where owner_id = ?", UUID.class, member.ownerId())).isEqualTo(home);
    }

    /** Ganzer Weg mit ReplayChatModel: Anforderung 202, Hintergrundlauf, Intensitätsanpassung des aktiven Programms. */
    @Test
    void aRequestRunsInTheBackgroundAndAdjustsTheActiveProgram() throws Exception {
        TestUser user = newUser();
        profile(user, "hypertrophy", "intermediate", 3, 60);
        UUID a = plans.createProgramPlan(user.ownerId(), "Tag A", null, List.of(new CoachPlanService.NewPlanExercise(BENCH, 3, 8, 90))).planId();
        UUID b = plans.createProgramPlan(user.ownerId(), "Tag B", null, List.of(new CoachPlanService.NewPlanExercise(ROW, 3, 8, 90))).planId();
        UUID c = plans.createProgramPlan(user.ownerId(), "Tag C", null, List.of(new CoachPlanService.NewPlanExercise(SQUAT, 3, 8, 90))).planId();
        programs.activate(
            user.ownerId(),
            new ProgramService.ProgramDraft(
                "Ganzkörper",
                "Drei Tage",
                "full_body",
                8,
                "agent",
                null,
                List.of(new ProgramService.DayDraft("Tag A", 1, a), new ProgramService.DayDraft("Tag B", 3, b), new ProgramService.DayDraft("Tag C", 5, c))
            )
        );

        JsonNode started = read(perform(user, post("/api/program/proposals"), Map.of("withoutGym", true, "source", "manual")).andExpect(status().isAccepted()));
        assertThat(started.get("status").asString()).isEqualTo("generating");
        UUID id = UUID.fromString(started.get("proposalId").asString());
        // eine zweite manuelle Anforderung während der Erstellung ist gesperrt (409, #109)
        JsonNode again = read(perform(user, post("/api/program/proposals"), Map.of("withoutGym", true, "source", "manual")).andExpect(status().isConflict()));
        assertThat(again.get("errorKey").asString()).isEqualTo("error.program.proposalRunning");

        ProgramProposalService.ProposalView view = await(user, id);
        assertThat(view.status()).as(view.toString()).isEqualTo("open");
        assertThat(view.kind()).isEqualTo("intensity");
        assertThat(view.trigger()).isEqualTo("manual");
        // ohne Gym der feste Hinweis, dass die Ausführbarkeit nicht geprüft ist (FR-23)
        assertThat(view.explanation()).startsWith("Dein Programm bleibt gleich: drei Ganzkörpertage mit Grundübungen.").contains("kein Gym festgelegt").contains("nicht geprüft");
        JsonNode version = json.readTree(proposalService.documents(user.ownerId(), id).orElseThrow()[0]);
        assertThat(version.get("days")).hasSize(3);
        assertThat(version.at("/days/0/programDayId").isNull()).isFalse();
        assertThat(version.at("/days/0/exercises/0/exerciseId").asString()).isEqualTo(BENCH.toString());
        // ohne Historie keine Zielgewichte (FR-17)
        assertThat(version.at("/days/0/exercises/0/targetWeightKg").isNull()).isTrue();
        assertThat(proposalService.changes(user.ownerId(), id)).isEmpty();
        assertThat(jdbc.queryForObject("select count(*) from sync_change where owner_id = ? and entity = 'plan-proposal'", Integer.class, user.ownerId())).isGreaterThanOrEqualTo(2);
    }

    /** Zweimal ungültig: „fehlgeschlagen“ mit Grund und Fehlern in der Grundlage für die Betreuung. */
    @Test
    void anInvalidSelectionFailsAfterTheSecondAttempt() throws Exception {
        TestUser user = newUser();
        profile(user, "hypertrophy", "intermediate", 2, 45);
        JsonNode started = read(perform(user, post("/api/program/proposals"), Map.of("withoutGym", true)).andExpect(status().isAccepted()));
        UUID id = UUID.fromString(started.get("proposalId").asString());
        ProgramProposalService.ProposalView view = await(user, id);
        assertThat(view.status()).isEqualTo("failed");
        assertThat(view.failureReason()).isEqualTo("invalid_output");
        JsonNode basis = json.readTree(proposalService.documents(user.ownerId(), id).orElseThrow()[1]);
        assertThat(basis.get("attempts").asInt()).isEqualTo(2);
        assertThat(basis.get("problems")).isNotEmpty();
    }

    @Test
    void withoutCoachThereIsNoProposalAndTheDailyLimitApplies() throws Exception {
        TestUser user = newUser();
        AiTestSupport.reset(tx, configs, platform);
        perform(user, post("/api/program/proposals"), Map.of("withoutGym", true)).andExpect(status().isServiceUnavailable());
        assertThat(jdbc.queryForObject("select count(*) from plan_proposal where owner_id = ?", Integer.class, user.ownerId())).isZero();

        jdbc.update(
            "insert into program_settings (id, version, created_at, updated_at, owner_id, auto_update, manual_triggers, manual_triggers_on, field_clock) values (?, 0, now(), now(), ?, true, ?, current_date, '')",
            user.ownerId(),
            user.ownerId(),
            ProgramProposalService.MANUAL_LIMIT
        );
        jdbc.update("update program_settings set manual_triggers_on = ? where owner_id = ?", java.time.LocalDate.now(programs.zoneOf(user.ownerId(), null)), user.ownerId());
        assertThatThrownBy(() -> proposalService.begin(user.ownerId(), ProgramProposalService.Trigger.MANUAL, new ProgramProposalService.GymRequest(null, true), null))
            .isInstanceOf(GymprintException.class)
            .extracting(e -> ((GymprintException) e).getErrorKey())
            .isEqualTo("error.program.proposalLimit");
        // fremdes, nicht lesbares Gym: 404
        replayActive();
        perform(newUser(), post("/api/program/proposals"), Map.of("gymId", UUID.randomUUID())).andExpect(status().isNotFound());
    }

    // --- Hilfen ------------------------------------------------------------------------------------------------------

    record Outcome(UUID proposalId, ProgramProposalJob.Outcome outcome) {}

    private Outcome run(TestUser user, ProgramProposalService.GymRequest gym, Picker picker) {
        ProgramProposalService.Started started = proposalService.begin(user.ownerId(), ProgramProposalService.Trigger.INITIAL, gym, null);
        try (AiRun run = anonymizer.begin(user.ownerId(), AiTask.PLAN_GENERATION)) {
            return new Outcome(started.proposalId(), job.run(user.ownerId(), started.proposalId(), run, picker, (prompt, max) -> Optional.empty()));
        }
    }

    private ProgramProposalService.ProposalView await(TestUser user, UUID id) throws InterruptedException {
        Instant until = Instant.now().plusSeconds(20);
        while (Instant.now().isBefore(until)) {
            ProgramProposalService.ProposalView view = proposalService.find(user.ownerId(), id).orElseThrow();
            if (!"generating".equals(view.status())) {
                return view;
            }
            Thread.sleep(100);
        }
        throw new AssertionError("Vorschlag blieb in Erstellung");
    }

    /** Testmodell: wählt je Position die erste noch freie erlaubte Übung und die Untergrenzen; begründet jede Position. */
    static final class Picker implements ToolModel {

        final List<String> prompts = new ArrayList<>();
        private final JsonMapper json;

        Picker(JsonMapper json) {
            this.json = json;
        }

        @Override
        public Optional<String> complete(Structured request) {
            prompts.add(request.prompt());
            JsonNode schema = json.readTree(request.schema());
            String fact = schema.at("/properties/changes/items/properties/facts/items/enum/0").asString();
            ObjectNode root = json.createObjectNode();
            root.put("name", "Testprogramm");
            ObjectNode days = root.putObject("days");
            ArrayNode changes = root.putArray("changes");
            schema
                .at("/properties/days/properties")
                .properties()
                .forEach(day -> {
                    ObjectNode exercises = days.putObject(day.getKey()).putObject("exercises");
                    Set<String> used = new HashSet<>();
                    day
                        .getValue()
                        .at("/properties/exercises/properties")
                        .properties()
                        .forEach(position -> {
                            JsonNode fields = position.getValue().get("properties");
                            String chosen = null;
                            for (JsonNode option : fields.at("/exerciseId/enum")) {
                                if (used.add(option.asString())) {
                                    chosen = option.asString();
                                    break;
                                }
                            }
                            ObjectNode item = exercises.putObject(position.getKey());
                            item.put("exerciseId", chosen);
                            item.put("sets", 3);
                            item.put("reps", fields.at("/reps/minimum").asInt());
                            item.put("restSeconds", fields.at("/restSeconds/minimum").asInt());
                            ObjectNode change = changes.addObject();
                            change.put("day", day.getKey());
                            change.put("position", position.getKey());
                            change.put("reason", "goal_change");
                            change.put("explanation", "Passt zum Ziel.");
                            change.putArray("facts").add(fact);
                        });
                    ObjectNode change = changes.addObject();
                    change.put("day", day.getKey());
                    change.put("position", "");
                    change.put("reason", "new_program");
                    change.put("explanation", "Neuer Tag für das Ziel.");
                    change.putArray("facts").add(fact);
                });
            return Optional.of(root.toString());
        }
    }

    private static JsonNode find(JsonNode version, UUID exerciseId) {
        for (JsonNode day : version.get("days")) {
            for (JsonNode exercise : day.get("exercises")) {
                if (exercise.get("exerciseId").asString().equals(exerciseId.toString())) {
                    return exercise;
                }
            }
        }
        throw new AssertionError("Übung fehlt");
    }

    private List<UUID> library(String equipment, int limit) {
        return jdbc.queryForList("select id from exercise where owner_id is null and equipment = ? order by (movement_pattern = 'horizontal_press') desc, slug limit ?", UUID.class, equipment, limit);
    }

    private void profile(TestUser user, String goal, String experience, int days, int minutes) throws Exception {
        Map<String, Object> profile = new LinkedHashMap<>();
        profile.put("mainGoal", goal);
        profile.put("experience", experience);
        profile.put("daysPerWeek", days);
        profile.put("sessionMinutes", minutes);
        JsonNode result = push(user, "fitness-profile", user.ownerId(), "CREATE", profile);
        assertThat(result.get("status").asString()).as(result.toString()).isEqualTo("APPLIED");
    }

    private void preference(TestUser user, UUID gym) throws Exception {
        assertThat(push(user, "gym-preference", user.ownerId(), "CREATE", Map.of("homeGymId", gym.toString())).get("status").asString()).isEqualTo("APPLIED");
    }

    private UUID publicGym(TestUser user) throws Exception {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("name", "Studio " + word());
        body.put("city", "Ort " + word());
        body.put("country", "DE");
        body.put("createDespiteDuplicates", true);
        return UUID.fromString(read(perform(user, post("/api/gyms"), body).andExpect(status().isCreated())).get("id").asString());
    }

    private UUID model(TestUser user, String name, String type, List<UUID> exercises) throws Exception {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("name", name);
        body.put("typeId", type);
        body.put("exerciseIds", exercises);
        return UUID.fromString(read(perform(user, post("/api/equipment-models"), body).andExpect(status().isCreated())).get("model").get("id").asString());
    }

    private void adopt(TestUser user, UUID gym, UUID model, Map<String, Object> values) throws Exception {
        Map<String, Object> body = new LinkedHashMap<>(values);
        body.put("modelId", model);
        perform(user, post("/api/gyms/" + gym + "/equipment"), body).andExpect(status().isCreated());
    }

    private void session(TestUser user, UUID exerciseId, int weightKg, int reps) throws Exception {
        Map<String, Object> set = new LinkedHashMap<>();
        set.put("id", UUID.randomUUID().toString());
        set.put("weightKg", weightKg);
        set.put("reps", reps);
        Map<String, Object> exercise = new LinkedHashMap<>();
        exercise.put("id", UUID.randomUUID().toString());
        exercise.put("exerciseId", exerciseId.toString());
        exercise.put("exerciseName", "Drücken");
        exercise.put("trackingType", "reps_weight");
        exercise.put("sets", List.of(set));
        Map<String, Object> patch = new LinkedHashMap<>();
        patch.put("planName", "Frei");
        patch.put("startedAt", Instant.now().minus(Duration.ofDays(3)).toString());
        patch.put("endedAt", Instant.now().minus(Duration.ofDays(3)).plusSeconds(3_600).toString());
        patch.put("exercises", List.of(exercise));
        JsonNode result = push(user, "workout-session", UUID.randomUUID(), "CREATE", patch);
        assertThat(result.get("status").asString()).as(result.toString()).isEqualTo("APPLIED");
    }

    private static String word() {
        StringBuilder word = new StringBuilder();
        for (int i = 0; i < 8; i++) {
            word.append((char) ('a' + ThreadLocalRandom.current().nextInt(26)));
        }
        return word.toString();
    }

    private JsonNode push(TestUser user, String entity, UUID id, String op, Map<String, Object> patch) throws Exception {
        Map<String, Object> operation = new LinkedHashMap<>();
        operation.put("idempotencyKey", UUID.randomUUID());
        operation.put("entity", entity);
        operation.put("id", id);
        operation.put("op", op);
        operation.put("patch", patch);
        operation.put("clientTs", Instant.now());
        return read(perform(user, post("/api/sync/push"), Map.of("operations", List.of(operation))).andExpect(status().isOk())).get("results").get(0);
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
}
