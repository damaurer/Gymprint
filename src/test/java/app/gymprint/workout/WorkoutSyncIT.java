package app.gymprint.workout;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.account.data.ImportMode;
import app.gymprint.account.data.ImportResult;
import app.gymprint.account.data.UserDataDocument;
import app.gymprint.account.data.UserDataRegistry;
import app.gymprint.account.data.UserDataStatistic;
import app.gymprint.event.OutboxDispatcher;
import app.gymprint.exercise.domain.Exercise;
import app.gymprint.exercise.service.ExerciseMergeParticipant;
import app.gymprint.exercise.service.ExerciseUsage;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import app.gymprint.workout.event.PersonalRecordAchieved;
import app.gymprint.workout.event.SessionCompleted;
import app.gymprint.workout.event.SessionCorrected;
import app.gymprint.workout.event.SessionDeleted;
import app.gymprint.workout.event.WorkoutStarted;
import io.micrometer.core.instrument.MeterRegistry;
import java.math.BigDecimal;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.context.event.ApplicationEventMulticaster;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Akzeptanzkriterien aus #64 auf dem Server: Training aller Erfassungsarten anlegen, abschließen und unverändert
 * lesen; FR-01 und FR-02; jedes Ereignis genau einmal, auch nach einem Neustart; Eigentümerprinzip; gelöschter Plan
 * entfernt keine Trainings (ADR 0033); Korrekturen je Satz; Verweise auf Übungen; Datenvertrag. Aus #67:
 * Planerfüllung mit Zielsätzen, Vergleich mit den Kennzahlen des Geräts, Bestleistungen der Einheit und aktuelle
 * Bestwerte bei Abschluss, Korrektur und Löschen, einmalige Neuberechnung nach Import und Zusammenführen.
 */
class WorkoutSyncIT extends AbstractRepositoryIT {

    private static final UUID BENCH = Exercise.libraryId("ex-bench-press");
    private static final UUID SQUAT = Exercise.libraryId("ex-squat");
    private static final UUID ROW = Exercise.libraryId("ex-row");
    private static final UUID PLANK = Exercise.libraryId("ex-plank");
    private static final UUID SIT_UP = Exercise.libraryId("ex-3-4-sit-up");
    private static final UUID ASSISTED = Exercise.libraryId("ex-assisted-chin-ups");
    private static final UUID BIKE = Exercise.libraryId("ex-assault-bike-intervals");
    private static final UUID TREADMILL = Exercise.libraryId("ex-assault-bike");
    private static final UUID FARMER = Exercise.libraryId("ex-atlas-stones");

    @Autowired
    private JsonMapper json;

    @Autowired
    private JdbcTemplate jdbc;

    @Autowired
    private ConfigurableApplicationContext context;

    @Autowired
    private ApplicationEventMulticaster multicaster;

    @Autowired
    private OutboxDispatcher dispatcher;

    @Autowired
    private List<ExerciseUsage> usages;

    @Autowired
    private List<ExerciseMergeParticipant> participants;

    @Autowired
    private UserDataRegistry registry;

    @Autowired
    private MeterRegistry meters;

    private final List<EventRecorder> recorders = new ArrayList<>();

    @AfterEach
    void removeRecorders() {
        recorders.forEach(multicaster::removeApplicationListener);
    }

    private EventRecorder record(TestUser user) {
        EventRecorder recorder = new EventRecorder(user.ownerId());
        context.addApplicationListener(recorder);
        recorders.add(recorder);
        return recorder;
    }

    @Test
    void aCompleteWorkoutWithEveryTrackingTypeIsStoredAndReadBackUnchanged() throws Exception {
        TestUser user = newUser();
        EventRecorder events = record(user);
        UUID planId = pushPlan(user, "Alles");
        UUID workoutId = UUID.randomUUID();
        Instant start = Instant.now().truncatedTo(ChronoUnit.SECONDS).minusSeconds(3600);

        Map<String, Object> state = Map.of("exercises", List.of(Map.of("id", "a", "exerciseId", BENCH.toString(), "loggedSets", List.of())), "currentIndex", 0);
        JsonNode started = push(user, op("active-workout", workoutId, "CREATE", activeWorkout(start, planId, state)));
        assertThat(started.get("status").asString()).as(started.toString()).isEqualTo("APPLIED");
        assertThat(started.get("server").get("state").get("currentIndex").asInt()).isZero();
        assertThat(started.get("server").get("planName").asString()).isEqualTo("Alles");

        UUID sessionId = UUID.randomUUID();
        List<Map<String, Object>> exercises = List.of(
            exercise(BENCH, "Bankdrücken", "reps_weight", set(Map.of("weightKg", 80, "reps", 8, "setType", "warmup")), set(Map.of("weightKg", 100, "reps", 5, "effort", 8.5, "note", "schwer"))),
            exercise(SIT_UP, "Sit-up", "reps_bodyweight", set(Map.of("reps", 20, "weightKg", 5, "inputMethod", "voice"))),
            exercise(ASSISTED, "Klimmzug unterstützt", "reps_assisted", set(Map.of("weightKg", 20, "reps", 8))),
            exercise(ROW, "Rudern einarmig", "reps_weight", set(Map.of("weightKg", 30, "reps", 10, "side", "left")), set(Map.of("weightKg", 30, "reps", 9, "side", "right"))),
            exercise(PLANK, "Plank", "hold_time", set(Map.of("durationSeconds", 60, "inputMethod", "notification"))),
            exercise(BIKE, "Intervalle", "interval", set(Map.of("rounds", 8, "durationSeconds", 20, "intensityValue", 250, "intensityUnit", "watt"))),
            exercise(TREADMILL, "Ausdauer", "endurance", set(Map.of("durationSeconds", 1200, "distanceMeters", 4200.5, "intensityValue", 12, "intensityUnit", "kmh", "calories", 310, "heartRate", 150, "inclinePercent", 2.5))),
            exercise(FARMER, "Gewicht und Strecke", "weight_distance", set(Map.of("weightKg", 40, "distanceMeters", 30, "durationSeconds", 25)))
        );
        Map<String, Object> patch = new LinkedHashMap<>(session(start, planId, "Alles", exercises));
        patch.put("activeWorkoutId", workoutId.toString());
        patch.put("rating", 4);
        patch.put("note", "Gut");
        patch.put("gymSource", "none");
        patch.put("plannedFor", start.toString().substring(0, 10));
        JsonNode completed = push(user, op("workout-session", sessionId, "CREATE", patch));
        assertThat(completed.get("status").asString()).as(completed.toString()).isEqualTo("APPLIED");

        // Unverändert wieder gelesen: über die Erstbefüllung wie ein zweites Gerät
        JsonNode snapshot = getJson(user, "/api/sync/snapshot");
        assertThat(entities(snapshot, "active-workout")).as("aktives Training endet mit dem Abschluss").isEmpty();
        JsonNode stored = snapshot.get("entities").get("workout-session").get(0);
        assertThat(stored.get("id").asString()).isEqualTo(sessionId.toString());
        assertThat(stored.get("planId").asString()).isEqualTo(planId.toString());
        assertThat(stored.get("rating").asInt()).isEqualTo(4);
        assertThat(stored.get("exercises")).hasSize(exercises.size());
        for (int i = 0; i < exercises.size(); i++) {
            Map<String, Object> sent = exercises.get(i);
            JsonNode exercise = stored.get("exercises").get(i);
            assertThat(exercise.get("id").asString()).isEqualTo(sent.get("id"));
            assertThat(exercise.get("trackingType").asString()).isEqualTo(sent.get("trackingType"));
            @SuppressWarnings("unchecked")
            List<Map<String, Object>> sentSets = (List<Map<String, Object>>) sent.get("sets");
            assertThat(exercise.get("sets")).hasSize(sentSets.size());
            for (int s = 0; s < sentSets.size(); s++) {
                JsonNode storedSet = exercise.get("sets").get(s);
                for (Map.Entry<String, Object> field : sentSets.get(s).entrySet()) {
                    JsonNode value = storedSet.get(field.getKey());
                    if (field.getValue() instanceof Number number) {
                        assertThat(value.decimalValue()).as("%s.%s", sent.get("exerciseName"), field.getKey()).isEqualByComparingTo(new BigDecimal(number.toString()));
                    } else {
                        assertThat(value.asString()).as("%s.%s", sent.get("exerciseName"), field.getKey()).isEqualTo(field.getValue().toString());
                    }
                }
            }
        }
        // Kennzahlen: Volumen ohne Aufwärmsatz, Arbeitszeit (Intervall je Runde) und Distanz der Zeit- und Streckenarten;
        // links und rechts beim einarmigen Rudern zählen als ein Satz (#68)
        assertThat(stored.get("durationSeconds").asInt()).isEqualTo(2700);
        assertThat(stored.get("setCount").asInt()).isEqualTo(9);
        assertThat(stored.get("volumeKg").decimalValue()).isEqualByComparingTo("1070");
        assertThat(stored.get("workSeconds").asInt()).isEqualTo(60 + 160 + 1200 + 25);
        assertThat(stored.get("distanceMeters").decimalValue()).isEqualByComparingTo("4230.5");
        assertThat(stored.get("activeSeconds").asInt() + stored.get("pauseSeconds").asInt()).isEqualTo(2700);

        // Ein zweites Anlegen (verlorene Quittung) ändert nichts und meldet nichts
        JsonNode again = push(user, op("workout-session", sessionId, "CREATE", patch));
        assertThat(again.get("status").asString()).isEqualTo("APPLIED");
        assertThat(again.get("version").asLong()).isEqualTo(completed.get("version").asLong());
        assertThat(events.of(WorkoutStarted.class)).singleElement().satisfies(event -> assertThat(event.exerciseCount()).isOne());
        assertThat(events.of(SessionCompleted.class)).singleElement().satisfies(event -> assertThat(event.sessionId()).isEqualTo(sessionId));
        assertThat(registry.statistics(user.ownerId()).get(UserDataStatistic.WORKOUTS)).isEqualTo(1L);
    }

