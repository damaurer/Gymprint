package app.gymprint.notification;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.account.data.UserDataRegistry;
import app.gymprint.exercise.domain.Exercise;
import app.gymprint.notification.service.PushDispatcher;
import app.gymprint.notification.service.PushMessage;
import app.gymprint.notification.service.PushOccasion;
import app.gymprint.notification.service.ReminderService;
import app.gymprint.notification.service.WebPushTestDecryption;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import java.io.ByteArrayOutputStream;
import java.math.BigInteger;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.interfaces.ECPrivateKey;
import java.security.interfaces.ECPublicKey;
import java.security.spec.ECGenParameterSpec;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.util.Base64;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Akzeptanzkriterien aus #92 auf dem Server mit festen Zeitpunkten und simuliertem Push-Dienst: 18:00 in
 * {@code Europe/Berlin} kommt im Winter um 17:00 UTC und im Sommer um 16:00 UTC genau einmal, auch bei zwei
 * gleichzeitigen Läufen; Wochentage, Zeitzonenwechsel, Nachholfenster und abgeschaltete Anlässe.
 */
@ExtendWith(OutputCaptureExtension.class)
class ReminderIT extends AbstractRepositoryIT {

    private static final int ALL_DAYS = 0b1111111;
    private static FakePushService pushService;

    @Autowired
    private JsonMapper json;

    @Autowired
    private ReminderService reminders;

    @Autowired
    private PushDispatcher dispatcher;

    @Autowired
    private UserDataRegistry registry;

    @Autowired
    private JdbcTemplate jdbc;

    @BeforeAll
    static void startPushService() throws Exception {
        pushService = new FakePushService();
    }

    @AfterAll
    static void stopPushService() {
        pushService.close();
    }

    @Test
    void sixPmInBerlinArrivesExactlyOnceAtFiveUtcInWinterAndFourUtcInSummer(CapturedOutput output) throws Exception {
        TestUser user = newUser();
        Device phone = Device.create();
        register(user, phone);
        timeZone(user, "Europe/Berlin");
        settings(user, Map.of("reminderEnabled", true, "reminderTime", "18:00", "reminderDays", ALL_DAYS));

        reminders.reschedule(user.ownerId(), Instant.parse("2027-01-12T12:00:00Z"));
        assertThat(reminders.next(user.ownerId())).isEqualTo("2027-01-12T17:00:00Z");
        run(Instant.parse("2027-01-12T16:59:59Z"));
        assertThat(pushService.receivedFor(phone.name())).isEmpty();
        run(Instant.parse("2027-01-12T17:00:00Z"));
        run(Instant.parse("2027-01-12T17:01:00Z"));
        assertThat(pushService.receivedFor(phone.name())).hasSize(1);
        assertThat(reminders.next(user.ownerId())).as("nach dem Versand der nächste Tag").isEqualTo("2027-01-13T17:00:00Z");

        // Inhalt: „Zeit fürs Training“, Antippen öffnet das Dashboard mit dem Schnellstart
        JsonNode payload = json.readTree(phone.decrypt(pushService.receivedFor(phone.name()).getFirst().body()));
        assertThat(payload.get("kind").asString()).isEqualTo("reminder");
        assertThat(payload.get("title").asString()).isEqualTo("Zeit fürs Training");
        assertThat(payload.get("url").asString()).isEqualTo("/?start=quick");
        assertThat(pushService.receivedFor(phone.name()).getFirst().header("Topic")).isEqualTo("reminder");
        assertThat(dispatch(user, "2027-01-12T17:00:00Z")).isEqualTo("sent");

        reminders.reschedule(user.ownerId(), Instant.parse("2027-07-13T12:00:00Z"));
        assertThat(reminders.next(user.ownerId())).isEqualTo("2027-07-13T16:00:00Z");
        run(Instant.parse("2027-07-13T16:00:20Z"));
        run(Instant.parse("2027-07-13T16:01:00Z"));
        assertThat(pushService.receivedFor(phone.name())).hasSize(2);
        assertThat(output.getAll()).as("keine Inhalte in Logs").doesNotContain("Zeit fürs Training", phone.name());
    }

