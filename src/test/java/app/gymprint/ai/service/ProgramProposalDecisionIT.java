package app.gymprint.ai.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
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
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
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
 * Akzeptanzkriterien aus #108 (docs/02 §3.7.9 „Entscheidung des Sportlers“): Annahme, Teilannahme mit Abnahmekriterium
 * 10, Ablehnung, Rückfrage, konkurrierende eigene Änderungen und laufendes Training. Vorschläge entstehen über
 * {@link ProgramProposalJob} mit Testmodellen, die wie ein Modell nur aus Schema und Prompt wählen.
 */
class ProgramProposalDecisionIT extends AbstractRepositoryIT {

    @Autowired
    private ProgramProposalService proposalService;

    @Autowired
    private ProgramProposalJob job;

    @Autowired
    private AiAnonymizer anonymizer;

    @Autowired
    private CoachPlanService plans;

    @Autowired
    private ProgramService programs;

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
     * Abnahmekriterium 10: drei Austausche, einer behalten, Rest angenommen: zwei neue und eine bisherige Übung im
     * Programm. Der nächste reguläre Vorschlag versucht denselben Austausch, darf ihn aber nicht mehr anbieten. Dazu:
     * Hinweis auf eigene Änderungen nach dem Vorschlag und ein laufendes Training, das sich nicht ändert.
     */
    @Test
    void acceptanceCriterionTenKeepsARejectedExchangeOutOfTheNextProposal() throws Exception {
        TestUser user = newUser();
        profile(user, "hypertrophy", "advanced", 1, 90);
        List<UUID> day = jdbc.queryForList(
            "select id from exercise where owner_id is null and equipment in ('dumbbell', 'machine', 'cable') and movement_pattern in ('horizontal_press', 'horizontal_pull', 'vertical_press', 'vertical_pull', 'squat', 'elbow_flexion', 'elbow_extension') and review_status = 'reviewed' order by slug limit 9",
            UUID.class
        );
        assertThat(day).hasSize(9);
        UUID plan = plans.createProgramPlan(user.ownerId(), "Ganzkörper", null, day.stream().map(id -> new CoachPlanService.NewPlanExercise(id, 3, 10, 90)).toList()).planId();
        ProgramService.ActiveProgram program = programs.activate(
            user.ownerId(),
            new ProgramService.ProgramDraft("Mein Programm", "Ein Tag", "full_body", 8, "agent", null, List.of(new ProgramService.DayDraft("Ganzkörper", 2, plan)))
        );
        UUID programDay = program.days().getFirst().id();
        // eine Übung ausgeschlossen: Pflicht zum Austausch, damit umgebaut wird
        exclude(user, day.getFirst());

        Exchanger first = new Exchanger(json, 2, Map.of());
        UUID proposalId = run(user, ProgramProposalService.Trigger.MANUAL, first, null);
        assertThat(proposalService.find(user.ownerId(), proposalId).orElseThrow().status()).isEqualTo("open");
        List<Map<String, Object>> exchanges = jdbc.queryForList(
            "select id, old_exercise_id, new_exercise_id from proposal_change where proposal_id = ? and kind = 'exchange' order by position",
            proposalId
        );
        assertThat(exchanges).hasSize(3);
        Map<String, Object> rejected = exchanges.stream().filter(c -> !day.getFirst().equals(c.get("old_exercise_id"))).findFirst().orElseThrow();
        UUID rejectedOld = (UUID) rejected.get("old_exercise_id");
        UUID rejectedNew = (UUID) rejected.get("new_exercise_id");
        List<UUID> acceptedNew = exchanges.stream().filter(c -> c != rejected).map(c -> (UUID) c.get("new_exercise_id")).toList();

        // laufendes Training mit eigener Kopie des Plans
        UUID workout = UUID.randomUUID();
        Map<String, Object> state = Map.of("exercises", List.of(Map.of("exerciseId", day.get(1).toString(), "sets", List.of())));
        assertThat(push(user, "active-workout", workout, "CREATE", Map.of("startedAt", Instant.now().toString(), "planId", plan.toString(), "state", state)).get("status").asString()).isEqualTo("APPLIED");
        String stateBefore = jdbc.queryForObject("select state from active_workout where id = ?", String.class, workout);

        // eigene Änderung nach dem Vorschlag (an einer Übung, die der Vorschlag nicht betrifft): erst Hinweis, dann Annahme
        jdbc.update(
            "insert into program_manual_change (id, version, created_at, updated_at, owner_id, program_day_id, exercise_id, field, before_value, after_value, changed_at) values (?, 0, now(), now(), ?, ?, ?, 'sets', '3', '4', now())",
            UUID.randomUUID(),
            user.ownerId(),
            programDay,
            UUID.randomUUID()
        );
        Map<String, Object> keep = Map.of("keptChangeIds", List.of(rejected.get("id")));
        perform(user, post("/api/program/proposals/" + proposalId + "/accept"), keep)
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.errorKey").value("error.program.proposalManualChanges"))
            .andExpect(jsonPath("$.manualChanges").value(1));
        assertThat(programs.active(user.ownerId()).orElseThrow().versionNumber()).isEqualTo(1);
        Map<String, Object> confirmed = new LinkedHashMap<>(keep);
        confirmed.put("acknowledgeManualChanges", true);
        JsonNode result = read(perform(user, post("/api/program/proposals/" + proposalId + "/accept"), confirmed).andExpect(status().isOk()));
        assertThat(result.get("status").asString()).isEqualTo("partially_accepted");
        assertThat(result.get("accepted").asInt()).isEqualTo(2);
        assertThat(result.get("kept").asInt()).isEqualTo(1);

        ProgramService.ActiveProgram after = programs.active(user.ownerId()).orElseThrow();
        assertThat(after.versionNumber()).isEqualTo(2);
        assertThat(after.days()).singleElement().satisfies(d -> assertThat(d.planId()).isEqualTo(plan));
        List<UUID> now = jdbc.queryForList("select exercise_id from plan_exercise where plan_id = ? order by position", UUID.class, plan);
        assertThat(now).hasSize(9).contains(rejectedOld).doesNotContain(rejectedNew, day.getFirst()).containsAll(acceptedNew);
        assertThat(jdbc.queryForObject("select origin from workout_plan where id = ?", String.class, plan)).isEqualTo("ai_program");
        assertThat(jdbc.queryForObject("select decision from proposal_change where id = ?", String.class, rejected.get("id"))).isEqualTo("rejected");
        assertThat(jdbc.queryForObject("select count(*) from proposal_change where proposal_id = ? and decision = 'accepted'", Integer.class, proposalId)).isEqualTo(
            jdbc.queryForObject("select count(*) from proposal_change where proposal_id = ?", Integer.class, proposalId) - 1
        );
        // Abnahmekriterium „laufendes Training ändert sich nicht“
        assertThat(jdbc.queryForObject("select state from active_workout where id = ?", String.class, workout)).isEqualTo(stateBefore);
        // entschieden: keine zweite Entscheidung
        perform(user, post("/api/program/proposals/" + proposalId + "/reject"), Map.of()).andExpect(status().isConflict()).andExpect(jsonPath("$.errorKey").value("error.program.proposalClosed"));

        // nächster regulärer Vorschlag: neue Pflicht an anderer Stelle, das Modell versucht denselben Austausch
        UUID other = now.stream().filter(id -> !id.equals(rejectedOld) && !acceptedNew.contains(id)).findFirst().orElseThrow();
        exclude(user, other);
        String oldRef = slug(rejectedOld);
        Exchanger second = new Exchanger(json, 2, Map.of(oldRef, slug(rejectedNew)));
        UUID next = run(user, ProgramProposalService.Trigger.MANUAL, second, null);
        assertThat(proposalService.find(user.ownerId(), next).orElseThrow().status()).as(String.valueOf(second.prompts)).isEqualTo("open");
        assertThat(second.tried).contains(oldRef);
        JsonNode basis = json.readTree(proposalService.documents(user.ownerId(), next).orElseThrow()[1]);
        boolean found = false;
        for (JsonNode position : basis.at("/frame/days/0/positions")) {
            if (position.get("candidates").toString().contains(rejectedOld.toString())) {
                found = true;
                assertThat(position.get("candidates").toString()).doesNotContain(rejectedNew.toString());
            }
        }
        assertThat(found).isTrue();
        JsonNode version = json.readTree(proposalService.documents(user.ownerId(), next).orElseThrow()[0]);
        for (JsonNode exercise : version.at("/days/0/exercises")) {
            if (rejectedOld.toString().equals(exercise.path("previousExerciseId").asString())) {
                assertThat(exercise.get("exerciseId").asString()).isNotEqualTo(rejectedNew.toString());
            }
        }
        assertThat(jdbc.queryForObject("select count(*) from proposal_change where proposal_id = ? and old_exercise_id = ? and new_exercise_id = ?", Integer.class, next, rejectedOld, rejectedNew)).isZero();
    }

