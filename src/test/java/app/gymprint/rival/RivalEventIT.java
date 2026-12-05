package app.gymprint.rival;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.account.service.UserProfileService;
import app.gymprint.exercise.domain.Exercise;
import app.gymprint.notification.FakePushService;
import app.gymprint.notification.service.WebPushTestDecryption;
import app.gymprint.rival.repository.RivalConnectionStore;
import app.gymprint.rival.repository.RivalEventStore.DeliveryStatus;
import app.gymprint.rival.service.RivalAccessPolicy;
import app.gymprint.rival.service.RivalDispatcher;
import app.gymprint.rival.service.RivalEventService;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import app.gymprint.workout.event.WorkoutStarted;
import java.io.ByteArrayOutputStream;
import java.math.BigInteger;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.interfaces.ECPrivateKey;
import java.security.interfaces.ECPublicKey;
import java.security.spec.ECGenParameterSpec;
import java.time.Instant;
import java.time.LocalTime;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.Base64;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import org.awaitility.Awaitility;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.support.TransactionTemplate;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Akzeptanzkriterien aus #118 (TNFA-15): Start und Bestleistungen erreichen verbundene Kontrahenten genau einmal per
 * Push mit simuliertem Push-Dienst; Idempotenz, Nachmeldung beider Fenster, Ruhezeit, Stummschaltung, „Details
 * verbergen“, Modus aus bei Absender und Empfänger, Sammelfenster mit Rückgängig, Höchstzahl drei, FR-33 (zwei frühere
 * Trainings, plausibel), Importe ohne Mitteilung, Zugriff Dritter und Löschen beim Widerruf.
 */
@ExtendWith(OutputCaptureExtension.class)
class RivalEventIT extends AbstractRepositoryIT {

    private static final UUID BENCH = Exercise.libraryId("ex-bench-press");
    private static FakePushService pushService;

    @Autowired
    private JsonMapper json;

    @Autowired
    private JdbcTemplate jdbc;

    @Autowired
    private RivalAccessPolicy access;

    @Autowired
    private RivalDispatcher dispatcher;

    @Autowired
    private RivalEventService rivalEvents;

    @Autowired
    private UserProfileService accounts;

    @Autowired
    private TransactionTemplate transactions;

    @BeforeAll
    static void startPushService() throws Exception {
        pushService = new FakePushService();
    }

    @AfterAll
    static void stopPushService() {
        pushService.close();
    }

