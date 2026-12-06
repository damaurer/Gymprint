package app.gymprint.program;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.oidcLogin;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.exercise.domain.Exercise;
import app.gymprint.plan.service.CoachPlanService;
import app.gymprint.program.service.ProgramProposalService;
import app.gymprint.program.service.ProgramReverts;
import app.gymprint.program.service.ProgramRules;
import app.gymprint.program.service.ProgramRulesService;
import app.gymprint.program.service.ProgramService;
import app.gymprint.security.AuthoritiesConstants;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import app.gymprint.web.rest.errors.GymprintException;
import java.time.Instant;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.request.RequestPostProcessor;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Akzeptanzkriterien aus #110: Versionsverlauf mit gesichertem Inhalt, Rückkehr zu einer früheren Version mit eigenen
 * Änderungen (FA-PROG-18, FA-PROG-19), laufendes Training bleibt unberührt, Regeln der Planaktualisierung mit Grenzen,
 * Protokoll und Wirkung ohne Neustart (FA-ADM-09), Kennzahlen „Programme“ ohne Personenbezug.
 */
class ProgramHistoryIT extends AbstractRepositoryIT {

    private static final UUID BENCH = Exercise.libraryId("ex-bench-press");
    private static final UUID SQUAT = Exercise.libraryId("ex-squat");
    private static final UUID ROW = Exercise.libraryId("ex-row");
    private static final UUID PRESS = Exercise.libraryId("ex-overhead-press");

    @Autowired
    private JsonMapper json;

    @Autowired
    private ProgramService programs;

    @Autowired
    private ProgramReverts reverts;

    @Autowired
    private ProgramRulesService rules;

    @Autowired
    private ProgramProposalService proposals;

    @Autowired
    private CoachPlanService coachPlans;

    @Autowired
    private JdbcTemplate jdbc;

    @Autowired
    private app.gymprint.admin.service.KpiService kpis;

    @AfterEach
    void resetRules() {
        jdbc.update("update program_rules set rules = '{}'");
    }

