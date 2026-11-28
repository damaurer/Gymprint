package app.gymprint.program;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.account.data.UserDataRegistry;
import app.gymprint.exercise.domain.Exercise;
import app.gymprint.notification.service.ReminderService;
import app.gymprint.program.repository.TrainingProgramRepository;
import app.gymprint.program.service.ManualChanges;
import app.gymprint.program.service.ProgramIds;
import app.gymprint.program.service.ProgramService;
import app.gymprint.program.service.ScheduleRules;
import app.gymprint.program.service.TodayWorkoutService;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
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

/**
 * Akzeptanzkriterien aus #106 auf dem Server: ein aktives Programm mit Versionen, Wochenplan mit fälligem Tag
 * (Akzeptanzkriterium 21), Verschieben nur für eine Woche, Trainingstreue, Erinnerungen an Trainingstagen, Protokoll
 * eigener Änderungen, kurze Variante für heute, Datenvertrag und Eigentümerprinzip.
 */
class ProgramIT extends AbstractRepositoryIT {

    private static final UUID BENCH = Exercise.libraryId("ex-bench-press");
    private static final UUID SQUAT = Exercise.libraryId("ex-squat");
    private static final UUID ROW = Exercise.libraryId("ex-row");
    private static final UUID PRESS = Exercise.libraryId("ex-overhead-press");

    @Autowired
    private JsonMapper json;

    @Autowired
    private ProgramService programs;

    @Autowired
    private TrainingProgramRepository programRepository;

    @Autowired
    private ManualChanges manualChanges;

    @Autowired
    private TodayWorkoutService todays;

    @Autowired
    private ReminderService reminders;

    @Autowired
    private UserDataRegistry registry;

    @Autowired
    private JdbcTemplate jdbc;

    @Test
    void aNewVersionEndsThePreviousOneAndThereIsOnlyOneActiveProgram() throws Exception {
        TestUser user = newUser();
        UUID a = pushPlan(user, "Tag A", exercise(UUID.randomUUID(), BENCH, 3, 90));
        UUID b = pushPlan(user, "Tag B", exercise(UUID.randomUUID(), ROW, 3, 90));

        ProgramService.ActiveProgram first = programs.activate(user.ownerId(), draft("Ganzkörper", List.of(day("Tag A", 1, a), day("Tag B", 4, b))));
        assertThat(first.versionNumber()).isEqualTo(1);
        assertThat(first.days()).extracting(ProgramService.DayView::weekday).containsExactly(1, 4);

        ProgramService.ActiveProgram second = programs.activate(user.ownerId(), draft("Ganzkörper 2", List.of(day("Tag A", 2, a), day("Tag B", 5, b))));
        assertThat(second.programId()).isEqualTo(first.programId());
        assertThat(second.versionNumber()).isEqualTo(2);
        assertThat(second.name()).isEqualTo("Ganzkörper 2");
        assertThat(programRepository.findAllByOwnerIdOrderByCreatedAtAscIdAsc(user.ownerId())).hasSize(1);
        assertThat(jdbc.queryForObject("select count(*) from program_version where owner_id = ? and ended_at is null", Integer.class, user.ownerId())).isEqualTo(1);

        // FR-12: auch an der Datenbank vorbei höchstens ein aktives Programm
        org.assertj.core.api.Assertions.assertThatThrownBy(() ->
            jdbc.update(
                "insert into training_program (id, version, created_at, updated_at, owner_id, name, status) values (?, 0, now(), now(), ?, 'Zweites', 'active')",
                UUID.randomUUID(),
                user.ownerId()
            )
        ).isInstanceOf(org.springframework.dao.DataIntegrityViolationException.class);

        // Pläne anderer Personen gehen nicht
        TestUser other = newUser();
        org.assertj.core.api.Assertions.assertThatThrownBy(() -> programs.activate(other.ownerId(), draft("Fremd", List.of(day("Tag A", 1, a))))).isInstanceOf(
            app.gymprint.web.rest.errors.GymprintException.class
        );

        // Ohne Wochentage verteilt der Server sie gleichmäßig (Mo/Mi/Fr)
        TestUser third = newUser();
        UUID p1 = pushPlan(third, "Eins", exercise(UUID.randomUUID(), BENCH, 3, 90));
        UUID p2 = pushPlan(third, "Zwei", exercise(UUID.randomUUID(), ROW, 3, 90));
        UUID p3 = pushPlan(third, "Drei", exercise(UUID.randomUUID(), SQUAT, 3, 90));
        ProgramService.ActiveProgram spread = programs.activate(third.ownerId(), draft("Drei Tage", List.of(day("A", null, p1), day("B", null, p2), day("C", null, p3))));
        assertThat(spread.days()).extracting(ProgramService.DayView::weekday).containsExactly(1, 3, 5);
    }

