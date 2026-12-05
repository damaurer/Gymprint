package app.gymprint.ai.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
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
import app.gymprint.ai.tool.ProgramSignals;
import app.gymprint.event.OutboxDispatcher;
import app.gymprint.exercise.domain.Exercise;
import app.gymprint.gym.service.GymExecutability;
import app.gymprint.plan.service.CoachPlanService;
import app.gymprint.program.service.ProgramProposalService;
import app.gymprint.program.service.ProgramService;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.MutableClock;
import app.gymprint.test.TestUser;
import app.gymprint.web.rest.errors.GymprintException;
import java.math.BigDecimal;
import java.sql.Timestamp;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Deque;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.ThreadLocalRandom;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Akzeptanzkriterien aus #109 (docs/02 §3.7.9 „Auslöser“, FR-31, FR-32): Nachtlauf, Einzelfallentscheidung,
 * Ereignisse, „Jetzt aktualisieren“ und Ablauf. Die Uhr lässt sich vorstellen; statt der Warteschlange beginnt ein
 * Test-Starter den Vorschlag direkt, und die Entscheidung kommt aus einer Liste (gezählte Modellaufrufe).
 */
@Import(ProgramAutomationIT.Beans.class)
// eigener Kontext (Uhr, Starter, Entscheidung): danach schließen, sonst reichen die Verbindungen der geteilten
// Datenbank für die übrigen Kontexte nicht ("too many clients", Keycloak-ITs)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class ProgramAutomationIT extends AbstractRepositoryIT {

    private static final UUID LEG_PRESS = Exercise.libraryId("ex-legpress");
    private static final UUID DB_BENCH = Exercise.libraryId("ex-db-bench");
    private static final UUID DB_ROW = Exercise.libraryId("ex-db-row");
    private static final UUID GOBLET = Exercise.libraryId("ex-goblet");
    private static final UUID DB_SQUAT = Exercise.libraryId("ex-db-squat");

    record Call(UUID ownerId, ProgramProposalService.Trigger trigger, String rule, String kind) {}

    /** Beginnt den Vorschlag ohne Warteschlange und merkt sich den Aufruf. */
    static final class RecordingStarter implements ProgramAutomation.Starter {

        final List<Call> calls = Collections.synchronizedList(new ArrayList<>());
        private final ProgramProposalService proposals;

        RecordingStarter(ProgramProposalService proposals) {
            this.proposals = proposals;
        }

        @Override
        public ProgramProposalService.Started start(
            UUID ownerId,
            ProgramProposalService.Trigger trigger,
            ProgramProposalService.GymRequest gym,
            String triggerRule,
            String requestedKind
        ) {
            calls.add(new Call(ownerId, trigger, triggerRule, requestedKind));
            return proposals.begin(ownerId, trigger, gym, null, triggerRule, requestedKind);
        }

        List<Call> of(UUID ownerId) {
            synchronized (calls) {
                return calls.stream().filter(c -> c.ownerId().equals(ownerId)).toList();
            }
        }
    }

    /** Antworten der Reihe nach; zählt die Aufrufe je Person. */
    static final class ScriptedDecider implements ProgramDecider {

        final Deque<ProgramSignals.Decision> answers = new ArrayDeque<>();
        final List<UUID> calls = Collections.synchronizedList(new ArrayList<>());

        @Override
        public synchronized Optional<ProgramSignals.Decision> decide(UUID ownerId, List<ProgramSignals.Signal> signals, List<String> rejectionReasons) {
            calls.add(ownerId);
            return Optional.ofNullable(answers.poll());
        }

        long of(UUID ownerId) {
            synchronized (calls) {
                return calls.stream().filter(ownerId::equals).count();
            }
        }
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class Beans {

        @Bean
        @Primary
        MutableClock testClock() {
            return new MutableClock();
        }

        @Bean
        @Primary
        RecordingStarter recordingStarter(ProgramProposalService proposals) {
            return new RecordingStarter(proposals);
        }

        @Bean
        @Primary
        ScriptedDecider scriptedDecider() {
            return new ScriptedDecider();
        }
    }

    @Autowired
    private MutableClock clock;

    @Autowired
    private RecordingStarter starter;

    @Autowired
    private ScriptedDecider decider;

    @Autowired
    private ProgramAutomation automation;

    @Autowired
    private ProgramAutomationJob automationJob;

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
    private GymExecutability executability;

    @Autowired
    private OutboxDispatcher dispatcher;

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

    @AfterEach
    void resetClock() {
        clock.reset();
        decider.answers.clear();
    }

    /**
     * Abnahmekriterium 9: Zwei Meldungen „defekt“ zur Beinpresse ergeben nachts einen Vorschlag „Gymänderung“ mit Ersatz
     * und Grund „Gerät nicht verfügbar“, ohne Modellentscheidung; bis zur Annahme bleibt das Programm aktiv.
     */
    @Test
    void acceptanceCriterionNineReplacesTheDefectiveLegPress() throws Exception {
        TestUser user = newUser();
        profile(user, "hypertrophy", "intermediate", 1, 45);
        UUID gym = publicGym(user);
        UUID legPress = adopt(user, gym, model(user, "Beinpresse " + word(), "eq-machine", List.of(LEG_PRESS)), Map.of());
        adopt(user, gym, model(user, "Kurzhanteln " + word(), "eq-free-weight", List.of(DB_BENCH, DB_ROW, GOBLET, DB_SQUAT)), Map.of("weightMin", 2, "weightMax", 30, "weightStep", 2));
        executability.recalculate(gym, true);
        preference(user, gym);
        ProgramService.ActiveProgram program = activate(user, LEG_PRESS, DB_BENCH, DB_ROW);
        enable(user, gym);
        // festes Gym inzwischen ein anderes: der Ersatz gilt trotzdem für das Gym des Programms
        preference(user, publicGym(user));
        jdbc.update("update program_settings set pending_gym_at = null where owner_id = ?", user.ownerId());

        // ohne Meldung: nichts zu tun, keine Modellentscheidung nötig
        assertThat(automation.night(user.ownerId(), today(user))).isEqualTo(ProgramAutomation.Result.NO_SIGNAL);
        assertThat(decider.of(user.ownerId())).isZero();

        // zwei Personen melden „defekt“: wirksam für alle, Ausführbarkeit ändert sich, das Programm ist vorgemerkt
        report(newUser(), legPress, "defective");
        report(newUser(), legPress, "defective");
        executability.recalculate(gym, false);
        dispatcher.deliverDue();
        assertThat(jdbc.queryForObject("select pending_equipment_at from program_settings where owner_id = ?", Timestamp.class, user.ownerId())).isNotNull();

        assertThat(automation.night(user.ownerId(), today(user).plusDays(1))).isEqualTo(ProgramAutomation.Result.PROPOSAL);
        assertThat(starter.of(user.ownerId())).containsExactly(new Call(user.ownerId(), ProgramProposalService.Trigger.GYM_CHANGE, "equipment_unavailable", "rebuild"));
        assertThat(decider.of(user.ownerId())).isZero();
        // höchstens ein Lauf je Nacht
        assertThat(automation.night(user.ownerId(), today(user).plusDays(1))).isEqualTo(ProgramAutomation.Result.SKIPPED);

        UUID proposalId = jdbc.queryForObject("select id from plan_proposal where owner_id = ? and status = 'generating'", UUID.class, user.ownerId());
        ProgramProposalJob.Outcome outcome;
        try (AiRun run = anonymizer.begin(user.ownerId(), AiTask.PLAN_GENERATION)) {
            outcome = job.run(user.ownerId(), proposalId, run, new ProgramProposalIT.Picker(json), (prompt, max) -> Optional.empty());
        }
        assertThat(outcome.status()).as(outcome.toString()).isEqualTo("open");
        ProgramProposalService.ProposalView view = proposalService.find(user.ownerId(), proposalId).orElseThrow();
        assertThat(view.trigger()).isEqualTo("gym_change");
        assertThat(view.kind()).isEqualTo("rebuild");
        assertThat(jdbc.queryForObject("select gym_id from plan_proposal where id = ?", UUID.class, proposalId)).isEqualTo(gym);
        List<ProgramProposalService.ChangeDraft> changes = proposalService.changes(user.ownerId(), proposalId);
        assertThat(changes).anyMatch(c -> LEG_PRESS.equals(c.oldExerciseId()) && c.newExerciseId() != null && "equipment_unavailable".equals(c.reason()));
        // bis zur Annahme bleibt das bisherige Programm aktiv
        assertThat(programs.active(user.ownerId()).orElseThrow().versionId()).isEqualTo(program.versionId());
        assertThat(jdbc.queryForObject("select last_decision_outcome from program_settings where owner_id = ?", String.class, user.ownerId())).isEqualTo("proposal");

        // offen und nichts Neues gemeldet: kein zweiter Vorschlag in der nächsten Nacht
        clock.advance(Duration.ofDays(2));
        assertThat(automation.night(user.ownerId(), today(user).plusDays(3))).isEqualTo(ProgramAutomation.Result.BLOCKED);
        assertThat(starter.of(user.ownerId())).hasSize(1);

        // abgelehnt und nichts Neues gemeldet: der Ersatz kommt nicht jede Nacht wieder (FA-PROG-14)
        jdbc.update("update plan_proposal set status = 'rejected', decided_at = now() where id = ?", proposalId);
        assertThat(automation.night(user.ownerId(), today(user).plusDays(4))).isNotEqualTo(ProgramAutomation.Result.PROPOSAL);
        assertThat(starter.of(user.ownerId())).hasSize(1);
    }

    /** Ohne Signal kein Modellaufruf; mit Signal entscheidet das Modell, die Entscheidung steht mit Begründung da. */
    @Test
    void aNightWithoutSignalMakesNoModelCallAndDecisionsAreStored() throws Exception {
        TestUser user = newUser();
        profile(user, "hypertrophy", "intermediate", 1, 45);
        activate(user, DB_BENCH, DB_ROW, GOBLET);
        enable(user, null);
        LocalDate night = today(user);

        assertThat(automation.night(user.ownerId(), night)).isEqualTo(ProgramAutomation.Result.NO_SIGNAL);
        assertThat(decider.of(user.ownerId())).isZero();
        assertThat(settings(user).get("last_decision_outcome")).isEqualTo("no_signal");
        assertThat(settings(user).get("last_decision_at")).isNotNull();

        // Version seit zehn Wochen unverändert, kaum trainiert: Signale, das Modell sagt nein
        jdbc.update("update program_version set valid_from = valid_from - 70 where owner_id = ?", user.ownerId());
        decider.answers.add(new ProgramSignals.Decision(false, "intensity", "Noch keine Veränderung nötig."));
        assertThat(automation.night(user.ownerId(), night.plusDays(1))).isEqualTo(ProgramAutomation.Result.NO_PROPOSAL);
        assertThat(decider.of(user.ownerId())).isOne();
        Map<String, Object> stored = settings(user);
        assertThat(stored.get("last_decision_outcome")).isEqualTo("none");
        assertThat(stored.get("last_decision")).isEqualTo("Noch keine Veränderung nötig.");
        assertThat((String) stored.get("last_decision_signals")).contains(ProgramSignals.LONG_UNCHANGED);
        assertThat(starter.of(user.ownerId())).isEmpty();

        // nächste Nacht ja: Vorschlag „Leistungsdaten“ mit den Signalen als Regel
        decider.answers.add(new ProgramSignals.Decision(true, "intensity", "Seit zehn Wochen gleich."));
        assertThat(automation.night(user.ownerId(), night.plusDays(2))).isEqualTo(ProgramAutomation.Result.PROPOSAL);
        Call call = starter.of(user.ownerId()).getFirst();
        assertThat(call.trigger()).isEqualTo(ProgramProposalService.Trigger.PERFORMANCE);
        assertThat(call.rule()).contains(ProgramSignals.LONG_UNCHANGED);
        assertThat(call.kind()).isEqualTo("intensity");

        // solange einer entsteht oder offen ist: keine Entscheidung, kein Modellaufruf
        assertThat(automation.night(user.ownerId(), night.plusDays(3))).isEqualTo(ProgramAutomation.Result.BLOCKED);
        jdbc.update("update plan_proposal set status = 'open', valid_until = now() + interval '14 days' where owner_id = ? and status = 'generating'", user.ownerId());
        assertThat(automation.night(user.ownerId(), night.plusDays(4))).isEqualTo(ProgramAutomation.Result.BLOCKED);
        assertThat(decider.of(user.ownerId())).isEqualTo(2);
        assertThat(starter.of(user.ownerId())).hasSize(1);
    }

    /** Zwei Instanzen gleichzeitig: je Person und Nacht höchstens ein Lauf. */
    @Test
    void twoInstancesRunANightAtMostOnce() throws Exception {
        TestUser user = newUser();
        profile(user, "hypertrophy", "intermediate", 1, 45);
        activate(user, DB_BENCH, DB_ROW, GOBLET);
        enable(user, null);
        jdbc.update("update program_version set valid_from = valid_from - 70 where owner_id = ?", user.ownerId());
        decider.answers.add(new ProgramSignals.Decision(true, "rebuild", "Seit zehn Wochen gleich."));
        decider.answers.add(new ProgramSignals.Decision(true, "rebuild", "Seit zehn Wochen gleich."));
        LocalDate night = today(user);
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            Future<ProgramAutomation.Result> a = pool.submit(() -> automation.night(user.ownerId(), night));
            Future<ProgramAutomation.Result> b = pool.submit(() -> automation.night(user.ownerId(), night));
            List<ProgramAutomation.Result> results = List.of(a.get(), b.get());
            assertThat(results).containsOnlyOnce(ProgramAutomation.Result.PROPOSAL).contains(ProgramAutomation.Result.SKIPPED);
        } finally {
            pool.shutdownNow();
        }
        assertThat(starter.of(user.ownerId())).hasSize(1);
        assertThat(jdbc.queryForObject("select count(*) from plan_proposal where owner_id = ?", Integer.class, user.ownerId())).isOne();
    }

    /** Schalter aus (Standard): keine automatischen Vorschläge jeder Art, Ereignisse werden nicht vorgemerkt. */
    @Test
    void withTheSwitchOffThereAreNoAutomaticProposals() throws Exception {
        TestUser user = newUser();
        profile(user, "hypertrophy", "intermediate", 1, 45);
        activate(user, DB_BENCH, DB_ROW, GOBLET);
        jdbc.update("update program_version set valid_from = valid_from - 70 where owner_id = ?", user.ownerId());
        assertThat(automation.night(user.ownerId(), today(user))).isEqualTo(ProgramAutomation.Result.SKIPPED);
        profile(user, "strength", "intermediate", 2, 45);
        UUID gym = publicGym(user);
        preference(user, gym);
        Map<String, Object> stored = settings(user);
        if (!stored.isEmpty()) {
            assertThat(stored.get("auto_update")).isEqualTo(false);
            assertThat(stored.get("pending_profile_at")).isNull();
            assertThat(stored.get("pending_gym_at")).isNull();
        }
        clock.advance(Duration.ofHours(2));
        automation.tick();
        assertThat(automation.pending(user.ownerId())).isEqualTo(ProgramAutomation.Result.SKIPPED);
        assertThat(starter.of(user.ownerId())).isEmpty();
        assertThat(decider.of(user.ownerId())).isZero();
    }

    /** Mehrere Profil- und Gymänderungen ergeben nach der Ruhezeit genau einen Vorschlag; weitere frühestens nach 24 Stunden. */
    @Test
    void severalChangesAreDebouncedIntoOneProposal() throws Exception {
        TestUser user = newUser();
        profile(user, "hypertrophy", "intermediate", 1, 45);
        activate(user, DB_BENCH, DB_ROW, GOBLET);
        enable(user, null);

        profile(user, "strength", "intermediate", 1, 45);
        profile(user, "strength", "advanced", 1, 60);
        UUID gym = publicGym(user);
        preference(user, gym);
        Map<String, Object> stored = settings(user);
        assertThat(stored.get("pending_profile_at")).isNotNull();
        assertThat(stored.get("pending_gym_at")).isNotNull();

        // in der Ruhezeit noch nichts
        assertThat(automation.pending(user.ownerId())).isEqualTo(ProgramAutomation.Result.SKIPPED);
        clock.advance(Duration.ofMinutes(61));
        automation.tick();
        assertThat(starter.of(user.ownerId())).containsExactly(new Call(user.ownerId(), ProgramProposalService.Trigger.GYM_CHANGE, "gym_changed", null));
        // der Vorschlag deckt alle vorgemerkten Änderungen ab
        stored = settings(user);
        assertThat(stored.get("pending_profile_at")).isNull();
        assertThat(stored.get("pending_gym_at")).isNull();
        jdbc.update("update plan_proposal set status = 'failed' where owner_id = ?", user.ownerId());

        // eine weitere Änderung innerhalb von 24 Stunden wartet
        profile(user, "strength", "advanced", 1, 45);
        clock.advance(Duration.ofHours(2));
        assertThat(automation.pending(user.ownerId())).isEqualTo(ProgramAutomation.Result.SKIPPED);
        clock.advance(Duration.ofHours(22));
        assertThat(automation.pending(user.ownerId())).isEqualTo(ProgramAutomation.Result.PROPOSAL);
        assertThat(starter.of(user.ownerId())).hasSize(2).last().extracting(Call::trigger).isEqualTo(ProgramProposalService.Trigger.PROFILE_CHANGE);
    }

    /**
     * Abnahmekriterium 25: Nach zehn manuellen Anforderungen ist „Jetzt aktualisieren“ bis Mitternacht in der Zeitzone
     * der Person gesperrt; fehlgeschlagene zählen nicht, und während einer entsteht, ist es gesperrt (409).
     */
    @Test
    void acceptanceCriterionTwentyFiveLimitsManualRequestsPerLocalDay() throws Exception {
        TestUser user = newUser();
        profile(user, "hypertrophy", "intermediate", 1, 45);
        ZoneId zone = programs.zoneOf(user.ownerId(), null);
        ProgramProposalService.GymRequest none = new ProgramProposalService.GymRequest(null, true);

        ProgramProposalService.Started first = proposalService.begin(user.ownerId(), ProgramProposalService.Trigger.MANUAL, none, null);
        assertThat(manualTriggers(user)).isOne();
        assertThatThrownBy(() -> proposalService.begin(user.ownerId(), ProgramProposalService.Trigger.MANUAL, none, null))
            .isInstanceOf(GymprintException.class)
            .extracting(e -> ((GymprintException) e).getErrorKey())
            .isEqualTo("error.program.proposalRunning");
        // fehlgeschlagen: zählt nicht
        proposalService.fail(user.ownerId(), first.proposalId(), "invalid_output", null);
        assertThat(manualTriggers(user)).isZero();

        for (int i = 0; i < ProgramProposalService.MANUAL_LIMIT; i++) {
            ProgramProposalService.Started started = proposalService.begin(user.ownerId(), ProgramProposalService.Trigger.MANUAL, none, null);
            jdbc.update("update plan_proposal set status = 'superseded' where id = ?", started.proposalId());
        }
        assertThat(manualTriggers(user)).isEqualTo(ProgramProposalService.MANUAL_LIMIT);
        assertThatThrownBy(() -> proposalService.begin(user.ownerId(), ProgramProposalService.Trigger.MANUAL, none, null))
            .isInstanceOf(GymprintException.class)
            .extracting(e -> ((GymprintException) e).getErrorKey())
            .isEqualTo("error.program.proposalLimit");

        // kurz vor Mitternacht Ortszeit noch gesperrt, kurz danach wieder frei
        ZonedDateTime now = clock.instant().atZone(zone);
        ZonedDateTime midnight = now.toLocalDate().plusDays(1).atStartOfDay(zone);
        clock.advance(Duration.between(now, midnight).minusMinutes(1));
        assertThatThrownBy(() -> proposalService.begin(user.ownerId(), ProgramProposalService.Trigger.MANUAL, none, null)).isInstanceOf(GymprintException.class);
        clock.advance(Duration.ofMinutes(2));
        assertThat(proposalService.begin(user.ownerId(), ProgramProposalService.Trigger.MANUAL, none, null).created()).isTrue();
        assertThat(manualTriggers(user)).isOne();
    }

    /** Offene Vorschläge laufen ab; die Erinnerung zwei Tage vorher kommt genau einmal. */
    @Test
    void openProposalsExpireAndTheReminderComesOnce() throws Exception {
        TestUser user = newUser();
        profile(user, "hypertrophy", "intermediate", 1, 45);
        UUID id = proposalService.begin(user.ownerId(), ProgramProposalService.Trigger.INITIAL, new ProgramProposalService.GymRequest(null, true), null).proposalId();
        jdbc.update("update plan_proposal set status = 'open', valid_until = now() + interval '36 hours' where id = ?", id);

        automationJob.expireAndRemind();
        Timestamp reminded = jdbc.queryForObject("select reminded_at from plan_proposal where id = ?", Timestamp.class, id);
        assertThat(reminded).isNotNull();
        assertThat(proposalService.claimReminders()).doesNotContain(user.ownerId());
        automationJob.expireAndRemind();
        assertThat(jdbc.queryForObject("select reminded_at from plan_proposal where id = ?", Timestamp.class, id)).isEqualTo(reminded);
        assertThat(jdbc.queryForObject("select status from plan_proposal where id = ?", String.class, id)).isEqualTo("open");

        clock.advance(Duration.ofHours(37));
        automationJob.expireAndRemind();
        assertThat(jdbc.queryForObject("select status from plan_proposal where id = ?", String.class, id)).isEqualTo("expired");
        assertThat(proposalService.find(user.ownerId(), id).orElseThrow().status()).isEqualTo("expired");
    }

    // --- Hilfen ------------------------------------------------------------------------------------------------------

    private LocalDate today(TestUser user) {
        return clock.instant().atZone(programs.zoneOf(user.ownerId(), null)).toLocalDate();
    }

    private ProgramService.ActiveProgram activate(TestUser user, UUID... exercises) {
        List<CoachPlanService.NewPlanExercise> items = new ArrayList<>();
        for (UUID exercise : exercises) {
            items.add(new CoachPlanService.NewPlanExercise(exercise, 3, 10, 90));
        }
        UUID plan = plans.createProgramPlan(user.ownerId(), "Tag A", null, items).planId();
        return programs.activate(user.ownerId(), new ProgramService.ProgramDraft("Ganzkörper", "Ein Tag", "full_body", 8, "agent", null, List.of(new ProgramService.DayDraft("Tag A", 1, plan))));
    }

    /** „Automatisch nach Leistung“ an, wie vom Gerät gesendet; Gym des Programms direkt gesetzt. */
    private void enable(TestUser user, UUID gym) throws Exception {
        boolean exists = jdbc.queryForObject("select count(*) from program_settings where owner_id = ?", Integer.class, user.ownerId()) > 0;
        JsonNode result = push(user, "program-settings", user.ownerId(), exists ? "UPDATE" : "CREATE", Map.of("autoUpdate", true));
        assertThat(result.get("status").asString()).as(result.toString()).isEqualTo("APPLIED");
        jdbc.update("update program_settings set gym_id = ? where owner_id = ?", gym, user.ownerId());
    }

    private Map<String, Object> settings(TestUser user) {
        List<Map<String, Object>> rows = jdbc.queryForList("select * from program_settings where owner_id = ?", user.ownerId());
        return rows.isEmpty() ? Map.of() : rows.getFirst();
    }

    private int manualTriggers(TestUser user) {
        return jdbc.queryForObject("select manual_triggers from program_settings where owner_id = ?", Integer.class, user.ownerId());
    }

    private void profile(TestUser user, String goal, String experience, int days, int minutes) throws Exception {
        Map<String, Object> profile = new LinkedHashMap<>();
        profile.put("mainGoal", goal);
        profile.put("experience", experience);
        profile.put("daysPerWeek", days);
        profile.put("sessionMinutes", minutes);
        boolean exists = jdbc.queryForObject("select count(*) from fitness_profile where owner_id = ?", Integer.class, user.ownerId()) > 0;
        JsonNode result = push(user, "fitness-profile", user.ownerId(), exists ? "UPDATE" : "CREATE", profile);
        assertThat(result.get("status").asString()).as(result.toString()).isEqualTo("APPLIED");
    }

    private void preference(TestUser user, UUID gym) throws Exception {
        boolean exists = jdbc.queryForObject("select count(*) from user_gym_preference where owner_id = ?", Integer.class, user.ownerId()) > 0;
        JsonNode result = push(user, "gym-preference", user.ownerId(), exists ? "UPDATE" : "CREATE", Map.of("homeGymId", gym.toString()));
        assertThat(result.get("status").asString()).as(result.toString()).isEqualTo("APPLIED");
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

    private UUID adopt(TestUser user, UUID gym, UUID model, Map<String, Object> values) throws Exception {
        Map<String, Object> body = new LinkedHashMap<>(values);
        body.put("modelId", model);
        return UUID.fromString(read(perform(user, post("/api/gyms/" + gym + "/equipment"), body).andExpect(status().isCreated())).get("id").asString());
    }

    private void report(TestUser user, UUID item, String status) throws Exception {
        perform(user, post("/api/gym-equipment/" + item + "/status"), Map.of("status", status)).andExpect(status().isOk());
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
        operation.put("clientTs", clock.instant());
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