    @Test
    void aStartReachesConnectedRivalsOnceWithTheirSettings(CapturedOutput output) throws Exception {
        TestUser alex = rival("Alex");
        TestUser sam = rival("Sam");
        TestUser kim = rival("Kim");
        TestUser lee = rival("Lee");
        TestUser pat = rival("Pat");
        TestUser hidden = rival("Hidden");
        TestUser third = rival("Third");
        Device samPhone = register(sam);
        Device kimPhone = register(kim);
        Device leePhone = register(lee);
        Device patPhone = register(pat);
        Device hiddenPhone = register(hidden);
        Device thirdPhone = register(third);
        for (TestUser other : List.of(sam, kim, lee, pat, hidden)) {
            connect(alex, other);
        }
        // Kim hat gerade Ruhezeit, Lee hat Alex stummgeschaltet, Pat hat pausiert, Hidden verbirgt Details
        LocalTime now = LocalTime.now(zone(kim.ownerId()));
        jdbc.update("update rival_profile set quiet_from = ?, quiet_to = ? where id = ?", hhmm(now.minusHours(1)), hhmm(now.plusHours(1)), kim.ownerId());
        mute(lee, alex);
        jdbc.update("update rival_profile set active = false where id = ?", pat.ownerId());
        jdbc.update("update rival_profile set hide_details = true where id = ?", hidden.ownerId());

        UUID workout = UUID.randomUUID();
        Map<String, Object> create = activeWorkout(Instant.now().minusSeconds(5), "Tag B Pull", state(exercise(), exercise()));
        Map<String, Object> operation = op("active-workout", workout, "CREATE", create);
        assertThat(push(alex, operation).get("status").asString()).isEqualTo("APPLIED");

        // Innerhalb weniger Sekunden, ohne auf den Lauf zu warten (TNFA-15)
        Awaitility.await().atMost(5, TimeUnit.SECONDS).until(() -> pushService.receivedFor(samPhone.name()).size() == 1 && pushService.receivedFor(hiddenPhone.name()).size() == 1);
        FakePushService.Received received = pushService.receivedFor(samPhone.name()).getFirst();
        assertThat(received.header("Urgency")).isEqualTo("high");
        assertThat(received.header("TTL")).isEqualTo("900");
        JsonNode payload = json.readTree(samPhone.decrypt(received.body()));
        assertThat(payload.get("kind").asString()).isEqualTo("rival-started");
        assertThat(payload.get("title").asString()).isEqualTo("Alex");
        assertThat(payload.get("body").asString()).isEqualTo("hat ein Training gestartet: Tag B Pull · 2 Übungen");
        assertThat(payload.get("url").asString()).startsWith("/rivals?event=");
        assertThat(payload.get("tag").asString()).isEqualTo("gp-rival-" + alex.ownerId());
        JsonNode masked = json.readTree(hiddenPhone.decrypt(pushService.receivedFor(hiddenPhone.name()).getFirst().body()));
        assertThat(masked.get("title").asString()).isEqualTo("Gymprint");
        assertThat(masked.get("body").asString()).isEqualTo("Neues von einem Kontrahenten");

        UUID event = startEvent(alex);
        Awaitility.await().atMost(5, TimeUnit.SECONDS).until(() -> dispatcher.deliveryStatus(event, sam.ownerId()).orElseThrow() == DeliveryStatus.SENT);
        assertThat(dispatcher.deliveryStatus(event, kim.ownerId())).contains(DeliveryStatus.QUIET);
        assertThat(dispatcher.deliveryStatus(event, lee.ownerId())).contains(DeliveryStatus.MUTED);
        assertThat(dispatcher.deliveryStatus(event, pat.ownerId())).as("ausgeschaltet: nichts, auch nicht im Verlauf").isEmpty();
        assertThat(dispatcher.deliveryStatus(event, third.ownerId())).isEmpty();

        // Wiederholtes Anlegen (verlorene Quittung), Fortsetzen auf einem anderen Gerät, doppelte Zustellung des Ereignisses
        push(alex, operation);
        push(alex, op("active-workout", workout, "UPDATE", Map.of("deviceId", "tablet")));
        rivalEvents.onStarted(new WorkoutStarted(alex.ownerId(), workout, null, "Tag B Pull", 2, Instant.now()));
        dispatcher.dispatch();
        assertThat(jdbc.queryForObject("select count(*) from rival_event where owner_id = ?", Long.class, alex.ownerId())).isOne();
        Thread.sleep(300);
        assertThat(pushService.receivedFor(samPhone.name())).hasSize(1);
        assertThat(pushService.receivedFor(kimPhone.name())).as("Ruhezeit").isEmpty();
        assertThat(pushService.receivedFor(leePhone.name())).as("stumm").isEmpty();
        assertThat(pushService.receivedFor(patPhone.name())).as("pausiert").isEmpty();
        assertThat(pushService.receivedFor(thirdPhone.name())).as("ohne Verbindung").isEmpty();

        // Verlauf: Kim (Ruhezeit) und Lee (stumm) sehen den Eintrag, Pat und Dritte nicht
        assertThat(feed(sam)).singleElement().satisfies(entry -> {
            assertThat(entry.get("sender").asString()).isEqualTo("Alex");
            assertThat(entry.get("kind").asString()).isEqualTo("started");
            assertThat(entry.get("text").asString()).isEqualTo("hat ein Training gestartet: Tag B Pull · 2 Übungen");
        });
        assertThat(feed(kim)).hasSize(1);
        assertThat(feed(lee)).hasSize(1);
        assertThat(feed(third)).isEmpty();
        assertThat(feed(alex)).as("eigene stehen nur als eigene im Verlauf").isEmpty();
        mockMvc.perform(get("/api/rivals/history").with(newUser().login())).andExpect(status().isForbidden());

        // Nie Inhalte in Logs (TNFA-05)
        assertThat(output.getAll()).doesNotContain("Tag B Pull");
    }