    /** Akzeptanzkriterium 21: A erledigt, B ist dran; die Woche zählt drei geplante Einheiten. */
    @Test
    void afterDayATheDashboardShowsDayBAsDue() throws Exception {
        TestUser user = newUser();
        ProgramService.ActiveProgram program = threeDays(user);
        UUID dayA = program.days().get(0).id();
        UUID dayB = program.days().get(1).id();

        JsonNode before = getJson(user, "/api/dashboard?zone=UTC");
        assertThat(before.get("nextDue").get("programDayId").asString()).isEqualTo(dayA.toString());
        assertThat(before.get("streak").get("weeklyTarget").asInt()).isEqualTo(3);

        Instant end = Instant.now().truncatedTo(ChronoUnit.SECONDS).minusSeconds(60);
        boolean sameWeek = ScheduleRules.weekStart(end.atZone(ZoneOffset.UTC).toLocalDate(), 1).equals(ScheduleRules.weekStart(LocalDate.now(ZoneOffset.UTC), 1));
        UUID session = pushSession(user, end, program.days().get(0).planId(), dayA);
        assertThat(jdbc.queryForObject("select program_day_id from workout_session where id = ?", UUID.class, session)).isEqualTo(dayA);

        JsonNode after = getJson(user, "/api/dashboard?zone=UTC");
        if (sameWeek) {
            assertThat(after.get("nextDue").get("programDayId").asString()).isEqualTo(dayB.toString());
            assertThat(after.get("nextDue").get("label").asString()).isEqualTo("Tag B");
            ScheduleRules.Week week = programs.week(user.ownerId(), ZoneOffset.UTC).orElseThrow();
            assertThat(week.dueDayId()).isEqualTo(dayB.toString());
            assertThat(week.sessionCount()).isEqualTo(1);
        }

        // Fremde Programmtage nimmt die Einheit nicht an
        TestUser other = newUser();
        UUID foreignPlan = pushPlan(other, "Fremd", exercise(UUID.randomUUID(), BENCH, 3, 90));
        UUID foreign = pushSession(other, end, foreignPlan, dayA);
        assertThat(jdbc.queryForObject("select program_day_id from workout_session where id = ?", UUID.class, foreign)).isNull();
        assertThat(getJson(other, "/api/dashboard?zone=UTC").get("nextDue").isNull()).isTrue();
    }