    @Test
    void onlyOneActiveWorkoutAndACancelledWorkoutLeavesNoSession() throws Exception {
        TestUser user = newUser();
        UUID first = UUID.randomUUID();
        Instant start = Instant.now().minusSeconds(600);
        assertThat(push(user, op("active-workout", first, "CREATE", activeWorkout(start, null, Map.of()))).get("status").asString()).isEqualTo("APPLIED");

        // FR-01: ein zweites Gerät startet ein anderes Training
        JsonNode second = push(user, op("active-workout", UUID.randomUUID(), "CREATE", activeWorkout(start, null, Map.of())));
        assertThat(second.get("status").asString()).isEqualTo("REJECTED");
        assertThat(second.get("errorKey").asString()).isEqualTo("error.workout.alreadyActive");

        // Fortsetzen auf einem anderen Gerät: neuester gewinnt je Feld, ältere Stände werden verworfen
        Map<String, Object> newer = op("active-workout", first, "UPDATE", Map.of("deviceId", "tablet", "expandedExerciseId", UUID.randomUUID().toString()));
        newer.put("clientTs", Instant.now());
        assertThat(push(user, newer).get("server").get("deviceId").asString()).isEqualTo("tablet");
        Map<String, Object> older = op("active-workout", first, "UPDATE", Map.of("deviceId", "phone"));
        older.put("clientTs", Instant.now().minusSeconds(60));
        JsonNode discarded = push(user, older);
        assertThat(discarded.get("discardedFields").get(0).asString()).isEqualTo("deviceId");
        assertThat(discarded.get("server").get("deviceId").asString()).isEqualTo("tablet");

        // FR-02: Abbrechen löscht das Training ohne Einheit; danach ist ein neuer Start möglich
        assertThat(push(user, op("active-workout", first, "DELETE", null)).get("status").asString()).isEqualTo("APPLIED");
        assertThat(jdbc.queryForObject("select count(*) from workout_session where owner_id = ?", Long.class, user.ownerId())).isZero();
        assertThat(jdbc.queryForObject("select count(*) from active_workout where owner_id = ?", Long.class, user.ownerId())).isZero();
        assertThat(push(user, op("active-workout", UUID.randomUUID(), "CREATE", activeWorkout(start, null, Map.of()))).get("status").asString()).isEqualTo("APPLIED");
    }

    @Test
    void continuingOnAnotherDeviceKeepsSetsTheFirstDeviceLoggedBeforeItKnew() throws Exception {
        TestUser user = newUser();
        UUID id = UUID.randomUUID();
        Instant now = Instant.now().truncatedTo(ChronoUnit.SECONDS);
        String exerciseId = UUID.randomUUID().toString();
        Map<String, Object> create = op("active-workout", id, "CREATE", activeWorkout(now.minusSeconds(600), null, activeState(exerciseId)));
        create.put("clientTs", now.minusSeconds(120));
        assertThat(push(user, create).get("status").asString()).isEqualTo("APPLIED");

        // #72: Das Tablet übernimmt und erfasst einen Satz
        Map<String, Object> takeOver = op("active-workout", id, "UPDATE", Map.of("deviceId", "tablet"));
        takeOver.put("clientTs", now.minusSeconds(50));
        push(user, takeOver);
        Map<String, Object> tablet = op("active-workout", id, "UPDATE", Map.of("state", activeState(exerciseId, loggedSet("t1", now.minusSeconds(40)))));
        tablet.put("clientTs", now.minusSeconds(40));
        push(user, tablet);

        // Das Telefon war offline und überträgt danach einen älteren Stand mit einem eigenen Satz: Er bleibt erhalten
        Map<String, Object> phone = op("active-workout", id, "UPDATE", Map.of("state", activeState(exerciseId, loggedSet("p1", now.minusSeconds(55)))));
        phone.put("clientTs", now.minusSeconds(55));
        JsonNode merged = push(user, phone);
        assertThat(merged.get("status").asString()).isEqualTo("APPLIED");
        assertThat(merged.path("discardedFields").isEmpty()).as(merged.toString()).isTrue();
        assertThat(merged.get("server").get("deviceId").asString()).isEqualTo("tablet");
        JsonNode sets = merged.get("server").get("state").get("exercises").get(0).get("loggedSets");
        assertThat(sets).extracting(set -> set.get("id").asString()).containsExactly("p1", "t1");
        // Beide Geräte haben unabhängig erfasst: vielleicht derselbe Satz doppelt, die Person entscheidet
        assertThat(merged.get("server").get("state").get("exercises").get(0).get("possibleDuplicateSetIds"))
            .extracting(JsonNode::asString)
            .containsExactly("p1", "t1");

        // Nimmt das Tablet den Satz des Telefons zurück, kommt er auch mit einem späten Stand des Telefons nicht zurück
        Map<String, Object> undone = new LinkedHashMap<>(activeState(exerciseId, loggedSet("t1", now.minusSeconds(40))));
        undone.put("removedSetIds", List.of("p1"));
        Map<String, Object> undo = op("active-workout", id, "UPDATE", Map.of("state", undone));
        undo.put("clientTs", now.minusSeconds(30));
        push(user, undo);
        Map<String, Object> late = op("active-workout", id, "UPDATE", Map.of("state", activeState(exerciseId, loggedSet("p1", now.minusSeconds(55)))));
        late.put("clientTs", now.minusSeconds(54));
        JsonNode unchanged = push(user, late);
        assertThat(unchanged.get("discardedFields").get(0).asString()).isEqualTo("state");
        assertThat(unchanged.get("server").get("state").get("exercises").get(0).get("loggedSets"))
            .extracting(set -> set.get("id").asString())
            .containsExactly("t1");
    }

    @Test
    void skippedReplacedAndAddedExercisesAreStoredWithReasonAndCountForPlanFulfillment() throws Exception {
        TestUser user = newUser();
        Instant start = Instant.now().truncatedTo(ChronoUnit.SECONDS).minusSeconds(3600);
        Map<String, Object> skipped = new LinkedHashMap<>(exercise(BENCH, "Bankdrücken", "reps_weight"));
        skipped.put("targets", List.of(Map.of("reps", 10), Map.of("reps", 10)));
        skipped.put("status", "skipped");
        skipped.put("skipReason", "equipment_broken");
        skipped.put("skipNote", "Seil gerissen");
        Map<String, Object> replaced = new LinkedHashMap<>(exercise(ROW, "Rudern", "reps_weight", set(Map.of("weightKg", 50, "reps", 6))));
        replaced.put("targets", List.of(Map.of("reps", 10), Map.of("reps", 10)));
        replaced.put("status", "replaced");
        replaced.put("replacedExerciseId", SQUAT.toString());
        replaced.put("replacedExerciseName", "Kniebeuge");
        Map<String, Object> added = new LinkedHashMap<>(exercise(PLANK, "Unterarmstütz", "hold_time", set(Map.of("durationSeconds", 60))));
        added.put("status", "added");

        JsonNode created = push(user, op("workout-session", UUID.randomUUID(), "CREATE", session(start, null, null, List.of(skipped, replaced, added))));
        assertThat(created.get("status").asString()).as(created.toString()).isEqualTo("APPLIED");
        JsonNode exercises = created.get("server").get("exercises");
        assertThat(exercises.get(0).get("status").asString()).isEqualTo("skipped");
        assertThat(exercises.get(0).get("skipReason").asString()).isEqualTo("equipment_broken");
        assertThat(exercises.get(0).get("skipNote").asString()).isEqualTo("Seil gerissen");
        assertThat(exercises.get(1).get("status").asString()).isEqualTo("replaced");
        assertThat(exercises.get(1).get("replacedExerciseName").asString()).isEqualTo("Kniebeuge");
        assertThat(exercises.get(2).get("status").asString()).isEqualTo("added");
        // FR-29: ersetzte zählen als erfüllt, übersprungene nicht; die hinzugefügte hat keine Zielsätze
        assertThat(created.get("server").get("planFulfillmentPercent").asInt()).isEqualTo(50);

        // Grund nur beim Überspringen, Pflicht dort; ersetzte Übung nur beim Ersetzen
        Map<String, Object> withoutReason = new LinkedHashMap<>(skipped);
        withoutReason.remove("skipReason");
        Map<String, Object> reasonWithoutSkip = new LinkedHashMap<>(added);
        reasonWithoutSkip.put("skipReason", "pain");
        Map<String, Object> unknownReason = new LinkedHashMap<>(skipped);
        unknownReason.put("skipReason", "weather");
        for (Map<String, Object> invalid : List.of(withoutReason, reasonWithoutSkip, unknownReason)) {
            invalid.put("id", UUID.randomUUID().toString());
            assertThat(push(user, op("workout-session", UUID.randomUUID(), "CREATE", session(start, null, null, List.of(invalid)))).get("errorKey").asString())
                .as(invalid.toString())
                .isEqualTo("error.validation");
        }
    }