    @Test
    void returningToAnEarlierVersionKeepsOwnChangesAndLeavesTheRunningWorkout() throws Exception {
        TestUser user = newUser();
        UUID planA = pushPlan(user, "Tag A", exercise(UUID.randomUUID(), BENCH, 3), exercise(UUID.randomUUID(), SQUAT, 3));
        ProgramService.ActiveProgram first = programs.activate(user.ownerId(), draft(List.of(new ProgramService.DayDraft("Tag A", 1, planA))));
        String content = jdbc.queryForObject("select content from program_version where id = ?", String.class, first.versionId());
        assertThat(json.readTree(content).get(0).get("exercises")).hasSize(2);

        // Version 2 mit einem anderen Plan (wie nach einem angenommenen Vorschlag)
        UUID bench2 = UUID.randomUUID();
        UUID planB = UUID.randomUUID();
        JsonNode created = push(user, planOp(planB, "CREATE", null, Map.of("name", "Tag A", "exercises", List.of(exercise(bench2, BENCH, 3), exercise(UUID.randomUUID(), ROW, 3)))));
        ProgramService.ActiveProgram second = programs.activate(user.ownerId(), draft(List.of(new ProgramService.DayDraft("Tag A", 1, planB))));
        assertThat(second.versionNumber()).isEqualTo(2);

        // eigene Änderungen in Version 2: Bankdrücken 4 Sätze, Rudern raus, Schulterdrücken rein
        push(user, planOp(planB, "UPDATE", created.get("version").asLong(), Map.of("exercises", List.of(exercise(bench2, BENCH, 4), exercise(UUID.randomUUID(), PRESS, 3)))));
        // dazu eine Änderung an einer Übung, die es in Version 1 nicht gibt
        jdbc.update(
            "insert into program_manual_change (id, version, created_at, updated_at, owner_id, program_day_id, exercise_id, field, before_value, after_value, changed_at) values (?, 0, now(), now(), ?, ?, ?, 'sets', '3', '5', now())",
            UUID.randomUUID(),
            user.ownerId(),
            second.days().getFirst().id(),
            ROW
        );
        // und eine eigene Übung, die es im Plan nicht mehr gibt, ohne dass die Person sie entfernt hat (z. B. durch einen
        // angenommenen Vorschlag ersetzt): Der Hinweis nennt sie
        UUID replaced = UUID.randomUUID();
        jdbc.update(
            "insert into program_manual_change (id, version, created_at, updated_at, owner_id, program_day_id, exercise_id, field, before_value, after_value, changed_at) values (?, 0, now(), now(), ?, ?, ?, 'exercise_added', null, '3', now())",
            UUID.randomUUID(),
            user.ownerId(),
            second.days().getFirst().id(),
            replaced
        );

        // laufendes Training mit eigener Kopie des Plans
        UUID workout = UUID.randomUUID();
        Map<String, Object> state = Map.of("exercises", List.of(Map.of("exerciseId", ROW.toString(), "sets", List.of())));
        assertThat(
            push(user, op("active-workout", workout, "CREATE", Map.of("startedAt", Instant.now().toString(), "planId", planB.toString(), "state", state))).get("status").asString()
        ).isEqualTo("APPLIED");
        String stateBefore = jdbc.queryForObject("select state from active_workout where id = ?", String.class, workout);

        // Vorschau nennt die Folgen
        JsonNode preview = getJson(user, "/api/program/versions/" + first.versionId() + "/revert");
        assertThat(preview.get("targetNumber").asInt()).isEqualTo(1);
        assertThat(preview.get("applied").asInt()).isEqualTo(2);
        assertThat(preview.get("changedExercises").asInt()).isPositive();
        assertThat(preview.get("notApplied")).hasSize(2);
        assertThat(preview.get("notApplied").get(0).get("reason").asString()).isEqualTo(ProgramReverts.EXERCISE_MISSING);
        assertThat(preview.get("notApplied").get(0).get("exerciseId").asString()).isEqualTo(ROW.toString());
        assertThat(preview.get("notApplied").get(1).get("field").asString()).isEqualTo("exercise_added");
        assertThat(preview.get("notApplied").get(1).get("exerciseId").asString()).isEqualTo(replaced.toString());
        assertThat(programs.active(user.ownerId()).orElseThrow().versionNumber()).isEqualTo(2);

        // Rückkehr: neue Version 3 mit Herkunft „reverted“
        JsonNode result = read(mockMvc.perform(post("/api/program/versions/" + first.versionId() + "/revert").with(user.login()).with(csrf())).andExpect(status().isOk()));
        assertThat(result.get("number").asInt()).isEqualTo(3);
        ProgramService.ActiveProgram third = programs.active(user.ownerId()).orElseThrow();
        assertThat(third.versionNumber()).isEqualTo(3);
        Map<String, Object> row = jdbc.queryForMap("select origin, reverted_from_id, revert_report, explanation from program_version where id = ?", third.versionId());
        assertThat(row.get("origin")).isEqualTo(ProgramReverts.ORIGIN);
        assertThat(row.get("reverted_from_id")).isEqualTo(first.versionId());
        assertThat(row.get("explanation")).isEqualTo("Erklärung");
        JsonNode report = json.readTree((String) row.get("revert_report"));
        assertThat(report.get("targetNumber").asInt()).isEqualTo(1);
        assertThat(report.get("notApplied")).hasSize(2);
        assertThat(jdbc.queryForObject("select count(*) from program_version where owner_id = ? and ended_at is null", Integer.class, user.ownerId())).isEqualTo(1);

        // Inhalt von Version 1 plus eigene Änderungen
        UUID restoredPlan = third.days().getFirst().planId();
        assertThat(restoredPlan).isEqualTo(planA);
        List<Map<String, Object>> wire = coachPlans.programPlanWire(user.ownerId(), restoredPlan).orElseThrow();
        assertThat(wire).extracting(item -> String.valueOf(item.get("exerciseId"))).containsExactly(BENCH.toString(), SQUAT.toString(), PRESS.toString());
        assertThat((List<?>) wire.getFirst().get("sets")).hasSize(4);

        // laufendes Training unverändert
        assertThat(jdbc.queryForObject("select state from active_workout where id = ?", String.class, workout)).isEqualTo(stateBefore);

        // Spiegel: Version mit Herkunft, Bericht und Tagen
        JsonNode pulled = getJson(user, "/api/sync/changes?since=0");
        JsonNode mirrored = null;
        for (JsonNode change : pulled.get("changes")) {
            if ("program-version".equals(change.get("entity").asString()) && third.versionId().toString().equals(change.get("id").asString())) {
                mirrored = change.get("data");
            }
        }
        assertThat(mirrored).as(pulled.toString()).isNotNull();
        assertThat(mirrored.get("origin").asString()).isEqualTo("reverted");
        assertThat(mirrored.get("revertedFromId").asString()).isEqualTo(first.versionId().toString());
        assertThat(mirrored.get("restorable").asBoolean()).isTrue();
        assertThat(mirrored.get("days").get(0).get("exercises")).hasSize(3);

        // Die Rückkehr ist ein Fakt für künftige Vorschläge
        UUID proposal = proposals.begin(user.ownerId(), ProgramProposalService.Trigger.MANUAL, new ProgramProposalService.GymRequest(null, true), null).proposalId();
        ProgramProposalService.ProposalContext context = proposals.context(user.ownerId(), proposal).orElseThrow();
        assertThat(context.revertedToNumber()).isEqualTo(1);
        assertThat(context.revertedOn()).isNotNull();

        // Die aktive Version lässt sich nicht „zurückholen“
        mockMvc
            .perform(post("/api/program/versions/" + third.versionId() + "/revert").with(user.login()).with(csrf()))
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.errorKey").value("error.program.versionActive"));

        // Fremde Versionen: 404
        TestUser other = newUser();
        mockMvc.perform(get("/api/program/versions/" + first.versionId() + "/revert").with(other.login())).andExpect(status().isNotFound());
        mockMvc.perform(post("/api/program/versions/" + first.versionId() + "/revert").with(other.login()).with(csrf())).andExpect(status().isNotFound());
    }