    @Test
    void lateStartsAndPausedSendersOnlyReachTheHistoryOrNothing() throws Exception {
        TestUser alex = rival("Alex");
        TestUser sam = rival("Sam");
        Device samPhone = register(sam);
        connect(alex, sam);

        // Offline gestartet, 20 Minuten später übertragen: nur im Verlauf („hat um 18:05 trainiert“)
        Instant started = Instant.now().minus(20, ChronoUnit.MINUTES).truncatedTo(ChronoUnit.MINUTES);
        push(alex, op("active-workout", UUID.randomUUID(), "CREATE", activeWorkout(started, null, state(exercise()))));
        UUID event = startEvent(alex);
        dispatcher.dispatch();
        assertThat(dispatcher.deliveryStatus(event, sam.ownerId())).contains(DeliveryStatus.OVERVIEW);
        assertThat(pushService.receivedFor(samPhone.name())).isEmpty();
        String time = java.time.format.DateTimeFormatter.ofPattern("HH:mm").format(started.atZone(zone(sam.ownerId())));
        assertThat(feed(sam)).singleElement().satisfies(entry -> assertThat(entry.get("text").asString()).isEqualTo("hat um " + time + " trainiert"));

        // Absender pausiert: Es entsteht nichts
        TestUser paused = rival("Paused");
        connect(paused, sam);
        jdbc.update("update rival_profile set active = false where id = ?", paused.ownerId());
        push(paused, op("active-workout", UUID.randomUUID(), "CREATE", activeWorkout(Instant.now(), null, state(exercise()))));
        assertThat(jdbc.queryForObject("select count(*) from rival_event where owner_id = ?", Long.class, paused.ownerId())).isZero();
    }