    @Test
    void twoInstancesRunningAtTheSameMomentSendOnlyOnce() throws Exception {
        TestUser user = newUser();
        Device phone = Device.create();
        register(user, phone);
        timeZone(user, "Europe/Berlin");
        settings(user, Map.of("reminderEnabled", true, "reminderDays", ALL_DAYS));
        reminders.reschedule(user.ownerId(), Instant.parse("2027-02-02T12:00:00Z"));

        Instant now = Instant.parse("2027-02-02T17:00:00Z");
        CountDownLatch start = new CountDownLatch(1);
        List<CompletableFuture<Integer>> runs = List.of(1, 2)
            .stream()
            .map(instance ->
                CompletableFuture.supplyAsync(() -> {
                    try {
                        start.await();
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                    }
                    return reminders.dispatchDue(now).join();
                })
            )
            .toList();
        start.countDown();
        CompletableFuture.allOf(runs.toArray(CompletableFuture[]::new)).get(30, TimeUnit.SECONDS);

        assertThat(pushService.receivedFor(phone.name())).hasSize(1);
        assertThat(jdbc.queryForObject("select count(*) from reminder_dispatch where owner_id = ?", Long.class, user.ownerId())).isOne();
    }

    @Test
    void onTheDaysOfTheClockChangeTheReminderComesAtLocalTimeAndOnlyOnce() throws Exception {
        TestUser user = newUser();
        Device phone = Device.create();
        register(user, phone);
        timeZone(user, "Europe/Berlin");
        int sunday = 1 << 6;
        settings(user, Map.of("reminderEnabled", true, "reminderTime", "02:30", "reminderDays", sunday));

        // Umstellung auf Sommerzeit: 02:30 gibt es nicht, es gilt 03:30 (01:30 UTC)
        reminders.reschedule(user.ownerId(), Instant.parse("2027-03-27T12:00:00Z"));
        assertThat(reminders.next(user.ownerId())).isEqualTo("2027-03-28T01:30:00Z");

        // Rückstellung: 02:30 gibt es zweimal, nur der erste Zeitpunkt
        reminders.reschedule(user.ownerId(), Instant.parse("2027-10-30T12:00:00Z"));
        assertThat(reminders.next(user.ownerId())).isEqualTo("2027-10-31T00:30:00Z");
        run(Instant.parse("2027-10-31T00:30:00Z"));
        run(Instant.parse("2027-10-31T01:30:00Z"));
        assertThat(pushService.receivedFor(phone.name())).hasSize(1);
        assertThat(reminders.next(user.ownerId())).isEqualTo("2027-11-07T01:30:00Z");

        // 18:00 an den Umstellungstagen
        TestUser evening = newUser();
        timeZone(evening, "Europe/Berlin");
        settings(evening, Map.of("reminderEnabled", true, "reminderTime", "18:00", "reminderDays", sunday));
        reminders.reschedule(evening.ownerId(), Instant.parse("2027-03-27T12:00:00Z"));
        assertThat(reminders.next(evening.ownerId())).isEqualTo("2027-03-28T16:00:00Z");
        reminders.reschedule(evening.ownerId(), Instant.parse("2027-10-31T12:00:00Z"));
        assertThat(reminders.next(evening.ownerId())).isEqualTo("2027-10-31T17:00:00Z");
    }