    /** Vor der Annahme des ersten Vorschlags keine Pläne (FA-PROG-06), danach tragen sie „KI Programm“ (FA-PROG-17). */
    @Test
    void theFirstProposalCreatesPlansOnlyWhenAccepted() throws Exception {
        TestUser user = newUser();
        profile(user, "hypertrophy", "intermediate", 2, 45);
        UUID proposalId = run(user, ProgramProposalService.Trigger.INITIAL, new ProgramProposalIT.Picker(json), null);
        assertThat(proposalService.find(user.ownerId(), proposalId).orElseThrow().status()).isEqualTo("open");
        assertThat(jdbc.queryForObject("select count(*) from workout_plan where owner_id = ?", Integer.class, user.ownerId())).isZero();
        assertThat(programs.active(user.ownerId())).isEmpty();
        expectNotFoundForOtherUser(post("/api/program/proposals/" + proposalId + "/accept").contentType(MediaType.APPLICATION_JSON).content("{}"));
        expectNotFoundForOtherUser(post("/api/program/proposals/" + proposalId + "/reject").contentType(MediaType.APPLICATION_JSON).content("{}"));
        expectNotFoundForOtherUser(post("/api/program/proposals/" + proposalId + "/follow-up").contentType(MediaType.APPLICATION_JSON).content("{\"text\":\"Bitte keine Beinpresse\"}"));

        // Tage eines neuen Programms gibt es nur zusammen
        UUID dayChange = jdbc.queryForObject("select id from proposal_change where proposal_id = ? order by position limit 1", UUID.class, proposalId);
        perform(user, post("/api/program/proposals/" + proposalId + "/accept"), Map.of("keptChangeIds", List.of(dayChange)))
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.errorKey").value("error.program.proposalMix"))
            .andExpect(jsonPath("$.changeId").value(dayChange.toString()))
            .andExpect(jsonPath("$.problem").value("day"));

        JsonNode result = read(perform(user, post("/api/program/proposals/" + proposalId + "/accept"), Map.of()).andExpect(status().isOk()));
        assertThat(result.get("status").asString()).isEqualTo("accepted");
        ProgramService.ActiveProgram program = programs.active(user.ownerId()).orElseThrow();
        assertThat(program.days()).hasSize(2);
        assertThat(program.origin()).isEqualTo("agent");
        assertThat(jdbc.queryForList("select origin from workout_plan where owner_id = ?", String.class, user.ownerId())).hasSize(2).containsOnly("ai_program");
        JsonNode version = json.readTree(proposalService.documents(user.ownerId(), proposalId).orElseThrow()[0]);
        for (int d = 0; d < 2; d++) {
            List<String> proposed = new ArrayList<>();
            version.at("/days/" + d + "/exercises").forEach(e -> proposed.add(e.get("exerciseId").asString()));
            List<String> stored = jdbc.queryForList("select exercise_id::text from plan_exercise where plan_id = ? order by position", String.class, program.days().get(d).planId());
            assertThat(stored).containsExactlyElementsOf(proposed);
        }
        assertThat(jdbc.queryForObject("select count(*) from sync_change where owner_id = ? and entity = 'plan-proposal'", Integer.class, user.ownerId())).isGreaterThanOrEqualTo(3);
    }