    @Test
    void theRulesAreCheckedLoggedAndApplyWithoutRestart() throws Exception {
        TestUser admin = newUser();
        // nur Administration
        mockMvc.perform(get("/api/admin/program-rules").with(admin.login())).andExpect(status().isForbidden());
        mockMvc.perform(get("/api/admin/overview").with(admin(admin))).andExpect(jsonPath("$.areas[?(@.key == 'program')]").exists());

        JsonNode overview = read(mockMvc.perform(get("/api/admin/program-rules").with(admin(admin))).andExpect(status().isOk()));
        assertThat(overview.get("rules").get("manualLimit").asInt()).isEqualTo(10);
        assertThat(overview.get("rules").get("validityDays").asInt()).isEqualTo(14);
        assertThat(overview.get("rules").get("acceptancePercent").asInt()).isEqualTo(50);
        assertThat(overview.get("defaults").get("signals").size()).isEqualTo(ProgramRules.SIGNALS.size());
        long version = overview.get("version").asLong();

        // Grenzen
        Map<String, Object> tooMany = rulesBody(overview, version, Map.of("manualLimit", 51));
        change(admin, tooMany).andExpect(status().isBadRequest()).andExpect(jsonPath("$.errorKey").value("error.program.rulesInvalid")).andExpect(jsonPath("$.field").value("manualLimit"));
        change(admin, rulesBody(overview, version, Map.of("nightEnd", "08:00"))).andExpect(status().isBadRequest()).andExpect(jsonPath("$.field").value("nightEnd"));
        change(admin, rulesBody(overview, version, Map.of("maxExchangePercent", 5))).andExpect(status().isBadRequest()).andExpect(jsonPath("$.field").value("maxExchangePercent"));

        // gültige Änderung: protokolliert, sofort wirksam
        Map<String, Object> signals = new LinkedHashMap<>(json.convertValue(overview.get("rules").get("signals"), Map.class));
        signals.put("long_unchanged", false);
        JsonNode saved = read(change(admin, rulesBody(overview, version, Map.of("manualLimit", 2, "validityDays", 7, "signals", signals))).andExpect(status().isOk()));
        assertThat(saved.get("version").asLong()).isGreaterThan(version);
        assertThat(saved.get("history").get(0).get("action").asString()).isEqualTo(ProgramRulesService.ACTION);
        assertThat(saved.get("history").get(0).get("detail").asString()).contains("manualLimit", "validityDays", "signals.long_unchanged");
        assertThat(jdbc.queryForObject("select count(*) from admin_audit_event where action = ?", Integer.class, ProgramRulesService.ACTION)).isPositive();
        assertThat(rules.current().manualLimit()).isEqualTo(2);
        assertThat(rules.current().enabled("long_unchanged")).isFalse();

        // veralteter Stand: 409
        change(admin, rulesBody(overview, version, Map.of("manualLimit", 3))).andExpect(status().isConflict());

        // nächste manuelle Anforderung folgt dem neuen Tageslimit
        TestUser person = newUser();
        jdbc.update(
            "insert into program_settings (id, version, created_at, updated_at, owner_id, auto_update, manual_triggers, manual_triggers_on, field_clock) values (?, 0, now(), now(), ?, true, 2, ?, '')",
            person.ownerId(),
            person.ownerId(),
            java.time.LocalDate.now(programs.zoneOf(person.ownerId(), null))
        );
        org.assertj.core.api.Assertions.assertThatThrownBy(() ->
            proposals.begin(person.ownerId(), ProgramProposalService.Trigger.MANUAL, new ProgramProposalService.GymRequest(null, true), null)
        )
            .isInstanceOf(GymprintException.class)
            .extracting(e -> ((GymprintException) e).getErrorKey())
            .isEqualTo("error.program.proposalLimit");

        // Zeitfenster der Nacht über den Dienst
        assertThat(rules.current().nightStart()).isEqualTo(LocalTime.of(1, 0));
    }