    @Test
    void afterAnOutageRemindersAreSentUpToThirtyMinutesLateAndOlderOnesAreDropped() throws Exception {
        TestUser user = newUser();
        Device phone = Device.create();
        register(user, phone);
        timeZone(user, "Europe/Berlin");
        settings(user, Map.of("reminderEnabled", true, "reminderDays", ALL_DAYS));

        reminders.reschedule(user.ownerId(), Instant.parse("2027-02-10T12:00:00Z"));
        run(Instant.parse("2027-02-10T17:25:00Z"));
        assertThat(pushService.receivedFor(phone.name())).as("25 Minuten zu spät: nachgeholt").hasSize(1);

        // Ausfall über einen ganzen Tag: die Erinnerung vom 11.02. entfällt, die vom 12.02. kommt
        run(Instant.parse("2027-02-12T09:00:00Z"));
        assertThat(pushService.receivedFor(phone.name())).hasSize(1);
        assertThat(dispatch(user, "2027-02-11T17:00:00Z")).isEqualTo("missed");
        assertThat(reminders.next(user.ownerId())).isEqualTo("2027-02-12T17:00:00Z");
    }

    @Test
    void afterATimeZoneChangeTheNextReminderFollowsTheNewLocalTime() throws Exception {
        TestUser user = newUser();
        timeZone(user, "Europe/Berlin");
        settings(user, Map.of("reminderEnabled", true, "reminderTime", "18:00", "reminderDays", ALL_DAYS));
        assertThat(reminders.next(user.ownerId())).isEqualTo(nextSixPm("Europe/Berlin"));

        timeZone(user, "America/New_York");
        assertThat(reminders.next(user.ownerId())).isEqualTo(nextSixPm("America/New_York"));
    }

    @Test
    void switchedOffOccasionsSendNothing() throws Exception {
        TestUser user = newUser();
        Device phone = Device.create();
        register(user, phone);
        timeZone(user, "Europe/Berlin");
        settings(user, Map.of("reminderEnabled", true, "reminderDays", ALL_DAYS));
        assertThat(reminders.next(user.ownerId())).isNotNull();

        settings(user, Map.of("reminderEnabled", false));
        assertThat(reminders.next(user.ownerId())).as("ausgeschaltet: kein Plan").isNull();
        settings(user, Map.of("reminderEnabled", true, "reminderDays", 0));
        assertThat(reminders.next(user.ownerId())).as("kein Wochentag").isNull();

        settings(user, Map.of("notifyCoachAnswer", false, "notifyPlanProposal", false, "notifyProposalExpiring", false));
        for (PushOccasion occasion : List.of(PushOccasion.COACH_ANSWER, PushOccasion.PLAN_PROPOSAL, PushOccasion.PLAN_PROPOSAL_EXPIRING, PushOccasion.REMINDER)) {
            settings(user, Map.of("reminderEnabled", false));
            assertThat(dispatcher.send(user.ownerId(), occasion, locale -> new PushMessage("x", "y", "/")).get(10, TimeUnit.SECONDS)).as(occasion.name()).isEmpty();
        }
        assertThat(pushService.receivedFor(phone.name())).isEmpty();
        settings(user, Map.of("notifyCoachAnswer", true));
        assertThat(dispatcher.send(user.ownerId(), PushOccasion.COACH_ANSWER, locale -> new PushMessage("x", "y", "/")).get(10, TimeUnit.SECONDS)).hasSize(1);
    }

    @Test
    void theSuggestedPlanAndMissingDevicesAreHandled() throws Exception {
        TestUser user = newUser();
        timeZone(user, "Europe/Berlin");
        settings(user, Map.of("reminderEnabled", true, "reminderDays", ALL_DAYS));
        reminders.reschedule(user.ownerId(), Instant.parse("2027-03-02T12:00:00Z"));
        run(Instant.parse("2027-03-02T17:00:00Z"));
        assertThat(dispatch(user, "2027-03-02T17:00:00Z")).as("ohne Gerät").isEqualTo("no-devices");

        Device phone = Device.create();
        register(user, phone);
        push(user, "plan", UUID.randomUUID(), Map.of("name", "Tag B Pull", "exercises", List.of(exercise())));
        run(Instant.parse("2027-03-03T17:00:00Z"));
        JsonNode payload = json.readTree(phone.decrypt(pushService.receivedFor(phone.name()).getFirst().body()));
        assertThat(payload.get("body").asString()).contains("Tag B Pull");

        // Datenauskunft nennt Plan und Protokoll, die Kontolöschung räumt beides
        String export = mockMvc.perform(get("/api/account/export").with(user.login())).andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        JsonNode section = json.readTree(export).get("sections").get("reminders");
        assertThat(section.get("schedule").get(0).get("nextReminderAt").asString()).isEqualTo("2027-03-04T17:00:00Z");
        assertThat(section.get("dispatch")).hasSize(2);
        assertThat(export).doesNotContain("Tag B Pull\",\"outcome");
        assertThat(registry.count(user.ownerId())).containsEntry("reminders", 3L);
        tx.executeWithoutResult(status -> registry.deleteAll(user.ownerId()));
        assertThat(jdbc.queryForObject("select count(*) from reminder_dispatch where owner_id = ?", Long.class, user.ownerId())).isZero();
        assertThat(reminders.next(user.ownerId())).isNull();
    }