    /** Ablehnen mit oder ohne Grund lässt die bisherige Version aktiv. */
    @Test
    void rejectingKeepsTheActiveVersion() throws Exception {
        TestUser user = newUser();
        profile(user, "hypertrophy", "intermediate", 1, 45);
        UUID plan = plans.createProgramPlan(user.ownerId(), "Tag A", null, List.of(new CoachPlanService.NewPlanExercise(Exercise.libraryId("ex-bench-press"), 3, 8, 90))).planId();
        UUID version = programs
            .activate(user.ownerId(), new ProgramService.ProgramDraft("Programm", null, "full_body", null, "agent", null, List.of(new ProgramService.DayDraft("Tag A", 1, plan))))
            .versionId();

        UUID first = run(user, ProgramProposalService.Trigger.MANUAL, new Exchanger(json, 0, Map.of()), null);
        perform(user, post("/api/program/proposals/" + first + "/reject"), Map.of("reasons", List.of("unknown"))).andExpect(status().isBadRequest());
        JsonNode rejected = read(perform(user, post("/api/program/proposals/" + first + "/reject"), Map.of("reasons", List.of("too_hard", "schedule"), "text", "Zu viel auf einmal")).andExpect(status().isOk()));
        assertThat(rejected.get("status").asString()).isEqualTo("rejected");
        assertThat(programs.active(user.ownerId()).orElseThrow().versionId()).isEqualTo(version);
        JsonNode reason = json.readTree(jdbc.queryForObject("select rejection_reason from plan_proposal where id = ?", String.class, first));
        assertThat(reason.get("reasons").toString()).isEqualTo("[\"too_hard\",\"schedule\"]");
        assertThat(reason.get("text").asString()).isEqualTo("Zu viel auf einmal");
        assertThat(jdbc.queryForObject("select decided_at from plan_proposal where id = ?", Instant.class, first)).isNotNull();

        UUID second = run(user, ProgramProposalService.Trigger.MANUAL, new Exchanger(json, 0, Map.of()), null);
        perform(user, post("/api/program/proposals/" + second + "/reject"), null).andExpect(status().isOk());
        assertThat(jdbc.queryForObject("select rejection_reason from plan_proposal where id = ?", String.class, second)).isNull();
        assertThat(programs.active(user.ownerId()).orElseThrow().versionId()).isEqualTo(version);
        // abgelaufen: keine Entscheidung mehr (FA-PROG-15)
        UUID third = run(user, ProgramProposalService.Trigger.MANUAL, new Exchanger(json, 0, Map.of()), null);
        jdbc.update("update plan_proposal set valid_until = now() - interval '1 minute' where id = ?", third);
        perform(user, post("/api/program/proposals/" + third + "/accept"), Map.of()).andExpect(status().isConflict()).andExpect(jsonPath("$.errorKey").value("error.program.proposalExpired"));
        assertThat(programs.active(user.ownerId()).orElseThrow().versionId()).isEqualTo(version);
    }