    @Test
    void recordsAreCollectedUndoneAndLimitedToThreePushes() throws Exception {
        TestUser alex = rival("Alex");
        TestUser sam = rival("Sam");
        Device samPhone = register(sam);
        connect(alex, sam);
        history(alex, 2);

        UUID workout = UUID.randomUUID();
        String exerciseId = UUID.randomUUID().toString();
        Instant start = Instant.now().minusSeconds(120);
        push(alex, op("active-workout", workout, "CREATE", activeWorkout(start, null, state(exercise(exerciseId)))));
        Awaitility.await().atMost(5, TimeUnit.SECONDS).until(() -> pushService.receivedFor(samPhone.name()).size() == 1);

        // Ein Satz über dem bisherigen Bestwert: gesammelt, noch nicht gesendet
        Map<String, Object> first = loggedSet(105, 5);
        update(alex, workout, state(exercise(exerciseId, first)));
        assertThat(collecting(alex)).isOne();
        dispatcher.dispatch();
        assertThat(pushService.receivedFor(samPhone.name())).as("erst nach dem Sammelfenster").hasSize(1);

        // Rückgängig im Sammelfenster: Die Mitteilung entfällt (FA-RIVAL-11)
        update(alex, workout, with(state(exercise(exerciseId)), "removedSetIds", List.of(first.get("id"))));
        assertThat(collecting(alex)).isZero();

        // Zwei Bestleistungen derselben Übung (Gewicht und Maximum) werden eine Mitteilung
        Map<String, Object> second = loggedSet(107.5, 5);
        update(alex, workout, state(exercise(exerciseId, second)));
        expire(alex);
        dispatcher.dispatch();
        Awaitility.await().atMost(5, TimeUnit.SECONDS).until(() -> pushService.receivedFor(samPhone.name()).size() == 2);
        JsonNode payload = json.readTree(samPhone.decrypt(pushService.receivedFor(samPhone.name()).get(1).body()));
        assertThat(payload.get("kind").asString()).isEqualTo("rival-record");
        assertThat(payload.get("body").asString()).isEqualTo("2 neue Bestleistungen: Bankdrücken LH, 107,5 kg × 5 · Bankdrücken LH, geschätztes Maximum 125,4 kg");

        // Weitere Bestleistungen im selben Training: höchstens drei Pushes, danach nur im Verlauf
        List<Map<String, Object>> sets = new ArrayList<>(List.of(second));
        for (double weight : new double[] { 110, 112.5, 115 }) {
            sets.add(loggedSet(weight, 5));
            update(alex, workout, state(exercise(exerciseId, sets.toArray(Map[]::new))));
            expire(alex);
            dispatcher.dispatch();
        }
        Awaitility.await().atMost(5, TimeUnit.SECONDS).until(() -> pushService.receivedFor(samPhone.name()).size() == 4);
        Thread.sleep(300);
        assertThat(pushService.receivedFor(samPhone.name())).as("Start und drei Bestleistungen").hasSize(4);
        assertThat(jdbc.queryForList("select d.status from rival_delivery d join rival_event e on e.id = d.event_id where e.owner_id = ? and e.kind = 'record' order by e.published_at", String.class, alex.ownerId())).containsExactly(
            "sent",
            "sent",
            "sent",
            "overview"
        );
        assertThat(feed(sam)).hasSize(5);

        // Der Abschluss mit denselben Sätzen meldet nichts erneut; das Ende geht nie hinaus
        push(alex, op("workout-session", UUID.randomUUID(), "CREATE", with(session(start, List.of(sessionExercise(sets))), "activeWorkoutId", workout.toString())));
        assertThat(collecting(alex)).isZero();
        assertThat(jdbc.queryForObject("select count(*) from rival_event where owner_id = ?", Long.class, alex.ownerId())).isEqualTo(5);
        assertThat(jdbc.queryForList("select data from rival_event where owner_id = ?", String.class, alex.ownerId())).noneMatch(data -> data.contains("ended") || data.contains("duration"));
    }

    @Test
    void aNewRecordGetsItsFullCollectWindowAndOldSetsWithoutTimeStayInTheHistory() throws Exception {
        TestUser alex = rival("Alex");
        TestUser sam = rival("Sam");
        Device samPhone = register(sam);
        connect(alex, sam);
        history(alex, 2);

        UUID workout = UUID.randomUUID();
        String exerciseId = UUID.randomUUID().toString();
        push(alex, op("active-workout", workout, "CREATE", activeWorkout(Instant.now().minusSeconds(120), null, state(exercise(exerciseId)))));
        Map<String, Object> first = loggedSet(105, 5);
        update(alex, workout, state(exercise(exerciseId, first)));
        // Fast am Ende des Fensters kommt eine zweite Bestleistung: Sie bekommt wieder 60 Sekunden für ein Rückgängig
        jdbc.update("update rival_event set due_at = now() + interval '2 seconds' where owner_id = ? and status = 'collecting'", alex.ownerId());
        update(alex, workout, state(exercise(exerciseId, first, loggedSet(110, 5))));
        assertThat(jdbc.queryForObject("select due_at > now() + interval '50 seconds' from rival_event where owner_id = ? and status = 'collecting'", Boolean.class, alex.ownerId())).isTrue();
        // Derselbe Stand noch einmal (z. B. anderes Feld geändert) verlängert nichts
        jdbc.update("update rival_event set due_at = now() + interval '2 seconds' where owner_id = ? and status = 'collecting'", alex.ownerId());
        update(alex, workout, with(state(exercise(exerciseId, first, loggedSet(110, 5))), "currentIndex", 0));
        assertThat(jdbc.queryForObject("select due_at < now() + interval '10 seconds' from rival_event where owner_id = ? and status = 'collecting'", Boolean.class, alex.ownerId())).isTrue();
        push(alex, op("active-workout", workout, "DELETE", null));
        assertThat(collecting(alex)).isZero();

        // Offline trainiert vor zwei Tagen, Sätze ohne Zeitpunkt: zählt das Ende der Einheit, nicht der Eingang
        Instant earlier = Instant.now().minus(2, ChronoUnit.DAYS);
        Map<String, Object> untimed = loggedSet(112.5, 5);
        untimed.remove("completedAt");
        push(alex, op("workout-session", UUID.randomUUID(), "CREATE", session(earlier, List.of(sessionExercise(List.of(untimed))))));
        expire(alex);
        dispatcher.dispatch();
        UUID late = jdbc.queryForObject("select id from rival_event where owner_id = ? and kind = 'record'", UUID.class, alex.ownerId());
        assertThat(dispatcher.deliveryStatus(late, sam.ownerId())).contains(DeliveryStatus.OVERVIEW);
        Awaitility.await().atMost(5, TimeUnit.SECONDS).until(() -> pushService.receivedFor(samPhone.name()).size() == 1);
        Thread.sleep(300);
        assertThat(pushService.receivedFor(samPhone.name())).as("nur der Start").hasSize(1);
    }