    @Test
    void movingOnlyThisWeekSkippingAndThePermanentWeekdayAreSynchronized() throws Exception {
        TestUser user = newUser();
        ProgramService.ActiveProgram program = threeDays(user);
        UUID dayA = program.days().get(0).id();
        UUID dayB = program.days().get(1).id();
        LocalDate week = ScheduleRules.weekStart(LocalDate.now(ZoneOffset.UTC), 1);

        // Nur diese Woche: B (Mittwoch) auf Donnerstag
        UUID moved = ProgramIds.scheduleOverride(user.ownerId(), dayB, week);
        JsonNode applied = push(user, op("schedule-override", moved, "CREATE", override(dayB, week, "moved", week.plusDays(3)), Instant.now()));
        assertThat(applied.get("status").asString()).as(applied.toString()).isEqualTo("APPLIED");
        assertThat(programs.week(user.ownerId(), ZoneOffset.UTC).orElseThrow().plannedDates()).containsEntry(dayB.toString(), week.plusDays(3));
        // Außerhalb der Woche, falsche ID, fremder Tag
        assertThat(errorKey(push(user, op("schedule-override", moved, "UPDATE", Map.of("newDate", week.plusDays(9).toString()), Instant.now())))).isEqualTo("error.validation");
        assertThat(errorKey(push(user, op("schedule-override", UUID.randomUUID(), "CREATE", override(dayA, week, "skipped", null), Instant.now())))).isNotNull();
        TestUser other = newUser();
        assertThat(errorKey(push(other, op("schedule-override", ProgramIds.scheduleOverride(other.ownerId(), dayA, week), "CREATE", override(dayA, week, "skipped", null), Instant.now())))).isEqualTo(
            "error.notFound"
        );
        assertThat(errorKey(push(other, op("schedule-override", moved, "DELETE", null, Instant.now())))).isEqualTo("error.notFound");

        // Ausgelassen: A zählt nicht mehr, B ist fällig
        UUID skipped = ProgramIds.scheduleOverride(user.ownerId(), dayA, week);
        assertThat(push(user, op("schedule-override", skipped, "CREATE", override(dayA, week, "skipped", null), Instant.now())).get("status").asString()).isEqualTo("APPLIED");
        assertThat(programs.week(user.ownerId(), ZoneOffset.UTC).orElseThrow().dueDayId()).isEqualTo(dayB.toString());
        // Rückgängig
        assertThat(push(user, op("schedule-override", skipped, "DELETE", null, Instant.now())).get("status").asString()).isEqualTo("APPLIED");
        assertThat(programs.week(user.ownerId(), ZoneOffset.UTC).orElseThrow().dueDayId()).isEqualTo(dayA.toString());

        // Dauerhaft: nur der Wochentag ist änderbar, die Änderung landet im Protokoll
        JsonNode weekday = push(user, op("program-day", dayA, "UPDATE", Map.of("weekday", 2), Instant.now()));
        assertThat(weekday.get("status").asString()).as(weekday.toString()).isEqualTo("APPLIED");
        assertThat(weekday.get("server").get("weekday").asInt()).isEqualTo(2);
        assertThat(errorKey(push(user, op("program-day", dayA, "UPDATE", Map.of("weekday", 9), Instant.now())))).isEqualTo("error.validation");
        assertThat(push(user, op("program-day", dayA, "UPDATE", Map.of("label", "Anders"), Instant.now())).get("status").asString()).isNotEqualTo("APPLIED");
        assertThat(push(user, op("program-day", dayA, "DELETE", null, Instant.now())).get("status").asString()).isNotEqualTo("APPLIED");
        assertThat(errorKey(push(other, op("program-day", dayA, "UPDATE", Map.of("weekday", 3), Instant.now())))).isEqualTo("error.notFound");
        assertThat(manualChanges.list(user.ownerId())).extracting(ManualChanges.Change::field, ManualChanges.Change::before, ManualChanges.Change::after).contains(
            org.assertj.core.groups.Tuple.tuple(ManualChanges.WEEKDAY, "1", "2")
        );

        // Einstellung „Automatisch nach Leistung“
        JsonNode settings = push(user, op("program-settings", user.ownerId(), "UPDATE", Map.of("autoUpdate", false), Instant.now()));
        assertThat(settings.get("status").asString()).as(settings.toString()).isEqualTo("APPLIED");
        assertThat(settings.get("server").get("autoUpdate").asBoolean()).isFalse();
        assertThat(errorKey(push(other, op("program-settings", user.ownerId(), "UPDATE", Map.of("autoUpdate", true), Instant.now())))).isEqualTo("error.notFound");
    }

    @Test
    void ownChangesToThePlanOfADayAreLogged() throws Exception {
        TestUser user = newUser();
        UUID one = UUID.randomUUID();
        UUID two = UUID.randomUUID();
        UUID plan = UUID.randomUUID();
        JsonNode created = push(user, planOp(plan, "CREATE", null, Map.of("name", "Tag A", "exercises", List.of(exercise(one, BENCH, 3, 90), exercise(two, SQUAT, 3, 120)))));
        programs.activate(user.ownerId(), draft("Eins", List.of(day("Tag A", 1, plan))));
        // Zweite Version mit demselben Plan: Der Tag der beendeten Version wird nicht mitprotokolliert
        programs.activate(user.ownerId(), draft("Eins", List.of(day("Tag A", 1, plan))));

        push(user, planOp(plan, "UPDATE", created.get("version").asLong(), Map.of("exercises", List.of(exercise(one, BENCH, 4, 90), exercise(UUID.randomUUID(), ROW, 3, 90)))));

        assertThat(manualChanges.list(user.ownerId())).extracting(ManualChanges.Change::field, ManualChanges.Change::exerciseId).containsExactlyInAnyOrder(
            org.assertj.core.groups.Tuple.tuple(ManualChanges.SETS, BENCH),
            org.assertj.core.groups.Tuple.tuple(ManualChanges.EXERCISE_REMOVED, SQUAT),
            org.assertj.core.groups.Tuple.tuple(ManualChanges.EXERCISE_ADDED, ROW)
        );
        assertThat(manualChanges.list(newUser().ownerId())).isEmpty();
    }