    @Test
    void theProgramKpisHaveNoPerson() throws Exception {
        TestUser user = newUser();
        UUID planA = pushPlan(user, "Tag A", exercise(UUID.randomUUID(), BENCH, 3));
        ProgramService.ActiveProgram first = programs.activate(user.ownerId(), draft(List.of(new ProgramService.DayDraft("Tag A", 1, planA))));
        UUID planB = pushPlan(user, "Tag B", exercise(UUID.randomUUID(), ROW, 3));
        programs.activate(user.ownerId(), draft(List.of(new ProgramService.DayDraft("Tag B", 2, planB))));
        reverts.revert(user.ownerId(), first.versionId());

        java.lang.reflect.Field cached = app.gymprint.admin.service.KpiService.class.getDeclaredField("cached");
        cached.setAccessible(true);
        cached.set(kpis, null);
        String body = mockMvc
            .perform(get("/api/admin/kpis").with(admin(newUser())))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.sections[?(@.key == 'program')]").exists())
            .andReturn()
            .getResponse()
            .getContentAsString();
        JsonNode section = null;
        for (JsonNode candidate : json.readTree(body).get("sections")) {
            if ("program".equals(candidate.get("key").asString())) {
                section = candidate;
            }
        }
        assertThat(section).isNotNull();
        List<String> keys = new ArrayList<>();
        section.get("tiles").forEach(tile -> keys.add(tile.get("key").asString()));
        assertThat(keys).contains("trigger_manual", "accepted_rate_30d", "reverts_30d");
        assertThat(section.toString()).doesNotContain(user.ownerId().toString()).doesNotContain(planA.toString());
    }

    // --- Hilfen ---

    private Map<String, Object> rulesBody(JsonNode overview, long version, Map<String, Object> overrides) {
        Map<String, Object> current = new LinkedHashMap<>(json.convertValue(overview.get("rules"), Map.class));
        current.putAll(overrides);
        return Map.of("version", version, "rules", current);
    }

    private org.springframework.test.web.servlet.ResultActions change(TestUser admin, Map<String, Object> body) throws Exception {
        return mockMvc.perform(put("/api/admin/program-rules").with(admin(admin)).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(body)));
    }

    private static ProgramService.ProgramDraft draft(List<ProgramService.DayDraft> days) {
        return new ProgramService.ProgramDraft("Programm", "Erklärung", "full_body", 8, null, null, days);
    }

    private static Map<String, Object> exercise(UUID id, UUID exerciseId, int sets) {
        List<Map<String, Object>> list = new ArrayList<>();
        for (int i = 0; i < sets; i++) {
            list.add(Map.of("weightKg", 60, "reps", 8, "restSeconds", 90));
        }
        return Map.of("id", id, "exerciseId", exerciseId, "sets", list);
    }

    @SafeVarargs
    private UUID pushPlan(TestUser user, String name, Map<String, Object>... exercises) throws Exception {
        UUID id = UUID.randomUUID();
        JsonNode result = push(user, planOp(id, "CREATE", null, Map.of("name", name, "exercises", List.of(exercises))));
        assertThat(result.get("status").asString()).as(result.toString()).isEqualTo("APPLIED");
        return id;
    }

    private static Map<String, Object> planOp(UUID id, String type, Long baseVersion, Map<String, Object> patch) {
        Map<String, Object> op = op("plan", id, type, patch);
        op.put("baseVersion", baseVersion);
        return op;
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
        String body = mockMvc
            .perform(post("/api/sync/push").with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(Map.of("operations", List.of(operation)))))
            .andExpect(status().isOk())
            .andReturn()
            .getResponse()
            .getContentAsString();
        return json.readTree(body).get("results").get(0);
    }

    private JsonNode getJson(TestUser user, String path) throws Exception {
        return read(mockMvc.perform(get(path).with(user.login())).andExpect(status().isOk()));
    }

    private JsonNode read(org.springframework.test.web.servlet.ResultActions actions) throws Exception {
        return json.readTree(actions.andReturn().getResponse().getContentAsString());
    }

    private static RequestPostProcessor admin(TestUser user) {
        return oidcLogin()
            .idToken(token -> token.subject(user.subject()).claim("preferred_username", "test-" + user.subject()))
            .authorities(new SimpleGrantedAuthority(AuthoritiesConstants.USER), new SimpleGrantedAuthority(AuthoritiesConstants.ADMIN));
    }
}