    @Test
    void everyEventIsDeliveredExactlyOnce() throws Exception {
        TestUser user = newUser();
        EventRecorder events = record(user);
        Instant first = Instant.now().minus(2, ChronoUnit.DAYS);

        UUID workoutId = UUID.randomUUID();
        push(user, op("active-workout", workoutId, "CREATE", activeWorkout(first, null, Map.of())));
        UUID earlier = UUID.randomUUID();
        push(user, op("workout-session", earlier, "CREATE", with(session(first, null, null, List.of(exercise(BENCH, "Bankdrücken", "reps_weight", set(Map.of("weightKg", 100, "reps", 5))))), "activeWorkoutId", workoutId.toString())));

        // Zweite Einheit: schwerer als bisher, also eine Bestleistung; der Aufwärmsatz zählt nicht
        UUID sessionId = UUID.randomUUID();
        Map<String, Object> heavySet = set(Map.of("weightKg", 105, "reps", 3));
        JsonNode created = push(user, op("workout-session", sessionId, "CREATE", session(first.plus(1, ChronoUnit.DAYS), null, null, List.of(exercise(BENCH, "Bankdrücken", "reps_weight", set(Map.of("weightKg", 120, "reps", 5, "setType", "warmup")), heavySet)))));
        assertThat(created.get("server").get("personalRecordCount").asInt()).isOne();

        // Korrektur je Satz, dann Löschen der Einheit
        Map<String, Object> correction = op("logged-set", UUID.fromString((String) heavySet.get("id")), "UPDATE", Map.of("reps", 4));
        correction.put("clientTs", Instant.now());
        assertThat(push(user, correction).get("status").asString()).isEqualTo("APPLIED");
        assertThat(push(user, op("workout-session", sessionId, "DELETE", null)).get("status").asString()).isEqualTo("APPLIED");

        assertThat(events.of(WorkoutStarted.class)).hasSize(1);
        assertThat(events.of(SessionCompleted.class)).extracting(SessionCompleted::sessionId).containsExactly(earlier, sessionId);
        assertThat(events.of(PersonalRecordAchieved.class))
            .singleElement()
            .satisfies(record -> {
                assertThat(record.sessionId()).isEqualTo(sessionId);
                assertThat(record.kind()).isEqualTo("heaviest_weight");
                assertThat(record.value()).isEqualByComparingTo("105");
            });
        assertThat(events.of(SessionCorrected.class)).extracting(SessionCorrected::sessionId).containsExactly(sessionId);
        assertThat(events.of(SessionDeleted.class)).extracting(SessionDeleted::sessionId).containsExactly(sessionId);
        assertThat(pendingEvents(user)).isZero();

        // Ein weiterer Nachhol-Lauf stellt nichts erneut zu
        dispatcher.deliverDue();
        assertThat(events.all()).hasSize(6);
    }

    @Test
    void eventsCommittedBeforeARestartAreDeliveredOnceAfterwardsAndFailuresAreRetried() throws Exception {
        TestUser user = newUser();
        EventRecorder events = record(user);

        // Zustand nach einem Neustart zwischen Commit und Zustellung: Die Zeile steht in der Outbox, zugestellt ist nichts
        UUID sessionId = UUID.randomUUID();
        SessionDeleted lost = new SessionDeleted(user.ownerId(), sessionId);
        jdbc.update(
            "insert into domain_event (id, owner_id, event_type, payload, occurred_at, attempts, next_attempt_at) values (?, ?, ?, ?, now(), 0, now())",
            UUID.randomUUID(),
            user.ownerId(),
            SessionDeleted.class.getName(),
            json.writeValueAsString(lost)
        );
        assertThat(events.all()).isEmpty();
        // Zwei Läufe gleichzeitig (z. B. zwei Instanzen nach dem Start): genau eine Zustellung
        CompletableFuture<Integer> a = CompletableFuture.supplyAsync(dispatcher::deliverDue);
        CompletableFuture<Integer> b = CompletableFuture.supplyAsync(dispatcher::deliverDue);
        a.join();
        b.join();
        dispatcher.deliverDue();
        assertThat(events.of(SessionDeleted.class)).containsExactly(lost);

        // Ein Listener scheitert: Nichts ist zugestellt, später kommt das Ereignis genau einmal
        events.failOnce(WorkoutStarted.class);
        UUID workoutId = UUID.randomUUID();
        assertThat(push(user, op("active-workout", workoutId, "CREATE", activeWorkout(Instant.now(), null, Map.of()))).get("status").asString()).isEqualTo("APPLIED");
        assertThat(events.of(WorkoutStarted.class)).isEmpty();
        assertThat(pendingEvents(user)).isOne();
        assertThat(jdbc.queryForObject("select attempts from domain_event where owner_id = ? and delivered_at is null", Integer.class, user.ownerId())).isOne();
        dispatcher.deliverDue();
        assertThat(events.of(WorkoutStarted.class)).as("erst nach dem Abstand").isEmpty();
        jdbc.update("update domain_event set next_attempt_at = now() where owner_id = ? and delivered_at is null", user.ownerId());
        dispatcher.deliverDue();
        assertThat(events.of(WorkoutStarted.class)).singleElement().satisfies(event -> assertThat(event.workoutId()).isEqualTo(workoutId));
        assertThat(pendingEvents(user)).isZero();
    }

    @Test
    void otherPeopleGetNotFoundForForeignSessionsSetsAndWorkouts() throws Exception {
        TestUser owner = newUser();
        UUID workoutId = UUID.randomUUID();
        UUID sessionId = UUID.randomUUID();
        Map<String, Object> theSet = set(Map.of("weightKg", 60, "reps", 8));
        UUID exerciseId = UUID.randomUUID();
        Map<String, Object> exercise = new LinkedHashMap<>(exercise(BENCH, "Bankdrücken", "reps_weight", theSet));
        exercise.put("id", exerciseId.toString());
        push(owner, op("active-workout", workoutId, "CREATE", activeWorkout(Instant.now(), null, Map.of())));
        push(owner, op("workout-session", sessionId, "CREATE", session(Instant.now().minusSeconds(3600), null, null, List.of(exercise))));

        TestUser other = newUser();
        for (Map<String, Object> op : List.of(
            op("workout-session", sessionId, "UPDATE", Map.of("note", "fremd")),
            op("workout-session", sessionId, "DELETE", null),
            op("logged-set", UUID.fromString((String) theSet.get("id")), "UPDATE", Map.of("reps", 1)),
            op("logged-set", UUID.randomUUID(), "CREATE", Map.of("sessionExerciseId", exerciseId.toString(), "reps", 1)),
            op("active-workout", workoutId, "UPDATE", Map.of("deviceId", "fremd")),
            op("workout-session", sessionId, "CREATE", session(Instant.now().minusSeconds(60), null, null, List.of()))
        )) {
            JsonNode result = push(other, op);
            assertThat(result.get("status").asString()).as(op.toString()).isEqualTo("REJECTED");
            assertThat(result.get("errorKey").asString()).as(op.toString()).isEqualTo("error.notFound");
        }
        JsonNode snapshot = getJson(other, "/api/sync/snapshot");
        assertThat(entities(snapshot, "workout-session")).isEmpty();
        assertThat(jdbc.queryForObject("select note from workout_session where id = ?", String.class, sessionId)).isNull();
    }