    /** FA-PROG-13: „Bitte keine Beinpresse“ ergibt einen überarbeiteten Vorschlag ohne Beinpresse, der den bisherigen ersetzt. */
    @Test
    void aFollowUpWithoutLegPressReplacesTheProposal() throws Exception {
        TestUser user = newUser();
        profile(user, "hypertrophy", "intermediate", 2, 60);
        UUID first = run(user, ProgramProposalService.Trigger.INITIAL, new ProgramProposalIT.Picker(json), null);
        JsonNode firstBasis = json.readTree(proposalService.documents(user.ownerId(), first).orElseThrow()[1]);
        assertThat(legPresses(firstBasis)).as("Ausgangslage: Beinpressen unter den Kandidaten").isPositive();

        // Endpunkt: nur zu einem offenen eigenen Vorschlag, mit Auslöser „Rückfrage“
        perform(user, post("/api/program/proposals/" + first + "/follow-up"), Map.of("text", " ")).andExpect(status().isBadRequest());

        WishPicker picker = new WishPicker(json, "{\"excludeExercises\":[\"Beinpresse\"],\"avoidEquipment\":[],\"preferEquipment\":[]}");
        UUID second = run(user, ProgramProposalService.Trigger.FOLLOW_UP, picker, "Bitte keine Beinpresse");
        ProgramProposalService.ProposalView view = proposalService.find(user.ownerId(), second).orElseThrow();
        assertThat(view.status()).isEqualTo("open");
        assertThat(view.trigger()).isEqualTo("follow_up");
        assertThat(proposalService.find(user.ownerId(), first).orElseThrow().status()).isEqualTo("superseded");
        assertThat(jdbc.queryForObject("select previous_proposal_id from plan_proposal where id = ?", UUID.class, second)).isEqualTo(first);
        assertThat(picker.wishPrompts).singleElement().satisfies(p -> assertThat(p).contains("Bitte keine Beinpresse"));
        JsonNode basis = json.readTree(proposalService.documents(user.ownerId(), second).orElseThrow()[1]);
        assertThat(legPresses(basis)).isZero();
        assertThat(basis.get("facts").toString()).contains("Auf Wunsch ausgeschlossen");
        JsonNode version = json.readTree(proposalService.documents(user.ownerId(), second).orElseThrow()[0]);
        for (JsonNode day : version.get("days")) {
            for (JsonNode exercise : day.get("exercises")) {
                assertThat(name(UUID.fromString(exercise.get("exerciseId").asString()))).doesNotContainIgnoringCase("beinpresse");
            }
        }

        // ohne Modellantwort erkennt die Regel die Verneinung allein
        WishPicker silent = new WishPicker(json, null);
        UUID third = run(user, ProgramProposalService.Trigger.FOLLOW_UP, silent, "Bitte keine Beinpresse mehr");
        assertThat(legPresses(json.readTree(proposalService.documents(user.ownerId(), third).orElseThrow()[1]))).isZero();

        // geschlossener Vorschlag: keine Rückfrage
        perform(user, post("/api/program/proposals/" + first + "/follow-up"), Map.of("text", "Mehr Rücken")).andExpect(status().isConflict());
    }