    @Test
    void onlyRecordsAfterFr33AndNotForImportsOrValuesTheSenderKeeps() throws Exception {
        TestUser alex = rival("Alex");
        TestUser sam = rival("Sam");
        register(sam);
        connect(alex, sam);

        // Erst ein früheres Training mit der Übung: keine Mitteilung
        history(alex, 1);
        UUID workout = UUID.randomUUID();
        String exerciseId = UUID.randomUUID().toString();
        push(alex, op("active-workout", workout, "CREATE", activeWorkout(Instant.now().minusSeconds(600), null, state(exercise(exerciseId)))));
        update(alex, workout, state(exercise(exerciseId, loggedSet(110, 5))));
        assertThat(collecting(alex)).isZero();
        push(alex, op("active-workout", workout, "DELETE", null));

        // Zwei frühere Trainings, aber 800 statt 80 kg: nicht plausibel
        history(alex, 1);
        UUID next = UUID.randomUUID();
        push(alex, op("active-workout", next, "CREATE", activeWorkout(Instant.now().minusSeconds(600), null, state(exercise(exerciseId)))));
        Map<String, Object> implausible = loggedSet(800, 5);
        update(alex, next, state(exercise(exerciseId, implausible)));
        assertThat(collecting(alex)).isZero();

        // Verworfenes Training: auch eine gesammelte Bestleistung entfällt
        update(alex, next, with(state(exercise(exerciseId, loggedSet(110, 5))), "removedSetIds", List.of(implausible.get("id"))));
        assertThat(collecting(alex)).isOne();
        push(alex, op("active-workout", next, "DELETE", null));
        assertThat(collecting(alex)).isZero();

        // Ganz ohne Verbindung trainiert: Bestleistungen kommen mit dem Abschluss, bis 24 Stunden nach dem Satz per Push
        jdbc.update("update rival_profile set share_values = false where id = ?", alex.ownerId());
        Instant yesterday = Instant.now().minus(23, ChronoUnit.HOURS);
        push(alex, op("workout-session", UUID.randomUUID(), "CREATE", session(yesterday, List.of(sessionExercise(List.of(with(loggedSet(112.5, 5), "completedAt", yesterday.plusSeconds(60).toString())))))));
        expire(alex);
        dispatcher.dispatch();
        UUID offline = jdbc.queryForObject("select id from rival_event where owner_id = ? and kind = 'record'", UUID.class, alex.ownerId());
        Awaitility.await().atMost(5, TimeUnit.SECONDS).until(() -> dispatcher.deliveryStatus(offline, sam.ownerId()).orElseThrow() == DeliveryStatus.SENT);
        assertThat(jdbc.queryForList("select value from rival_event_record where event_id = ?", Object.class, offline)).as("Werte nicht geteilt").containsOnlyNulls();
        assertThat(feed(sam).stream().filter(entry -> entry.get("kind").asString().equals("record")))
            .singleElement()
            .satisfies(entry -> assertThat(entry.get("text").asString()).isEqualTo("2 neue Bestleistungen: Bankdrücken LH, schwerstes Gewicht · Bankdrücken LH, geschätztes Maximum"));

        // Nach mehr als 24 Stunden nur im Verlauf
        Instant older = Instant.now().minus(30, ChronoUnit.HOURS);
        push(alex, op("workout-session", UUID.randomUUID(), "CREATE", session(older, List.of(sessionExercise(List.of(with(loggedSet(120, 5), "completedAt", older.plusSeconds(60).toString())))))));
        expire(alex);
        dispatcher.dispatch();
        UUID late = jdbc.queryForObject("select id from rival_event where owner_id = ? and kind = 'record' and id <> ?", UUID.class, alex.ownerId(), offline);
        assertThat(dispatcher.deliveryStatus(late, sam.ownerId())).contains(DeliveryStatus.OVERVIEW);
    }