    @Test
    void aDeletedPlanRemovesNoWorkouts() throws Exception {
        TestUser user = newUser();
        UUID planId = pushPlan(user, "Push");
        UUID workoutId = UUID.randomUUID();
        Instant start = Instant.now().minusSeconds(3600);
        push(user, op("active-workout", workoutId, "CREATE", activeWorkout(start, planId, Map.of())));
        UUID sessionId = UUID.randomUUID();
        push(user, op("workout-session", sessionId, "CREATE", session(start.minusSeconds(86_400), planId, "Push", List.of(exercise(BENCH, "Bankdrücken", "reps_weight", set(Map.of("weightKg", 60, "reps", 8)))))));

        assertThat(push(user, planOp(planId, "DELETE", null)).get("status").asString()).isEqualTo("APPLIED");

        assertThat(jdbc.queryForObject("select count(*) from workout_plan where id = ?", Long.class, planId)).isZero();
        Map<String, Object> session = jdbc.queryForMap("select plan_id, plan_name from workout_session where id = ?", sessionId);
        assertThat(session.get("plan_id")).as("Verweis geleert").isNull();
        assertThat(session.get("plan_name")).as("Name bleibt als Momentaufnahme").isEqualTo("Push");
        assertThat(jdbc.queryForObject("select count(*) from logged_set l join session_exercise e on e.id = l.session_exercise_id where e.session_id = ?", Long.class, sessionId)).isOne();
        assertThat(jdbc.queryForObject("select plan_id from active_workout where id = ?", UUID.class, workoutId)).as("Training läuft weiter").isNull();

        // Abschluss eines offline gestarteten Trainings mit dem gelöschten Plan: Einheit ohne Verweis, mit Namen
        JsonNode completed = push(user, op("workout-session", UUID.randomUUID(), "CREATE", with(session(start, planId, "Push", List.of()), "activeWorkoutId", workoutId.toString())));
        assertThat(completed.get("status").asString()).as(completed.toString()).isEqualTo("APPLIED");
        assertThat(completed.get("server").get("planId").isNull()).isTrue();
        assertThat(completed.get("server").get("planName").asString()).isEqualTo("Push");
    }

    @Test
    void correctionsPerSetFollowNewestWinsAndRecalculate() throws Exception {
        TestUser user = newUser();
        UUID sessionId = UUID.randomUUID();
        UUID exerciseId = UUID.randomUUID();
        Map<String, Object> theSet = set(Map.of("weightKg", 50, "reps", 10));
        Map<String, Object> exercise = new LinkedHashMap<>(exercise(SQUAT, "Kniebeuge", "reps_weight", theSet));
        exercise.put("id", exerciseId.toString());
        Instant start = Instant.now().minusSeconds(7200);
        JsonNode created = push(user, op("workout-session", sessionId, "CREATE", session(start, null, null, List.of(exercise))));
        assertThat(created.get("server").get("volumeKg").decimalValue()).isEqualByComparingTo("500");
        UUID setId = UUID.fromString((String) theSet.get("id"));

        Map<String, Object> newer = op("logged-set", setId, "UPDATE", Map.of("weightKg", 60));
        newer.put("clientTs", Instant.now());
        assertThat(push(user, newer).get("server").get("weightKg").decimalValue()).isEqualByComparingTo("60");
        Map<String, Object> older = op("logged-set", setId, "UPDATE", Map.of("weightKg", 55, "reps", 12));
        older.put("clientTs", Instant.now().minusSeconds(30));
        older.put("fieldClock", Map.of("weightKg", Instant.now().minusSeconds(30), "reps", Instant.now().plusSeconds(1)));
        JsonNode mixed = push(user, older);
        assertThat(mixed.get("discardedFields")).extracting(JsonNode::asString).containsExactly("weightKg");
        assertThat(mixed.get("server").get("reps").asInt()).isEqualTo(12);

        // Satz hinzufügen und löschen; jede Korrektur rechnet die Einheit neu und erhöht ihre Version
        UUID added = UUID.randomUUID();
        Map<String, Object> add = op("logged-set", added, "CREATE", Map.of("sessionExerciseId", exerciseId.toString(), "weightKg", 40, "reps", 5));
        assertThat(push(user, add).get("server").get("position").asInt()).isOne();
        JsonNode afterAdd = getJson(user, "/api/sync/snapshot").get("entities").get("workout-session").get(0);
        assertThat(afterAdd.get("volumeKg").decimalValue()).isEqualByComparingTo(String.valueOf(60 * 12 + 40 * 5));
        assertThat(afterAdd.get("version").asLong()).isGreaterThan(created.get("version").asLong());
        assertThat(afterAdd.get("revisedAt").isNull()).isFalse();
        assertThat(push(user, op("logged-set", added, "DELETE", null)).get("status").asString()).isEqualTo("APPLIED");
        JsonNode afterDelete = getJson(user, "/api/sync/snapshot").get("entities").get("workout-session").get(0);
        assertThat(afterDelete.get("setCount").asInt()).isOne();
        assertThat(afterDelete.get("volumeKg").decimalValue()).isEqualByComparingTo("720");

        // Ende korrigieren, Bewertung setzen; Übungen bleiben unveränderlich
        Map<String, Object> end = op("workout-session", sessionId, "UPDATE", Map.of("endedAt", start.plusSeconds(3600).toString(), "endCorrected", true, "rating", 5));
        end.put("clientTs", Instant.now());
        JsonNode corrected = push(user, end);
        assertThat(corrected.get("server").get("durationSeconds").asInt()).isEqualTo(3600);
        assertThat(corrected.get("server").get("endCorrected").asBoolean()).isTrue();
        Map<String, Object> rewrite = op("workout-session", sessionId, "UPDATE", Map.of("exercises", List.of()));
        rewrite.put("clientTs", Instant.now());
        assertThat(push(user, rewrite).get("errorKey").asString()).isEqualTo("error.sync.operationNotAllowed");

        // Zeitpunkte aus der Zukunft gelten höchstens als jetzt plus erlaubte Abweichung
        Map<String, Object> future = op("logged-set", setId, "UPDATE", Map.of("completedAt", Instant.now().plus(30, ChronoUnit.DAYS).toString()));
        future.put("clientTs", Instant.now());
        Instant completedAt = Instant.parse(push(user, future).get("server").get("completedAt").asString());
        assertThat(completedAt).isBefore(Instant.now().plus(1, ChronoUnit.HOURS));
    }

    @Test
    void aSetAddedAfterADeletionGoesToTheEndInAnyFieldOrder() throws Exception {
        TestUser user = newUser();
        UUID exerciseId = UUID.randomUUID();
        Map<String, Object> first = set(Map.of("weightKg", 50, "reps", 10));
        Map<String, Object> middle = set(Map.of("weightKg", 55, "reps", 8));
        Map<String, Object> last = set(Map.of("weightKg", 60, "reps", 6));
        Map<String, Object> exercise = new LinkedHashMap<>(exercise(SQUAT, "Kniebeuge", "reps_weight", first, middle, last));
        exercise.put("id", exerciseId.toString());
        push(user, op("workout-session", UUID.randomUUID(), "CREATE", session(Instant.now().minusSeconds(7200), null, null, List.of(exercise))));
        assertThat(push(user, op("logged-set", UUID.fromString((String) middle.get("id")), "DELETE", null)).get("status").asString()).isEqualTo("APPLIED");

        // Positionen jetzt 0 und 2: Der neue Satz kommt nach 2, nicht auf die 2 (Zahl der Sätze)
        UUID appended = UUID.randomUUID();
        Map<String, Object> append = new LinkedHashMap<>();
        append.put("weightKg", 40);
        append.put("reps", 5);
        append.put("sessionExerciseId", exerciseId.toString());
        assertThat(push(user, op("logged-set", appended, "CREATE", append)).get("server").get("position").asInt()).isEqualTo(3);

        // Eine mitgeschickte Position gilt, auch wenn sie vor sessionExerciseId steht
        Map<String, Object> placed = new LinkedHashMap<>();
        placed.put("position", 9);
        placed.put("sessionExerciseId", exerciseId.toString());
        placed.put("reps", 4);
        assertThat(push(user, op("logged-set", UUID.randomUUID(), "CREATE", placed)).get("server").get("position").asInt()).isEqualTo(9);

        JsonNode sets = getJson(user, "/api/sync/snapshot").get("entities").get("workout-session").get(0).get("exercises").get(0).get("sets");
        assertThat(sets.valueStream().map(set -> set.get("position").asInt()).toList()).containsExactly(0, 2, 3, 9);
        assertThat(sets.get(2).get("id").asString()).isEqualTo(appended.toString());
    }