    /**
     * Austausch und angepasste Belastung innerhalb eines Supersatzes: die Gruppe bleibt erhalten (sonst wäre sie mit
     * Lücke ungültig und die Annahme schlüge fehl), dieselbe Übung behält ID und Erfassungsart.
     */
    @Test
    void acceptingKeepsSupersetsIntact() throws Exception {
        TestUser user = newUser();
        List<UUID> day = List.of(Exercise.libraryId("ex-bench-press"), Exercise.libraryId("ex-row"), Exercise.libraryId("ex-squat"));
        UUID plan = plans.createProgramPlan(user.ownerId(), "Tag A", null, day.stream().map(id -> new CoachPlanService.NewPlanExercise(id, 3, 10, 90)).toList()).planId();
        UUID group = UUID.randomUUID();
        jdbc.update("update plan_exercise set group_id = ?, group_type = 'superset', group_params = '{\"rounds\":3}' where plan_id = ?", group, plan);
        jdbc.update("update plan_exercise set tracking_type = 'reps_bodyweight' where plan_id = ? and exercise_id = ?", plan, day.get(2));
        ProgramService.ActiveProgram program = programs.activate(
            user.ownerId(),
            new ProgramService.ProgramDraft("Programm", null, "full_body", null, "agent", null, List.of(new ProgramService.DayDraft("Tag A", 1, plan)))
        );
        ProgramService.DayView view = program.days().getFirst();
        Map<UUID, UUID> planExerciseIds = new HashMap<>();
        jdbc.queryForList("select id, exercise_id from plan_exercise where plan_id = ?", plan).forEach(row -> planExerciseIds.put((UUID) row.get("exercise_id"), (UUID) row.get("id")));
        UUID replacement = Exercise.libraryId("ex-deficit-push-ups");

        UUID proposalId = proposalService.begin(user.ownerId(), ProgramProposalService.Trigger.MANUAL, new ProgramProposalService.GymRequest(null, true), null).proposalId();
        ObjectNode version = json.createObjectNode();
        version.put("name", "Programm");
        version.put("split", "full_body");
        version.put("gymChecked", false);
        ObjectNode dayNode = version.putArray("days").addObject();
        dayNode.put("index", 0);
        dayNode.put("programDayId", view.id().toString());
        dayNode.put("planId", plan.toString());
        dayNode.put("label", "Tag A");
        ArrayNode items = dayNode.putArray("exercises");
        for (int i = 0; i < day.size(); i++) {
            ObjectNode item = items.addObject();
            item.put("exerciseId", (i == 1 ? replacement : day.get(i)).toString());
            item.put("slotKey", "slot-" + i);
            item.put("trackingType", "reps_weight");
            item.put("sets", i == 2 ? 4 : 3);
            item.put("reps", i == 2 ? 8 : 10);
            item.put("restSeconds", 90);
            item.put("targetWeightKg", 40);
            item.put("previousExerciseId", day.get(i).toString());
        }
        proposalService.complete(
            user.ownerId(),
            proposalId,
            new ProgramProposalService.Completed(
                "rebuild",
                "manual",
                "Test",
                json.writeValueAsString(version),
                "{\"facts\":[]}",
                List.of(
                    new ProgramProposalService.ChangeDraft("exchange", 0, "Tag A", "slot-1", day.get(1), replacement, "variety", "Abwechslung", List.of()),
                    new ProgramProposalService.ChangeDraft("intensity", 0, "Tag A", "slot-2", day.get(2), day.get(2), "stagnation", "Mehr Sätze", List.of())
                )
            )
        );

        JsonNode result = read(perform(user, post("/api/program/proposals/" + proposalId + "/accept"), Map.of()).andExpect(status().isOk()));
        assertThat(result.get("accepted").asInt()).isEqualTo(2);
        List<Map<String, Object>> rows = jdbc.queryForList("select id, exercise_id, group_id, group_type, tracking_type from plan_exercise where plan_id = ? order by position", plan);
        assertThat(rows).extracting(row -> row.get("exercise_id")).containsExactly(day.get(0), replacement, day.get(2));
        assertThat(rows).allSatisfy(row -> {
            assertThat(row.get("group_id")).isEqualTo(group);
            assertThat(row.get("group_type")).isEqualTo("superset");
        });
        assertThat(rows.get(2).get("id")).isEqualTo(planExerciseIds.get(day.get(2)));
        assertThat(rows.get(2).get("tracking_type")).isEqualTo("reps_bodyweight");
        UUID squat = (UUID) rows.get(2).get("id");
        assertThat(jdbc.queryForObject("select count(*) from plan_set_template where plan_exercise_id = ?", Integer.class, squat)).isEqualTo(4);
        assertThat(jdbc.queryForObject("select count(*) from plan_set_template where plan_exercise_id = ? and weight_kg is not null", Integer.class, squat)).isZero();
    }