    @Test
    void parallelRunsSendEachDeliveryOnceAndRevokingDeletesEverything() throws Exception {
        TestUser alex = rival("Alex");
        List<TestUser> rivals = new ArrayList<>();
        List<Device> phones = new ArrayList<>();
        for (int i = 0; i < 6; i++) {
            TestUser other = rival("R" + i);
            rivals.add(other);
            phones.add(register(other));
            connect(alex, other);
        }
        UUID workout = UUID.randomUUID();
        transactions.executeWithoutResult(status -> rivalEvents.onStarted(new WorkoutStarted(alex.ownerId(), workout, null, null, 3, Instant.now())));
        Awaitility.await().atMost(5, TimeUnit.SECONDS).until(() -> phones.stream().allMatch(phone -> pushService.receivedFor(phone.name()).size() == 1));

        // Wie nach einem Neustart: offene Zustellungen einer zweiten Mitteilung, zwei Läufe senden gleichzeitig
        UUID second = UUID.randomUUID();
        jdbc.update(
            "insert into rival_event (id, owner_id, kind, workout_id, occurred_at, data, status, published_at, created_at) values (?, ?, 'started', ?, now(), '{\"exerciseCount\":3}', 'published', now(), now())",
            second,
            alex.ownerId(),
            UUID.randomUUID()
        );
        for (TestUser other : rivals) {
            jdbc.update("insert into rival_delivery (id, event_id, recipient_id, status, created_at) values (?, ?, ?, 'pending', now())", UUID.randomUUID(), second, other.ownerId());
        }
        CompletableFuture<Integer> one = CompletableFuture.supplyAsync(() -> dispatcher.sendPending(null));
        CompletableFuture<Integer> two = CompletableFuture.supplyAsync(() -> dispatcher.sendPending(null));
        assertThat(one.join() + two.join()).isGreaterThanOrEqualTo(rivals.size());
        Awaitility.await().atMost(5, TimeUnit.SECONDS).until(() -> phones.stream().allMatch(phone -> pushService.receivedFor(phone.name()).size() == 2));
        Thread.sleep(300);
        assertThat(phones).allSatisfy(phone -> assertThat(pushService.receivedFor(phone.name())).hasSize(2));
        assertThat(feed(rivals.getFirst())).hasSize(2).allSatisfy(entry -> assertThat(entry.get("text").asString()).isEqualTo("hat ein Training gestartet: 3 Übungen"));

        // Widerruf (E-71): eigene Mitteilungen verschwinden auch bei den Kontrahenten
        mockMvc.perform(post("/api/rivals/consent/revoke").with(alex.login()).with(csrf())).andExpect(status().isNoContent());
        assertThat(jdbc.queryForObject("select count(*) from rival_event where owner_id = ?", Long.class, alex.ownerId())).isZero();
        assertThat(feed(rivals.getFirst())).isEmpty();
        assertThat(access.isActive(alex.ownerId())).isFalse();
    }

    // --- Hilfen ---