    private String nextSixPm(String zone) {
        ZonedDateTime now = ZonedDateTime.now(ZoneId.of(zone));
        ZonedDateTime today = now.toLocalDate().atTime(18, 0).atZone(ZoneId.of(zone));
        return (today.toInstant().isAfter(Instant.now().minusSeconds(120)) ? today : today.plusDays(1)).toInstant().toString();
    }

    private void run(Instant now) throws Exception {
        reminders.dispatchDue(now).get(30, TimeUnit.SECONDS);
    }

    private String dispatch(TestUser user, String scheduledAt) {
        return jdbc.queryForObject(
            "select outcome from reminder_dispatch where owner_id = ? and scheduled_at = ?",
            String.class,
            user.ownerId(),
            java.sql.Timestamp.from(Instant.parse(scheduledAt))
        );
    }

    private void timeZone(TestUser user, String zone) throws Exception {
        mockMvc
            .perform(put("/api/account/time-zone").with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"timeZone\":\"" + zone + "\"}"))
            .andExpect(status().isOk());
    }

    private void settings(TestUser user, Map<String, Object> patch) throws Exception {
        push(user, "settings", user.ownerId(), patch);
    }

    private void push(TestUser user, String entity, UUID id, Map<String, Object> patch) throws Exception {
        Map<String, Object> op = new LinkedHashMap<>();
        op.put("idempotencyKey", UUID.randomUUID());
        op.put("entity", entity);
        op.put("id", id);
        op.put("op", "CREATE");
        op.put("patch", patch);
        op.put("clientTs", Instant.now());
        String body = mockMvc
            .perform(post("/api/sync/push").with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(Map.of("operations", List.of(op)))))
            .andExpect(status().isOk())
            .andReturn()
            .getResponse()
            .getContentAsString();
        assertThat(json.readTree(body).get("results").get(0).get("status").asString()).as(body).isEqualTo("APPLIED");
    }

    private static Map<String, Object> exercise() {
        return Map.of("id", UUID.randomUUID(), "exerciseId", Exercise.libraryId("ex-bench-press"), "sets", List.of(Map.of("weightKg", 60, "reps", 8, "restSeconds", 90)));
    }

    private void register(TestUser user, Device device) throws Exception {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("endpoint", pushService.endpoint(device.name()));
        body.put("keys", Map.of("p256dh", device.p256dh(), "auth", b64(device.auth())));
        mockMvc
            .perform(post("/api/push/subscriptions").with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(body)))
            .andExpect(status().isOk());
    }

    /** Ein Browser mit Schlüsselpaar und Geheimnis wie bei {@code PushManager.subscribe}. */
    private record Device(String name, KeyPair keys, byte[] auth) {
        static Device create() throws Exception {
            KeyPairGenerator generator = KeyPairGenerator.getInstance("EC");
            generator.initialize(new ECGenParameterSpec("secp256r1"));
            byte[] auth = new byte[16];
            new java.security.SecureRandom().nextBytes(auth);
            return new Device("r" + UUID.randomUUID(), generator.generateKeyPair(), auth);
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