    @Test
    void aStartDecadesAgoGivesNoNegativeDuration() throws Exception {
        TestUser user = newUser();
        Map<String, Object> patch = with(
            session(Instant.parse("1900-01-01T00:00:00Z"), null, null, List.of(exercise(PLANK, "Unterarmstütz", "hold_time", set(Map.of("durationSeconds", 60))))),
            "endedAt",
            Instant.now().toString()
        );
        JsonNode server = push(user, op("workout-session", UUID.randomUUID(), "CREATE", patch)).get("server");
        assertThat(server.get("durationSeconds").asInt()).isEqualTo(Integer.MAX_VALUE);
        assertThat(server.get("pauseSeconds").asInt()).isPositive();
    }

    @Test
    void exercisesUsedInWorkoutsCannotBeDeletedAndFollowMerges() throws Exception {
        TestUser user = newUser();
        UUID own = ownExercise(user);
        UUID sessionId = UUID.randomUUID();
        JsonNode created = push(user, op("workout-session", sessionId, "CREATE", session(Instant.now().minusSeconds(3600), null, "Rücken", List.of(exercise(own, "Eigene", "reps_weight", set(Map.of("weightKg", 20, "reps", 10)))))));
        assertThat(created.get("status").asString()).as(created.toString()).isEqualTo("APPLIED");
        UUID workoutId = UUID.randomUUID();
        Map<String, Object> replacedToday = Map.of("exerciseId", SQUAT.toString(), "replacedFrom", Map.of("exerciseId", own.toString(), "exerciseName", "Eigene"));
        push(user, op("active-workout", workoutId, "CREATE", activeWorkout(Instant.now(), null, Map.of("exercises", List.of(Map.of("exerciseId", own.toString()), replacedToday)))));

        JsonNode deleteExercise = push(user, exerciseOp(own, "DELETE"));
        assertThat(deleteExercise.get("errorKey").asString()).isEqualTo("error.exercise.inUse");
        assertThat(usages.stream().flatMap(usage -> usage.uses(own, user.ownerId()).stream()).toList())
            .singleElement()
            .satisfies(use -> {
                assertThat(use.area()).isEqualTo("workouts");
                assertThat(use.names()).containsExactly("Rücken", Instant.now().toString().substring(0, 10));
            });
        assertThat(usages.stream().mapToLong(usage -> usage.countUses(own)).sum()).isOne();

        // Fremde eigene Übungen sind nicht verwendbar
        TestUser other = newUser();
        JsonNode foreign = push(other, op("workout-session", UUID.randomUUID(), "CREATE", session(Instant.now().minusSeconds(60), null, null, List.of(exercise(own, "Fremd", "reps_weight")))));
        assertThat(foreign.get("errorKey").asString()).isEqualTo("error.workout.exerciseUnavailable");

        long reassigned = tx.execute(status -> participants.stream().mapToLong(participant -> participant.reassign(own, ROW)).sum());
        assertThat(reassigned).isEqualTo(2);
        assertThat(jdbc.queryForObject("select exercise_id from session_exercise where session_id = ?", UUID.class, sessionId)).isEqualTo(ROW);
        assertThat(jdbc.queryForObject("select max(version) from sync_change where entity = 'workout-session' and entity_id = ?", Long.class, sessionId)).isGreaterThan(
            created.get("version").asLong()
        );
        assertThat(jdbc.queryForObject("select state from active_workout where id = ?", String.class, workoutId)).contains(ROW.toString()).doesNotContain(own.toString());
        assertThat(push(user, exerciseOp(own, "DELETE")).get("status").asString()).isEqualTo("APPLIED");
    }

    @Test
    void workoutsArePartOfExportAndImport() throws Exception {
        TestUser user = newUser();
        UUID sessionId = UUID.randomUUID();
        push(user, op("workout-session", sessionId, "CREATE", session(Instant.now().minusSeconds(3600), null, "Beine", List.of(exercise(SQUAT, "Kniebeuge", "reps_weight", set(Map.of("weightKg", 90, "reps", 5)))))));
        push(user, op("active-workout", UUID.randomUUID(), "CREATE", activeWorkout(Instant.now(), null, Map.of())));

        UserDataDocument export = registry.export(user.ownerId());
        TestUser other = newUser();
        EventRecorder events = record(other);
        List<ImportResult> preview = registry.importData(other.ownerId(), export, ImportMode.PREVIEW);
        assertThat(preview).filteredOn(result -> result.section().equals("workouts")).singleElement().satisfies(result -> assertThat(result.created()).isOne());
        registry.importData(other.ownerId(), export, ImportMode.APPLY);

        JsonNode copy = getJson(other, "/api/sync/snapshot").get("entities").get("workout-session").get(0);
        assertThat(copy.get("id").asString()).as("vergebene ID wird ersetzt").isNotEqualTo(sessionId.toString());
        assertThat(copy.get("planName").asString()).isEqualTo("Beine");
        assertThat(copy.get("volumeKg").decimalValue()).isEqualByComparingTo("450");
        assertThat(copy.get("exercises").get(0).get("sets")).hasSize(1);
        assertThat(jdbc.queryForObject("select count(*) from active_workout where owner_id = ?", Long.class, other.ownerId())).isZero();
        assertThat(events.all()).as("Import ist kein Training").isEmpty();

        // Eigener Import: vorhanden, nichts doppelt
        List<ImportResult> again = registry.importData(user.ownerId(), export, ImportMode.APPLY);
        assertThat(again).filteredOn(result -> result.section().equals("workouts")).singleElement().satisfies(result -> assertThat(result.existing()).isOne());
    }

    @Test
    void planFulfillmentUsesTheTargetsAndDeviceMetricsAreCompared() throws Exception {
        TestUser user = newUser();
        Instant start = Instant.now().truncatedTo(ChronoUnit.SECONDS).minusSeconds(3600);
        Map<String, Object> bench = new LinkedHashMap<>(
            exercise(BENCH, "Bankdrücken", "reps_weight", set(Map.of("weightKg", 80, "reps", 10)), set(Map.of("weightKg", 80, "reps", 8)))
        );
        bench.put("targets", List.of(Map.of("weightKg", 80, "reps", 10), Map.of("weightKg", 80, "reps", 10), Map.of("reps", 10)));
        Map<String, Object> patch = new LinkedHashMap<>(session(start, null, null, List.of(bench)));
        Map<String, Object> client = new LinkedHashMap<>();
        client.put("durationSeconds", 2700);
        client.put("activeSeconds", 90);
        client.put("pauseSeconds", 2610);
        client.put("setCount", 2);
        client.put("volumeKg", 1440);
        client.put("workSeconds", 0);
        client.put("distanceMeters", 0);
        client.put("planFulfillmentPercent", 33);
        patch.put("clientMetrics", client);
        double matchesBefore = counter("match");
        double mismatchesBefore = counter("mismatch");

        JsonNode created = push(user, op("workout-session", UUID.randomUUID(), "CREATE", patch));
        assertThat(created.get("status").asString()).as(created.toString()).isEqualTo("APPLIED");
        // 8 von 10 Wiederholungen liegt unter 90 %: einer von drei geplanten Sätzen erfüllt
        assertThat(created.get("server").get("planFulfillmentPercent").asInt()).isEqualTo(33);
        assertThat(created.get("server").get("exercises").get(0).get("targets")).hasSize(3);
        assertThat(created.get("server").get("exercises").get(0).get("targets").get(2).get("reps").asInt()).isEqualTo(10);
        assertThat(counter("match")).isEqualTo(matchesBefore + 1);

        // Weicht das Gerät ab, gilt der Server; gezählt wird die Abweichung
        Map<String, Object> wrong = new LinkedHashMap<>(session(start.plusSeconds(10), null, null, List.of(exercise(BENCH, "Bankdrücken", "reps_weight", set(Map.of("weightKg", 80, "reps", 10))))));
        wrong.put("clientMetrics", Map.of("durationSeconds", 1, "planFulfillmentPercent", 100));
        JsonNode corrected = push(user, op("workout-session", UUID.randomUUID(), "CREATE", wrong));
        assertThat(corrected.get("server").get("durationSeconds").asInt()).isEqualTo(2700);
        assertThat(corrected.get("server").get("planFulfillmentPercent").isNull()).as("ohne Zielsätze keine Planerfüllung").isTrue();
        assertThat(counter("mismatch")).isEqualTo(mismatchesBefore + 1);

        // Unbekannte Felder in Zielsätzen sind ungültig
        Map<String, Object> invalid = new LinkedHashMap<>(exercise(BENCH, "Bankdrücken", "reps_weight"));
        invalid.put("targets", List.of(Map.of("reps", 10, "restSeconds", 90)));
        assertThat(push(user, op("workout-session", UUID.randomUUID(), "CREATE", session(start, null, null, List.of(invalid)))).get("errorKey").asString()).isEqualTo(
            "error.validation"
        );
    }