    // --- Hilfen ------------------------------------------------------------------------------------------------------

    private UUID run(TestUser user, ProgramProposalService.Trigger trigger, ToolModel model, String feedback) {
        ProgramProposalService.Started started = proposalService.begin(user.ownerId(), trigger, new ProgramProposalService.GymRequest(null, true), feedback);
        try (AiRun run = anonymizer.begin(user.ownerId(), AiTask.PLAN_GENERATION)) {
            ProgramProposalJob.Outcome outcome = job.run(user.ownerId(), started.proposalId(), run, model, (prompt, max) -> Optional.empty());
            assertThat(outcome.status()).as(outcome.toString()).isEqualTo("open");
        }
        return started.proposalId();
    }

    private int legPresses(JsonNode basis) {
        Set<String> ids = new HashSet<>();
        basis.at("/frame/days").forEach(day -> day.get("positions").forEach(p -> p.get("candidates").forEach(c -> ids.add(c.asString()))));
        int count = 0;
        for (String id : ids) {
            if (name(UUID.fromString(id)).toLowerCase(java.util.Locale.ROOT).contains("beinpresse")) {
                count++;
            }
        }
        return count;
    }

    private String name(UUID id) {
        return jdbc.queryForObject("select name_de from exercise where id = ?", String.class, id);
    }

    private String slug(UUID id) {
        return jdbc.queryForObject("select slug from exercise where id = ?", String.class, id);
    }