    /** docs/07 7.1: „Ich habe heute nur 30 Minuten“ kürzt den fälligen Tag, der Plan bleibt unverändert. */
    @Test
    void aShortVariantForTodayKeepsThePlan() throws Exception {
        TestUser user = newUser();
        List<Map<String, Object>> exercises = new ArrayList<>();
        UUID[] ids = { BENCH, SQUAT, ROW, PRESS, Exercise.libraryId("ex-lunge"), Exercise.libraryId("ex-dips") };
        for (UUID id : ids) {
            exercises.add(exercise(UUID.randomUUID(), id, 4, 120));
        }
        UUID plan = pushPlan(user, "Lang", exercises.toArray(Map[]::new));
        programs.activate(user.ownerId(), draft("Eins", List.of(day("Tag A", null, plan))));
        int before = jdbc.queryForObject("select estimated_duration_seconds from workout_plan where id = ?", Integer.class, plan);

        TodayWorkoutService.Result result = todays.adapt(user.ownerId(), 30).orElseThrow();
        assertThat(result.planId()).isEqualTo(plan);
        assertThat(result.originalSeconds()).isEqualTo(before);
        assertThat(result.estimatedSeconds()).isLessThanOrEqualTo(30 * 60);
        assertThat(result.exercises()).isNotEmpty();
        // Grundübungen bleiben vor Ergänzungen
        assertThat(result.exercises().getFirst().exerciseId()).isIn(BENCH, SQUAT, ROW, PRESS);
        assertThat(jdbc.queryForObject("select estimated_duration_seconds from workout_plan where id = ?", Integer.class, plan)).isEqualTo(before);
        assertThat(jdbc.queryForObject("select count(*) from today_workout where owner_id = ?", Integer.class, user.ownerId())).isEqualTo(1);
        // Ein zweites Mal ersetzt die Variante
        todays.adapt(user.ownerId(), 45);
        assertThat(jdbc.queryForObject("select budget_minutes from today_workout where owner_id = ?", Integer.class, user.ownerId())).isEqualTo(45);
        assertThat(todays.adapt(newUser().ownerId(), 30)).isEmpty();
    }

    @Test
    void remindersFollowTheTrainingDaysOfTheProgram() throws Exception {
        TestUser user = newUser();
        timeZone(user, "Europe/Berlin");
        settings(user, Map.of("reminderEnabled", true, "reminderTime", "18:00", "reminderDays", 0b1111111));
        ProgramService.ActiveProgram program = threeDays(user);

        // Dienstag, 12. Januar 2027: Mo/Mi/Fr geplant, also Mittwoch 18 Uhr Berlin
        reminders.reschedule(user.ownerId(), Instant.parse("2027-01-12T12:00:00Z"));
        assertThat(reminders.next(user.ownerId())).isEqualTo("2027-01-13T17:00:00Z");
        // Mittwoch nur in dieser Woche ausgelassen: Freitag
        LocalDate week = LocalDate.of(2027, 1, 11);
        UUID dayB = program.days().get(1).id();
        push(user, op("schedule-override", ProgramIds.scheduleOverride(user.ownerId(), dayB, week), "CREATE", override(dayB, week, "skipped", null), Instant.now()));
        reminders.reschedule(user.ownerId(), Instant.parse("2027-01-12T12:00:00Z"));
        assertThat(reminders.next(user.ownerId())).isEqualTo("2027-01-15T17:00:00Z");
    }

    @Test
    void theProgramIsExportedCountedAndDeleted() throws Exception {
        TestUser user = newUser();
        ProgramService.ActiveProgram program = threeDays(user);
        LocalDate week = ScheduleRules.weekStart(LocalDate.now(ZoneOffset.UTC), 1);
        UUID dayA = program.days().get(0).id();
        push(user, op("schedule-override", ProgramIds.scheduleOverride(user.ownerId(), dayA, week), "CREATE", override(dayA, week, "skipped", null), Instant.now()));
        todays.adapt(user.ownerId(), 30);

        var export = registry.export(user.ownerId());
        assertThat(export.records("program", "program")).hasSize(1);
        assertThat(export.records("program", "version")).hasSize(1);
        assertThat(export.records("program", "day")).hasSize(3);
        assertThat(export.records("program", "scheduleOverride")).hasSize(1);
        assertThat(export.records("program", "settings")).hasSize(1);
        assertThat(export.records("program", "todayWorkout")).hasSize(1);
        assertThat(export.records("program", "version").getFirst().get("explanation").asString()).isEqualTo("Erklärung");
        assertThat(registry.count(user.ownerId())).containsEntry("program", 8L);

        registry.deleteAll(user.ownerId());
        assertThat(registry.count(user.ownerId())).containsEntry("program", 0L);
    }