    @Test
    void personalRecordsFollowCompletionCorrectionAndDeletion() throws Exception {
        TestUser user = newUser();
        EventRecorder events = record(user);
        Instant first = Instant.now().minus(3, ChronoUnit.DAYS);
        UUID earlier = UUID.randomUUID();
        Map<String, Object> earlierSet = set(Map.of("weightKg", 100, "reps", 5));
        push(user, op("workout-session", earlier, "CREATE", session(first, null, null, List.of(exercise(BENCH, "Bankdrücken", "reps_weight", earlierSet)))));
        assertThat(records(user)).containsExactlyInAnyOrder("estimated_max/0=116.7@" + earlier, "heaviest_weight/5=100.0@" + earlier);

        UUID later = UUID.randomUUID();
        Map<String, Object> heavy = set(Map.of("weightKg", 102.5, "reps", 5));
        JsonNode created = push(user, op("workout-session", later, "CREATE", session(first.plus(1, ChronoUnit.DAYS), null, null, List.of(exercise(BENCH, "Bankdrücken", "reps_weight", heavy)))));
        JsonNode stored = created.get("server");
        assertThat(stored.get("personalRecordCount").asInt()).isEqualTo(2);
        assertThat(stored.get("personalRecords")).extracting(node -> node.get("kind").asString()).containsExactly("heaviest_weight", "estimated_max");
        assertThat(stored.get("personalRecords").get(0).get("setId").asString()).isEqualTo(heavy.get("id"));
        assertThat(stored.get("personalRecords").get(0).get("reps").asInt()).isEqualTo(5);
        assertThat(stored.get("personalRecords").get(1).get("value").decimalValue()).isEqualByComparingTo("119.6");
        assertThat(events.of(PersonalRecordAchieved.class)).extracting(PersonalRecordAchieved::kind).containsExactly("heaviest_weight", "estimated_max");
        assertThat(records(user)).containsExactlyInAnyOrder("estimated_max/0=119.6@" + later, "heaviest_weight/5=102.5@" + later);

        // Korrektur unter den früheren Wert: keine Bestleistung mehr, Bestwerte wieder aus der früheren Einheit
        Map<String, Object> correction = op("logged-set", UUID.fromString((String) heavy.get("id")), "UPDATE", Map.of("weightKg", 90));
        correction.put("clientTs", Instant.now());
        push(user, correction);
        JsonNode afterCorrection = getJson(user, "/api/sync/snapshot").get("entities").get("workout-session").get(1);
        assertThat(afterCorrection.get("personalRecordCount").asInt()).isZero();
        assertThat(afterCorrection.get("personalRecords")).isEmpty();
        assertThat(records(user)).containsExactlyInAnyOrder("estimated_max/0=116.7@" + earlier, "heaviest_weight/5=100.0@" + earlier);
        assertThat(events.of(PersonalRecordAchieved.class)).as("Korrekturen melden keine Bestleistung").hasSize(2);

        // Löschen der früheren Einheit: Bestwerte kommen aus der verbliebenen
        push(user, op("workout-session", earlier, "DELETE", null));
        assertThat(records(user)).containsExactlyInAnyOrder("estimated_max/0=105.0@" + later, "heaviest_weight/5=90.0@" + later);
        push(user, op("workout-session", later, "DELETE", null));
        assertThat(records(user)).isEmpty();
    }

    @Test
    void laterSessionsFollowWhenAnEarlierSessionArrivesChangesOrGoes() throws Exception {
        // Zwei Geräte bzw. Sync in umgekehrter Zeitfolge: die spätere Einheit kommt zuerst an und hat noch keinen Vergleich
        TestUser user = newUser();
        EventRecorder events = record(user);
        Instant first = Instant.now().minus(3, ChronoUnit.DAYS);
        UUID later = UUID.randomUUID();
        push(user, op("workout-session", later, "CREATE", session(first.plus(1, ChronoUnit.DAYS), null, null, List.of(exercise(BENCH, "Bankdrücken", "reps_weight", set(Map.of("weightKg", 102.5, "reps", 5)))))));
        assertThat(recordCount(user, later)).isZero();
        long cursor = getJson(user, "/api/sync/changes?since=0").get("next").asLong();

        UUID earlier = UUID.randomUUID();
        Map<String, Object> earlierSet = set(Map.of("weightKg", 100, "reps", 5));
        JsonNode created = push(user, op("workout-session", earlier, "CREATE", session(first, null, null, List.of(exercise(BENCH, "Bankdrücken", "reps_weight", earlierSet)))));
        assertThat(created.get("server").get("personalRecordCount").asInt()).isZero();
        assertThat(recordCount(user, later)).as("die spätere Einheit hat jetzt einen Vergleich").isEqualTo(2);
        assertThat(weeklyRecordCount(user)).isEqualTo(2);
        assertThat(getJson(user, "/api/sync/changes?since=" + cursor).get("changes").valueStream().map(change -> change.get("id").asString()))
            .as("Geräte holen die neu berechnete Einheit ab")
            .contains(later.toString());
        assertThat(events.of(PersonalRecordAchieved.class)).as("Neuberechnung meldet keine Bestleistung").isEmpty();

        // Korrektur der früheren Einheit über den späteren Wert: spätere Einheit ohne Bestleistung
        Map<String, Object> correction = op("logged-set", UUID.fromString((String) earlierSet.get("id")), "UPDATE", Map.of("weightKg", 110));
        correction.put("clientTs", Instant.now());
        push(user, correction);
        assertThat(recordCount(user, later)).isZero();
        assertThat(weeklyRecordCount(user)).isZero();

        // Löschen der früheren Einheit: wieder ohne Vergleich
        Map<String, Object> back = op("logged-set", UUID.fromString((String) earlierSet.get("id")), "UPDATE", Map.of("weightKg", 100));
        back.put("clientTs", Instant.now());
        push(user, back);
        assertThat(recordCount(user, later)).isEqualTo(2);
        push(user, op("workout-session", earlier, "DELETE", null));
        assertThat(recordCount(user, later)).isZero();
        assertThat(weeklyRecordCount(user)).isZero();
    }

    private int recordCount(TestUser user, UUID sessionId) {
        return jdbc.queryForObject("select personal_record_count from workout_session where owner_id = ? and id = ?", Integer.class, user.ownerId(), sessionId);
    }

    private int weeklyRecordCount(TestUser user) {
        return jdbc.queryForObject("select coalesce(sum(personal_record_count), 0) from weekly_stat where owner_id = ?", Integer.class, user.ownerId());
    }

    @Test
    void lessAssistanceAndMoreAddedWeightArePersonalRecords() throws Exception {
        TestUser user = newUser();
        Instant first = Instant.now().minus(3, ChronoUnit.DAYS);
        UUID earlier = UUID.randomUUID();
        push(
            user,
            op(
                "workout-session",
                earlier,
                "CREATE",
                session(
                    first,
                    null,
                    null,
                    List.of(
                        exercise(ASSISTED, "Klimmzug unterstützt", "reps_assisted", set(Map.of("weightKg", 25, "reps", 8))),
                        exercise(SIT_UP, "Sit-up", "reps_bodyweight", set(Map.of("weightKg", 5, "reps", 20)))
                    )
                )
            )
        );
        assertThat(records(user, ASSISTED, SIT_UP)).containsExactlyInAnyOrder("least_assistance/8=25.0@" + earlier, "heaviest_weight/20=5.0@" + earlier, "most_reps/0=20.0@" + earlier);

        UUID later = UUID.randomUUID();
        Map<String, Object> lessHelp = set(Map.of("weightKg", 20, "reps", 8));
        JsonNode created = push(
            user,
            op(
                "workout-session",
                later,
                "CREATE",
                session(
                    first.plus(1, ChronoUnit.DAYS),
                    null,
                    null,
                    List.of(
                        exercise(ASSISTED, "Klimmzug unterstützt", "reps_assisted", set(Map.of("weightKg", 30, "reps", 8)), lessHelp),
                        exercise(SIT_UP, "Sit-up", "reps_bodyweight", set(Map.of("weightKg", 7.5, "reps", 20)))
                    )
                )
            )
        );
        JsonNode stored = created.get("server");
        // Weniger Unterstützung ist Fortschritt (FA-TYPE-09), mehr Zusatzgewicht bei Körpergewicht ebenso
        assertThat(stored.get("personalRecords")).extracting(node -> node.get("kind").asString()).containsExactly("least_assistance", "heaviest_weight");
        assertThat(stored.get("personalRecords").get(0).get("setId").asString()).isEqualTo(lessHelp.get("id"));
        assertThat(stored.get("personalRecords").get(0).get("value").decimalValue()).isEqualByComparingTo("20");
        assertThat(records(user, ASSISTED, SIT_UP)).contains("least_assistance/8=20.0@" + later, "heaviest_weight/20=7.5@" + later);
    }