    private TestUser rival(String name) throws Exception {
        TestUser user = newUser();
        jdbc.update("update user_profile set display_name = ? where id = ?", name, user.ownerId());
        mockMvc
            .perform(
                post("/api/rivals/consent")
                    .with(user.login())
                    .with(csrf())
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(json.writeValueAsString(Map.of("version", access.consentVersion(), "shareValues", true)))
            )
            .andExpect(status().isOk());
        return user;
    }

    private void connect(TestUser first, TestUser second) {
        UUID[] pair = RivalConnectionStore.order(first.ownerId(), second.ownerId());
        jdbc.update(
            "insert into rival_connection (id, person_a, person_b, status, connected_at, created_at, updated_at) values (?, ?, ?, 'confirmed', now(), now(), now())",
            UUID.randomUUID(),
            pair[0],
            pair[1]
        );
    }

    private void mute(TestUser person, TestUser other) {
        UUID[] pair = RivalConnectionStore.order(person.ownerId(), other.ownerId());
        String column = pair[0].equals(person.ownerId()) ? "muted_by_a" : "muted_by_b";
        jdbc.update("update rival_connection set " + column + " = true where person_a = ? and person_b = ?", pair[0], pair[1]);
    }

    private UUID startEvent(TestUser user) {
        return jdbc.queryForObject("select id from rival_event where owner_id = ? and kind = 'started'", UUID.class, user.ownerId());
    }

    private long collecting(TestUser user) {
        return jdbc.queryForObject("select count(*) from rival_event where owner_id = ? and status = 'collecting'", Long.class, user.ownerId());
    }

    /** Sammelfenster vorbei, ohne zu warten. */
    private void expire(TestUser user) {
        jdbc.update("update rival_event set due_at = now() - interval '1 second' where owner_id = ? and status = 'collecting'", user.ownerId());
    }

    private java.time.ZoneId zone(UUID person) {
        java.time.ZoneId zone = accounts.timeZone(person);
        return zone == null ? app.gymprint.rival.service.RivalTexts.DEFAULT_ZONE : zone;
    }

    /** Frühere Trainings mit Bankdrücken 100 kg × 5. */
    private void history(TestUser user, int sessions) throws Exception {
        for (int i = 0; i < sessions; i++) {
            Instant start = Instant.now().minus(3 + i, ChronoUnit.DAYS).minusSeconds(jdbc.queryForObject("select count(*) from workout_session where owner_id = ?", Long.class, user.ownerId()) * 3600);
            assertThat(push(user, op("workout-session", UUID.randomUUID(), "CREATE", session(start, List.of(sessionExercise(List.of(loggedSet(100, 5))))))).get("status").asString()).isEqualTo(
                "APPLIED"
            );
        }
    }

    /** Mitteilungen der Kontrahenten im Verlauf (#120, ohne eigene). */
    private List<JsonNode> feed(TestUser user) throws Exception {
        String body = mockMvc.perform(get("/api/rivals/history").with(user.login())).andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        List<JsonNode> result = new ArrayList<>();
        json.readTree(body).get("entries").forEach(entry -> {
            if (!entry.get("own").asBoolean()) {
                result.add(entry);
            }
        });
        return result;
    }