    // --- Hilfen ---

    private ProgramService.ActiveProgram threeDays(TestUser user) throws Exception {
        UUID a = pushPlan(user, "Push", exercise(UUID.randomUUID(), BENCH, 3, 90));
        UUID b = pushPlan(user, "Pull", exercise(UUID.randomUUID(), ROW, 3, 90));
        UUID c = pushPlan(user, "Beine", exercise(UUID.randomUUID(), SQUAT, 3, 90));
        return programs.activate(user.ownerId(), draft("Push Pull Beine", List.of(day("Tag A", 1, a), day("Tag B", 3, b), day("Tag C", 5, c))));
    }

    private static ProgramService.ProgramDraft draft(String name, List<ProgramService.DayDraft> days) {
        return new ProgramService.ProgramDraft(name, "Erklärung", "push_pull_legs", 8, null, null, days);
    }

    private static ProgramService.DayDraft day(String label, Integer weekday, UUID planId) {
        return new ProgramService.DayDraft(label, weekday, planId);
    }

    private static Map<String, Object> override(UUID dayId, LocalDate week, String kind, LocalDate newDate) {
        Map<String, Object> patch = new LinkedHashMap<>();
        patch.put("programDayId", dayId.toString());
        patch.put("weekStart", week.toString());
        patch.put("kind", kind);
        patch.put("newDate", newDate == null ? null : newDate.toString());
        return patch;
    }

    private static Map<String, Object> exercise(UUID id, UUID exerciseId, int sets, int rest) {
        List<Map<String, Object>> list = new ArrayList<>();
        for (int i = 0; i < sets; i++) {
            list.add(Map.of("weightKg", 60, "reps", 8, "restSeconds", rest));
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

    private UUID pushSession(TestUser user, Instant end, UUID planId, UUID programDayId) throws Exception {
        UUID id = UUID.randomUUID();
        Map<String, Object> set = new LinkedHashMap<>();
        set.put("id", UUID.randomUUID().toString());
        set.put("weightKg", 60);
        set.put("reps", 8);
        Map<String, Object> exercise = new LinkedHashMap<>();
        exercise.put("id", UUID.randomUUID().toString());
        exercise.put("exerciseId", BENCH.toString());
        exercise.put("exerciseName", "Bankdrücken");
        exercise.put("trackingType", "reps_weight");
        exercise.put("sets", List.of(set));
        Map<String, Object> patch = new LinkedHashMap<>();
        patch.put("planId", planId.toString());
        patch.put("planName", "Tag");
        patch.put("programDayId", programDayId.toString());
        patch.put("startedAt", end.minusSeconds(2700).toString());
        patch.put("endedAt", end.toString());
        patch.put("exercises", List.of(exercise));
        JsonNode result = push(user, op("workout-session", id, "CREATE", patch, Instant.now()));
        assertThat(result.get("status").asString()).as(result.toString()).isEqualTo("APPLIED");
        return id;
    }

    private void timeZone(TestUser user, String zone) throws Exception {
        mockMvc
            .perform(
                org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put("/api/account/time-zone")
                    .with(user.login())
                    .with(csrf())
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(json.writeValueAsString(Map.of("timeZone", zone)))
            )
            .andExpect(status().is2xxSuccessful());
    }

    private void settings(TestUser user, Map<String, Object> fields) throws Exception {
        JsonNode result = push(user, op("settings", user.ownerId(), "CREATE", fields, Instant.now()));
        assertThat(result.get("status").asString()).as(result.toString()).isEqualTo("APPLIED");
    }

    private static String errorKey(JsonNode result) {
        return result.get("errorKey") == null || result.get("errorKey").isNull() ? null : result.get("errorKey").asString();
    }

    private static Map<String, Object> planOp(UUID id, String type, Long baseVersion, Map<String, Object> patch) {
        Map<String, Object> op = op("plan", id, type, patch, Instant.now());
        op.put("baseVersion", baseVersion);
        return op;
    }

    private static Map<String, Object> op(String entity, UUID id, String type, Map<String, Object> patch, Instant clientTs) {
        Map<String, Object> op = new LinkedHashMap<>();
        op.put("idempotencyKey", UUID.randomUUID());
        op.put("entity", entity);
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

    private JsonNode getJson(TestUser user, String path) throws Exception {
        return json.readTree(mockMvc.perform(get(path).with(user.login())).andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
    }
}