    @Test
    void roundFormatsStoreGroupParamsAndRoundsAndYieldMostRoundsPerTimeCap() throws Exception {
        TestUser user = newUser();
        Instant first = Instant.now().minus(3, ChronoUnit.DAYS);
        UUID earlier = UUID.randomUUID();
        push(user, op("workout-session", earlier, "CREATE", session(first, null, null, amrap(UUID.randomUUID(), 720, 3, 0))));
        assertThat(records(user, SIT_UP, ROW)).contains("amrap_rounds/720=3.0@" + earlier);

        UUID later = UUID.randomUUID();
        UUID group = UUID.randomUUID();
        JsonNode created = push(user, op("workout-session", later, "CREATE", session(first.plus(1, ChronoUnit.DAYS), null, null, amrap(group, 720, 4, 6))));
        assertThat(created.get("status").asString()).as(created.toString()).isEqualTo("APPLIED");
        JsonNode stored = created.get("server");
        JsonNode exercise = stored.get("exercises").get(0);
        assertThat(exercise.get("groupParams").get("timeCapSeconds").asInt()).isEqualTo(720);
        assertThat(exercise.get("sets").get(3).get("round").asInt()).isEqualTo(4);
        assertThat(exercise.get("sets").get(4).get("partial").asBoolean()).isTrue();
        // Vier Runden schlagen drei im selben Zeitfenster; alle Runden erfüllt, die angefangene zählt nicht
        assertThat(stored.get("personalRecords")).extracting(node -> node.get("kind").asString()).contains("amrap_rounds");
        assertThat(stored.get("planFulfillmentPercent").asInt()).isEqualTo(100);
        assertThat(records(user, SIT_UP, ROW)).contains("amrap_rounds/720=4.0@" + later);

        // Ein kürzeres Zeitfenster ist nicht vergleichbar: kein Bestwert gegen 720 s
        UUID shorter = UUID.randomUUID();
        JsonNode other = push(user, op("workout-session", shorter, "CREATE", session(first.plus(2, ChronoUnit.DAYS), null, null, amrap(UUID.randomUUID(), 600, 5, 0))));
        assertThat(other.get("server").get("personalRecords")).extracting(node -> node.get("kind").asString()).doesNotContain("amrap_rounds");
        assertThat(records(user, SIT_UP, ROW)).contains("amrap_rounds/720=4.0@" + later, "amrap_rounds/600=5.0@" + shorter);

        // Ungültige Parameter der Gruppe und Parameter ohne Gruppe sind ungültig
        Map<String, Object> invalid = new LinkedHashMap<>(amrap(UUID.randomUUID(), 720, 1, 0).getFirst());
        invalid.put("groupParams", Map.of("timeCapSeconds", 10));
        assertThat(push(user, op("workout-session", UUID.randomUUID(), "CREATE", session(first, null, null, List.of(invalid)))).get("errorKey").asString()).isEqualTo(
            "error.validation"
        );
        Map<String, Object> loose = new LinkedHashMap<>(exercise(BENCH, "Bankdrücken", "reps_weight"));
        loose.put("groupParams", Map.of("rounds", 3));
        assertThat(push(user, op("workout-session", UUID.randomUUID(), "CREATE", session(first, null, null, List.of(loose)))).get("errorKey").asString()).isEqualTo(
            "error.validation"
        );
    }

    /** AMRAP aus Sit-up und Rudern mit {@code rounds} Runden und Wiederholungen der angefangenen Runde. */
    private static List<Map<String, Object>> amrap(UUID group, int timeCap, int rounds, int partialReps) {
        List<Map<String, Object>> exercises = new ArrayList<>();
        for (UUID exerciseId : List.of(SIT_UP, ROW)) {
            List<Map<String, Object>> sets = new ArrayList<>();
            for (int round = 1; round <= rounds; round++) {
                sets.add(set(Map.of("reps", 10, "round", round)));
            }
            if (partialReps > 0 && exerciseId.equals(SIT_UP)) {
                sets.add(set(Map.of("reps", partialReps, "round", rounds + 1, "partial", true)));
            }
            Map<String, Object> exercise = new LinkedHashMap<>(exercise(exerciseId, exerciseId.equals(SIT_UP) ? "Sit-up" : "Rudern", "reps_bodyweight"));
            exercise.put("sets", sets);
            exercise.put("groupId", group.toString());
            exercise.put("groupType", "amrap");
            exercise.put("groupParams", Map.of("timeCapSeconds", timeCap));
            exercise.put("targets", List.of(Map.of("reps", 10)));
            exercises.add(exercise);
        }
        return exercises;
    }

    @Test
    void importAndMergeRecalculateRecordsWithoutEvents() throws Exception {
        TestUser user = newUser();
        Instant start = Instant.now().minus(5, ChronoUnit.DAYS);
        push(user, op("workout-session", UUID.randomUUID(), "CREATE", session(start, null, null, List.of(exercise(SQUAT, "Kniebeuge", "reps_weight", set(Map.of("weightKg", 100, "reps", 5)))))));
        push(user, op("workout-session", UUID.randomUUID(), "CREATE", session(start.plus(1, ChronoUnit.DAYS), null, null, List.of(exercise(SQUAT, "Kniebeuge", "reps_weight", set(Map.of("weightKg", 110, "reps", 5)))))));
        UserDataDocument export = registry.export(user.ownerId());

        // Import bei einer anderen Person: zweite Einheit bekommt ihre Bestleistungen, Bestwerte stehen, kein Ereignis
        TestUser other = newUser();
        EventRecorder events = record(other);
        registry.importData(other.ownerId(), export, ImportMode.APPLY);
        JsonNode sessions = getJson(other, "/api/sync/snapshot").get("entities").get("workout-session");
        assertThat(sessions.get(0).get("personalRecordCount").asInt()).isZero();
        assertThat(sessions.get(1).get("personalRecordCount").asInt()).isEqualTo(2);
        assertThat(records(other)).contains("heaviest_weight/5=110.0@" + sessions.get(1).get("id").asString());
        assertThat(events.all()).isEmpty();

        // Zusammenführen: Die eigene Übung mit schwererem Satz wird zur Kniebeuge, Bestwerte und Bestleistungen neu
        UUID own = ownExercise(other);
        UUID ownSession = UUID.randomUUID();
        push(other, op("workout-session", ownSession, "CREATE", session(start.plus(2, ChronoUnit.DAYS), null, null, List.of(exercise(own, "Eigene", "reps_weight", set(Map.of("weightKg", 120, "reps", 5)))))));
        assertThat(records(other)).contains("heaviest_weight/5=110.0@" + sessions.get(1).get("id").asString());
        tx.executeWithoutResult(status -> participants.forEach(participant -> participant.reassign(own, SQUAT)));
        assertThat(records(other)).contains("heaviest_weight/5=120.0@" + ownSession).noneMatch(entry -> entry.contains("110.0"));
        JsonNode merged = getJson(other, "/api/sync/snapshot").get("entities").get("workout-session").get(2);
        assertThat(merged.get("personalRecordCount").asInt()).as("nach dem Umhängen ist der Satz eine Bestleistung").isEqualTo(2);
        assertThat(events.all()).as("nur der Abschluss der eigenen Einheit, nichts aus dem Zusammenführen").singleElement().isInstanceOf(SessionCompleted.class);
    }