    private void update(TestUser user, UUID workout, Map<String, Object> state) throws Exception {
        Map<String, Object> operation = op("active-workout", workout, "UPDATE", Map.of("state", state));
        assertThat(push(user, operation).get("status").asString()).isEqualTo("APPLIED");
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

    private static Map<String, Object> activeWorkout(Instant start, String planName, Map<String, Object> state) {
        Map<String, Object> patch = new LinkedHashMap<>();
        patch.put("startedAt", start.toString());
        patch.put("planName", planName);
        patch.put("state", state);
        patch.put("deviceId", "phone");
        patch.put("withoutGym", true);
        return patch;
    }

    private static Map<String, Object> state(Map<String, Object>... exercises) {
        Map<String, Object> state = new LinkedHashMap<>();
        state.put("exercises", List.of(exercises));
        state.put("currentIndex", 0);
        return state;
    }

    private static Map<String, Object> exercise() {
        return exercise(UUID.randomUUID().toString());
    }

    @SafeVarargs
    private static Map<String, Object> exercise(String id, Map<String, Object>... sets) {
        Map<String, Object> exercise = new LinkedHashMap<>();
        exercise.put("id", id);
        exercise.put("exerciseId", BENCH.toString());
        exercise.put("exerciseName", "Bankdrücken");
        exercise.put("trackingType", "reps_weight");
        exercise.put("targets", List.of());
        exercise.put("loggedSets", List.of(sets));
        return exercise;
    }

    private static Map<String, Object> loggedSet(double weightKg, int reps) {
        Map<String, Object> set = new LinkedHashMap<>();
        set.put("id", UUID.randomUUID().toString());
        set.put("weightKg", weightKg);
        set.put("reps", reps);
        set.put("setType", "normal");
        set.put("inputMethod", "tap");
        set.put("completedAt", Instant.now().toString());
        return set;
    }

    private static Map<String, Object> session(Instant start, List<Map<String, Object>> exercises) {
        Map<String, Object> patch = new LinkedHashMap<>();
        patch.put("startedAt", start.toString());
        patch.put("endedAt", start.plusSeconds(2700).toString());
        patch.put("exercises", exercises);
        return patch;
    }

    private static Map<String, Object> sessionExercise(List<Map<String, Object>> sets) {
        Map<String, Object> exercise = new LinkedHashMap<>();
        exercise.put("id", UUID.randomUUID().toString());
        exercise.put("exerciseId", BENCH.toString());
        exercise.put("exerciseName", "Bankdrücken");
        exercise.put("trackingType", "reps_weight");
        exercise.put("sets", sets);
        return exercise;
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
        JsonNode result = json.readTree(body).get("results").get(0);
        assertThat(result.get("status").asString()).as(result.toString()).isIn("APPLIED", "MERGED");
        return result;
    }

    private static String hhmm(LocalTime time) {
        return String.format("%02d:%02d", time.getHour(), time.getMinute());
    }

    private Device register(TestUser user) throws Exception {
        Device device = Device.create();
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("endpoint", pushService.endpoint(device.name()));
        body.put("keys", Map.of("p256dh", device.p256dh(), "auth", b64(device.auth())));
        body.put("language", "de");
        mockMvc
            .perform(post("/api/push/subscriptions").with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(body)))
            .andExpect(status().isOk());
        return device;
    }

    /** Ein Browser mit Schlüsselpaar und Geheimnis wie bei {@code PushManager.subscribe}. */
    private record Device(String name, KeyPair keys, byte[] auth) {
        static Device create() throws Exception {
            KeyPairGenerator generator = KeyPairGenerator.getInstance("EC");
            generator.initialize(new ECGenParameterSpec("secp256r1"));
            byte[] auth = new byte[16];
            new java.security.SecureRandom().nextBytes(auth);
            return new Device("k" + UUID.randomUUID(), generator.generateKeyPair(), auth);
        }

        String p256dh() {
            ECPublicKey key = (ECPublicKey) keys.getPublic();
            ByteArrayOutputStream raw = new ByteArrayOutputStream();
            raw.write(4);
            raw.writeBytes(fixed(key.getW().getAffineX()));
            raw.writeBytes(fixed(key.getW().getAffineY()));
            return b64(raw.toByteArray());
        }

        byte[] decrypt(byte[] body) throws Exception {
            return WebPushTestDecryption.decrypt(body, (ECPrivateKey) keys.getPrivate(), Base64.getUrlDecoder().decode(p256dh()), auth);
        }
    }

    private static byte[] fixed(BigInteger value) {
        byte[] bytes = value.toByteArray();
        byte[] out = new byte[32];
        int length = Math.min(bytes.length, 32);
        System.arraycopy(bytes, bytes.length - length, out, 32 - length, length);
        return out;
    }

    private static String b64(byte[] bytes) {
        return Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);
    }
}