    private void exclude(TestUser user, UUID exerciseId) throws Exception {
        Map<String, Object> patch = Map.of("exerciseId", exerciseId.toString(), "kind", "excluded");
        assertThat(push(user, "exercise-preference", app.gymprint.profile.service.ProfileIds.exercisePreference(user.ownerId(), exerciseId), "CREATE", patch).get("status").asString()).isEqualTo("APPLIED");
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

    /** Antwortet auf den Schema-Aufruf der Rückfrage mit {@code wish} (leer = keine Antwort), sonst wie {@link ProgramProposalIT.Picker}. */
    static final class WishPicker implements ToolModel {

        final List<String> wishPrompts = new ArrayList<>();
        private final ProgramProposalIT.Picker picker;
        private final String wish;

        WishPicker(JsonMapper json, String wish) {
            this.picker = new ProgramProposalIT.Picker(json);
            this.wish = wish;
        }

        @Override
        public Optional<String> complete(Structured request) {
            if (request.schema().contains("excludeExercises")) {
                wishPrompts.add(request.prompt());
                return Optional.ofNullable(wish);
            }
            return picker.complete(request);
        }
    }

    /**
     * Testmodell für Aktualisierungen: liest aus dem Prompt je Position die bisherige Übung, ob sie ersetzt werden muss,
     * und die erlaubten IDs. Pflichtpositionen bekommen die erste erlaubte, sonst tauscht es bis zu {@code regular}
     * Positionen gegen die erste andere erlaubte, bei {@code wanted} gegen die gewünschte, und lässt die Position, wenn
     * diese nicht erlaubt ist („versucht denselben Austausch“). Sätze und Wiederholungen bleiben.
     */
    static final class Exchanger implements ToolModel {

        private static final Pattern DAY = Pattern.compile("^(d\\d+) = ");
        private static final Pattern POSITION = Pattern.compile("^\\s+(\\S+): [^,]+, bisher (\\S+) (\\d+)x(\\S+)(?:, Pause (\\d+) s)?(, MUSS ersetzt werden)?(?:, beibehalten)?, erlaubt: (.*)$");

        final List<String> prompts = new ArrayList<>();
        final Set<String> tried = new HashSet<>();
        private final JsonMapper json;
        private final int regular;
        private final Map<String, String> wanted;

        Exchanger(JsonMapper json, int regular, Map<String, String> wanted) {
            this.json = json;
            this.regular = regular;
            this.wanted = wanted;
        }

        @Override
        public Optional<String> complete(Structured request) {
            prompts.add(request.prompt());
            JsonNode schema = json.readTree(request.schema());
            String fact = schema.at("/properties/changes/items/properties/facts/items/enum/0").asString();
            ObjectNode root = json.createObjectNode();
            root.put("name", "Umbau");
            ObjectNode days = root.putObject("days");
            ArrayNode changes = root.putArray("changes");
            String dayKey = null;
            int budget = regular;
            Map<String, ObjectNode> exercises = new HashMap<>();
            for (String line : request.prompt().split("\n")) {
                Matcher dayMatch = DAY.matcher(line);
                if (dayMatch.find()) {
                    dayKey = dayMatch.group(1);
                    exercises.put(dayKey, days.putObject(dayKey).putObject("exercises"));
                    continue;
                }
                Matcher m = POSITION.matcher(line);
                if (dayKey == null || !m.find()) {
                    continue;
                }
                String key = m.group(1);
                String current = m.group(2);
                int sets = Integer.parseInt(m.group(3));
                boolean must = m.group(6) != null;
                List<String> allowed = List.of(m.group(7).split(", "));
                JsonNode fields = schema.at("/properties/days/properties/" + dayKey + "/properties/exercises/properties/" + key + "/properties");
                String chosen = current;
                if (must) {
                    chosen = allowed.getFirst();
                } else if (wanted.containsKey(current)) {
                    tried.add(current);
                    chosen = allowed.contains(wanted.get(current)) ? wanted.get(current) : current;
                } else if (budget > 0 && wanted.isEmpty()) {
                    Optional<String> other = allowed.stream().filter(id -> !id.equals(current)).findFirst();
                    if (other.isPresent()) {
                        chosen = other.get();
                        budget--;
                    }
                }
                ObjectNode item = exercises.get(dayKey).putObject(key);
                item.put("exerciseId", chosen);
                item.put("sets", sets);
                int reps = m.group(4).matches("\\d+") ? Integer.parseInt(m.group(4)) : fields.at("/reps/minimum").asInt();
                item.put("reps", reps);
                item.put("restSeconds", m.group(5) != null ? Integer.parseInt(m.group(5)) : fields.at("/restSeconds/minimum").asInt());
                if (!chosen.equals(current)) {
                    ObjectNode change = changes.addObject();
                    change.put("day", dayKey);
                    change.put("position", key);
                    change.put("reason", must ? "equipment_unavailable" : "variety");
                    change.put("explanation", "Abwechslung nach langer Laufzeit.");
                    change.putArray("facts").add(fact);
                }
            }
            return Optional.of(root.toString());
        }
    }
}