    @Test
    void voiceCommandsAreCountedWithoutPersonalReference() throws Exception {
        TestUser user = newUser();
        Instant start = Instant.now().truncatedTo(ChronoUnit.SECONDS).minusSeconds(7200);
        Map<String, Object> bench = exercise(
            BENCH,
            "Bankdrücken",
            "reps_weight",
            set(Map.of("weightKg", 80, "reps", 8, "inputMethod", "voice")),
            set(Map.of("weightKg", 80, "reps", 8))
        );
        Map<String, Object> patch = new LinkedHashMap<>(session(start, null, null, List.of(bench)));
        patch.put("clientMetrics", Map.of("voiceCommands", 5, "voiceUndone", 1, "voiceNotUnderstood", 2, "voiceBasicOnly", 3, "volumeKg", "x"));
        double voiceSets = meter("gymprint.workout.sets", "input", "voice");
        double tapSets = meter("gymprint.workout.sets", "input", "tap");
        double executed = meter("gymprint.voice.commands", "result", "executed");
        double undone = meter("gymprint.voice.commands", "result", "undone");
        double notUnderstood = meter("gymprint.voice.commands", "result", "not_understood");
        double basicOnly = meter("gymprint.voice.commands", "result", "basic_only");

        JsonNode created = push(user, op("workout-session", UUID.randomUUID(), "CREATE", patch));
        assertThat(created.get("status").asString()).as(created.toString()).isEqualTo("APPLIED");
        assertThat(created.get("server").get("exercises").get(0).get("sets").get(0).get("inputMethod").asString()).isEqualTo("voice");
        assertThat(meter("gymprint.workout.sets", "input", "voice")).isEqualTo(voiceSets + 1);
        assertThat(meter("gymprint.workout.sets", "input", "tap")).isEqualTo(tapSets + 1);
        assertThat(meter("gymprint.voice.commands", "result", "executed")).isEqualTo(executed + 5);
        assertThat(meter("gymprint.voice.commands", "result", "undone")).isEqualTo(undone + 1);
        assertThat(meter("gymprint.voice.commands", "result", "not_understood")).isEqualTo(notUnderstood + 2);
        assertThat(meter("gymprint.voice.commands", "result", "basic_only")).isEqualTo(basicOnly + 3);
        // Unsinnige Werte sind begrenzt und kein Fehler
        Map<String, Object> huge = new LinkedHashMap<>(session(start.plusSeconds(3600), null, null, List.of(exercise(BENCH, "Bankdrücken", "reps_weight", set(Map.of("weightKg", 80, "reps", 8))))));
        huge.put("clientMetrics", Map.of("voiceCommands", 1e12, "voiceUndone", -3));
        assertThat(push(user, op("workout-session", UUID.randomUUID(), "CREATE", huge)).get("status").asString()).isEqualTo("APPLIED");
        assertThat(meter("gymprint.voice.commands", "result", "executed")).isEqualTo(executed + 5 + 10_000);
        assertThat(meter("gymprint.voice.commands", "result", "undone")).isEqualTo(undone + 1);
    }

    private double meter(String name, String tag, String value) {
        var counter = meters.find(name).tag(tag, value).counter();
        return counter == null ? 0 : counter.count();
    }

    private double counter(String result) {
        var counter = meters.find("gymprint.workout.metrics").tag("result", result).counter();
        return counter == null ? 0 : counter.count();
    }

    /** Aktuelle Bestwerte der Person als „Art/Wiederholungen=Wert@Einheit“. */
    private List<String> records(TestUser user) {
        return jdbc.query(
            "select kind, reps, value, session_id from personal_record where owner_id = ? and exercise_id in (?, ?)",
            (rs, row) -> rs.getString(1) + "/" + rs.getInt(2) + "=" + rs.getBigDecimal(3).setScale(1) + "@" + rs.getObject(4, UUID.class),
            user.ownerId(),
            BENCH,
            SQUAT
        );
    }

    private List<String> records(TestUser user, UUID first, UUID second) {
        return jdbc.query(
            "select kind, reps, value, session_id from personal_record where owner_id = ? and exercise_id in (?, ?)",
            (rs, row) -> rs.getString(1) + "/" + rs.getInt(2) + "=" + rs.getBigDecimal(3).setScale(1) + "@" + rs.getObject(4, UUID.class),
            user.ownerId(),
            first,
            second
        );
    }

    // --- Hilfen ---

    private static List<JsonNode> entities(JsonNode snapshot, String entity) {
        List<JsonNode> list = new ArrayList<>();
        JsonNode node = snapshot.get("entities").get(entity);
        if (node != null) {
            node.forEach(list::add);
        }
        return list;
    }

    private long pendingEvents(TestUser user) {
        return jdbc.queryForObject("select count(*) from domain_event where owner_id = ? and delivered_at is null", Long.class, user.ownerId());
    }

    private UUID pushPlan(TestUser user, String name) throws Exception {
        UUID id = UUID.randomUUID();
        Map<String, Object> exercise = Map.of("id", UUID.randomUUID(), "exerciseId", BENCH, "sets", List.of(Map.of("weightKg", 60, "reps", 8)));
        JsonNode result = push(user, planOp(id, "CREATE", Map.of("name", name, "exercises", List.of(exercise))));
        assertThat(result.get("status").asString()).as(result.toString()).isEqualTo("APPLIED");
        return id;
    }

    private UUID ownExercise(TestUser user) throws Exception {
        UUID id = UUID.randomUUID();
        Map<String, Object> fields = new LinkedHashMap<>();
        fields.put("nameDe", "Eigene Übung " + id);
        fields.put("nameEn", "Own exercise " + id);
        fields.put("category", "pull");
        fields.put("movementPattern", "horizontal_pull");
        fields.put("equipment", "cable");
        fields.put("muscleGroups", List.of("upper_back"));
        fields.put("defaultTrackingType", "reps_weight");
        fields.put("trackingTypes", List.of("reps_weight"));
        fields.put("unilateral", false);
        Map<String, Object> op = exerciseOp(id, "CREATE");
        op.put("patch", fields);
        JsonNode result = push(user, op);
        assertThat(result.get("status").asString()).as(result.toString()).isEqualTo("APPLIED");
        return id;
    }

    private static Map<String, Object> exerciseOp(UUID id, String type) {
        return op("exercise", id, type, null);
    }

    private static Map<String, Object> planOp(UUID id, String type, Map<String, Object> patch) {
        return op("plan", id, type, patch);
    }

    private static Map<String, Object> op(String entity, UUID id, String type, Map<String, Object> patch) {
        Map<String, Object> op = new LinkedHashMap<>();
        op.put("idempotencyKey", UUID.randomUUID());
        op.put("entity", entity);
        op.put("id", id);
        op.put("op", type);
        if (patch != null) {
            op.put("patch", patch);
        }
        op.put("clientTs", Instant.now());
        return op;
    }

    private static Map<String, Object> activeWorkout(Instant start, UUID planId, Map<String, Object> state) {
        Map<String, Object> patch = new LinkedHashMap<>();
        patch.put("startedAt", start.toString());
        patch.put("planId", planId == null ? null : planId.toString());
        patch.put("planName", planId == null ? null : "Alles");
        patch.put("state", state);
        patch.put("deviceId", "phone");
        patch.put("withoutGym", true);
        return patch;
    }

    @SafeVarargs
    private static Map<String, Object> activeState(String exerciseId, Map<String, Object>... sets) {
        Map<String, Object> exercise = new LinkedHashMap<>();
        exercise.put("id", exerciseId);
        exercise.put("exerciseId", BENCH.toString());
        exercise.put("exerciseName", "Bankdrücken");
        exercise.put("trackingType", "reps_weight");
        exercise.put("targets", List.of());
        exercise.put("loggedSets", List.of(sets));
        Map<String, Object> state = new LinkedHashMap<>();
        state.put("exercises", List.of(exercise));
        state.put("currentIndex", 0);
        return state;
    }

    private static Map<String, Object> loggedSet(String id, Instant completedAt) {
        return Map.of("id", id, "reps", 8, "weightKg", 60, "setType", "normal", "inputMethod", "tap", "completedAt", completedAt.toString());
    }

    private static Map<String, Object> session(Instant start, UUID planId, String planName, List<Map<String, Object>> exercises) {
        Map<String, Object> patch = new LinkedHashMap<>();
        patch.put("planId", planId == null ? null : planId.toString());
        patch.put("planName", planName);
        patch.put("startedAt", start.toString());
        patch.put("endedAt", start.plusSeconds(2700).toString());
        patch.put("exercises", exercises);
        return patch;
    }

    @SafeVarargs
    private static Map<String, Object> exercise(UUID exerciseId, String name, String trackingType, Map<String, Object>... sets) {
        Map<String, Object> exercise = new LinkedHashMap<>();
        exercise.put("id", UUID.randomUUID().toString());
        exercise.put("exerciseId", exerciseId.toString());
        exercise.put("exerciseName", name);
        exercise.put("trackingType", trackingType);
        exercise.put("sets", List.of(sets));
        return exercise;
    }

    private static Map<String, Object> set(Map<String, Object> fields) {
        Map<String, Object> set = new LinkedHashMap<>(fields);
        set.put("id", UUID.randomUUID().toString());
        return set;
    }

    private static Map<String, Object> with(Map<String, Object> fields, String field, Object value) {
        Map<String, Object> copy = new LinkedHashMap<>(fields);
        copy.put(field, value);
        return copy;
    }

    private JsonNode push(TestUser user, Map<String, Object> operation) throws Exception {
        String body = mockMvc
            .perform(
                post("/api/sync/push")
                    .with(user.login())
                    .with(csrf())
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(json.writeValueAsString(Map.of("operations", List.of(operation))))
            )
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
