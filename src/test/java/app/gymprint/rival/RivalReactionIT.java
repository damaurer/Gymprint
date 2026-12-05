package app.gymprint.rival;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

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
import java.util.ArrayList;
import java.util.Base64;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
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
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.transaction.support.TransactionTemplate;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Akzeptanzkriterien aus #119: Reaktion von B kommt bei A als Push an (Abnahmekriterium 29), Texte in der Fassung der
 * empfangenden Person (weiblich, männlich, keine und andere Angabe, Sprache; Abnahmekriterium 30), Vorschau gleich
 * Empfang auch nach späterer Profiländerung, das Geschlecht in keiner Antwort, eine Reaktion je Mitteilung (ändern,
 * zurücknehmen), Warteschlange mit Verwerfen, Aktionen in der Benachrichtigung, Grenze je Stunde, Dritte 404, Stumm und
 * Widerruf.
 */
@ExtendWith(OutputCaptureExtension.class)
class RivalReactionIT extends AbstractRepositoryIT {

    private static final UUID GOOD_LUCK = UUID.fromString("5a1c0001-0000-4000-8000-000000000001");
    private static final UUID COMING = UUID.fromString("5a1c0001-0000-4000-8000-000000000002");
    private static final UUID VICTORY = UUID.fromString("5a1c0001-0000-4000-8000-000000000004");
    private static final UUID RESPECT = UUID.fromString("5a1c0002-0000-4000-8000-000000000001");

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
    void aReactionReachesTheSenderInHerFormAndStaysAsPreviewed(CapturedOutput output) throws Exception {
        TestUser alex = rival("Alex");
        TestUser sam = rival("Sam");
        TestUser third = rival("Third");
        Device alexPhone = register(alex);
        Device samPhone = register(sam);
        connect(alex, sam);
        sex(alex, "female");

        UUID event = start(alex);
        Awaitility.await().atMost(5, TimeUnit.SECONDS).until(() -> pushService.receivedFor(samPhone.name()).size() == 1);

        // Benachrichtigung an Sam: zwei Reaktionen in Alex' Form und „Mehr …“ (docs/04 §5.25)
        JsonNode notification = json.readTree(samPhone.decrypt(pushService.receivedFor(samPhone.name()).getFirst().body()));
        JsonNode actions = notification.get("actions");
        assertThat(actions).hasSize(3);
        assertThat(actions.get(0).get("action").asString()).isEqualTo("rival-react:" + event + ":" + GOOD_LUCK);
        assertThat(actions.get(0).get("title").asString()).isEqualTo("🍀 Viel Erfolg!");
        assertThat(actions.get(1).get("action").asString()).isEqualTo("rival-react:" + event + ":" + COMING);
        assertThat(actions.get(2).get("action").asString()).isEqualTo("rival-more");
        assertThat(actions.get(2).get("title").asString()).isEqualTo("Mehr …");
        assertThat(actions.get(2).get("url").asString()).isEqualTo("/rivals?event=" + event);

        // Auswahl: fertige Texte in Alex' Fassung, nie das Geschlecht
        String body = options(sam, event, "de").andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        JsonNode options = json.readTree(body);
        assertThat(options.get("recipient").asString()).isEqualTo("Alex");
        assertThat(options.get("kind").asString()).isEqualTo("started");
        assertThat(options.get("event").asString()).isEqualTo("hat ein Training gestartet: Tag A Push · 6 Übungen");
        assertThat(options.get("chosen").isNull()).isTrue();
        assertThat(texts(options)).containsExactly("Viel Erfolg!", "Ich komme auch!", "Heute gewinnst du!", "Hol dir den Sieg, Kämpferin!");
        assertThat(body).doesNotContain("female", "FEMALE", "sex", "variant");

        // Dritte ohne Verbindung und die Absenderin selbst: 404
        options(third, event, "de").andExpect(status().isNotFound());
        react(third, event, GOOD_LUCK).andExpect(status().isNotFound());
        mockMvc.perform(delete("/api/rivals/events/{id}/reaction", event).with(third.login()).with(csrf())).andExpect(status().isNotFound());
        react(alex, event, GOOD_LUCK).andExpect(status().isNotFound());
        options(sam, UUID.randomUUID(), "de").andExpect(status().isNotFound());
        // Vorlage eines anderen Anlasses
        react(sam, event, RESPECT).andExpect(status().isBadRequest());

        // Sam reagiert: Push an Alex innerhalb weniger Sekunden, ohne Aktionen (TNFA-15, FA-RIVAL-13)
        String reacted = react(sam, event, VICTORY).andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        assertThat(reacted).doesNotContain("female", "variant");
        Awaitility.await().atMost(5, TimeUnit.SECONDS).until(() -> pushService.receivedFor(alexPhone.name()).size() == 1);
        JsonNode push = json.readTree(alexPhone.decrypt(pushService.receivedFor(alexPhone.name()).getFirst().body()));
        assertThat(push.get("kind").asString()).isEqualTo("rival-reaction");
        assertThat(push.get("title").asString()).isEqualTo("Sam");
        assertThat(push.get("body").asString()).isEqualTo("reagiert: 💪 Hol dir den Sieg, Kämpferin!");
        assertThat(push.get("tag").asString()).isEqualTo("gp-rival-" + sam.ownerId());
        assertThat(push.has("actions")).isFalse();
        assertThat(json.readTree(options(sam, event, "de").andReturn().getResponse().getContentAsString()).get("chosen").asString()).isEqualTo(VICTORY.toString());

        // Alex ändert das Profil: die gesendete Reaktion bleibt, wie Sam sie gesehen hat (FR-35); neue Auswahl männlich
        sex(alex, "male");
        // Im Verlauf: unter Alex' eigener Mitteilung, bei Sam als eigene Reaktion (#120)
        assertThat(received(alex)).singleElement().satisfies(line -> {
            assertThat(line.get("name").asString()).isEqualTo("Sam");
            assertThat(line.get("emoji").asString()).isEqualTo("💪");
            assertThat(line.get("text").asString()).isEqualTo("Hol dir den Sieg, Kämpferin!");
            assertThat(line.get("own").asBoolean()).isFalse();
        });
        assertThat(incoming(sam).getFirst().get("reactions").get(0).get("text").asString()).isEqualTo("Hol dir den Sieg, Kämpferin!");
        assertThat(incoming(sam).getFirst().get("chosen").asString()).isEqualTo(VICTORY.toString());
        assertThat(texts(json.readTree(options(sam, event, "de").andReturn().getResponse().getContentAsString()))).contains("Hol dir den Sieg, Kämpfer!");

        // Dieselbe Reaktion noch einmal: kein zweiter Push; eine andere ersetzt sie (eine je Mitteilung)
        react(sam, event, VICTORY).andExpect(status().isOk());
        react(sam, event, GOOD_LUCK).andExpect(status().isOk());
        Awaitility.await().atMost(5, TimeUnit.SECONDS).until(() -> pushService.receivedFor(alexPhone.name()).size() == 2);
        Thread.sleep(300);
        assertThat(pushService.receivedFor(alexPhone.name())).hasSize(2);
        assertThat(json.readTree(alexPhone.decrypt(pushService.receivedFor(alexPhone.name()).get(1).body())).get("body").asString()).isEqualTo("reagiert: 🍀 Viel Erfolg!");
        assertThat(jdbc.queryForObject("select count(*) from rival_reaction where event_id = ?", Long.class, event)).isOne();

        // Zurücknehmen: verschwindet aus dem Verlauf, zweimal ist ohne Wirkung
        mockMvc.perform(delete("/api/rivals/events/{id}/reaction", event).with(sam.login()).with(csrf())).andExpect(status().isNoContent());
        mockMvc.perform(delete("/api/rivals/events/{id}/reaction", event).with(sam.login()).with(csrf())).andExpect(status().isNoContent());
        assertThat(received(alex)).isEmpty();
        assertThat(incoming(sam).getFirst().get("reactions")).isEmpty();

        // Nie Inhalte in Logs (TNFA-05)
        assertThat(output.getAll()).doesNotContain("Kämpferin", "Viel Erfolg");
    }

    @Test
    void textsFollowTheRecipientsProfileAndLanguage() throws Exception {
        TestUser sam = rival("Sam");
        for (var form : List.of(new String[] { null, "Hol dir den Sieg!" }, new String[] { "diverse", "Hol dir den Sieg!" }, new String[] { "male", "Hol dir den Sieg, Kämpfer!" })) {
            TestUser alex = rival("Alex");
            connect(alex, sam);
            if (form[0] != null) {
                sex(alex, form[0]);
            }
            UUID event = start(alex);
            assertThat(texts(json.readTree(options(sam, event, "de").andReturn().getResponse().getContentAsString()))).as(String.valueOf(form[0])).last().isEqualTo(form[1]);
        }

        // Englisch eingestellt: Texte auf Englisch, auch wenn Sams Oberfläche deutsch ist; die Mitteilung in Sams Sprache
        TestUser kim = rival("Kim");
        Device kimPhone = register(kim);
        connect(kim, sam);
        sex(kim, "female");
        boolean settings = jdbc.queryForObject("select count(*) from user_settings where id = ?", Long.class, kim.ownerId()) > 0;
        Map<String, Object> english = new LinkedHashMap<>(op(kim.ownerId(), settings ? "UPDATE" : "CREATE", Map.of("language", "en")));
        english.put("entity", "settings");
        assertThat(sync(kim, english).get("status").asString()).isEqualTo("APPLIED");
        UUID event = start(kim);
        JsonNode options = json.readTree(options(sam, event, "de").andReturn().getResponse().getContentAsString());
        assertThat(texts(options)).containsExactly("Good luck!", "I'm coming too!", "You'll win today!", "Go get it, queen!");
        assertThat(options.get("event").asString()).startsWith("hat ein Training gestartet");
        react(sam, event, VICTORY).andExpect(status().isOk());
        Awaitility.await().atMost(5, TimeUnit.SECONDS).until(() -> pushService.receivedFor(kimPhone.name()).size() == 1);
        assertThat(json.readTree(kimPhone.decrypt(pushService.receivedFor(kimPhone.name()).getFirst().body())).get("body").asString()).isEqualTo("reacted: 💪 Go get it, queen!");
    }

    @Test
    void theQueueSetsChangesAndWithdrawsAndDiscardsWhatIsGone() throws Exception {
        TestUser alex = rival("Alex");
        TestUser sam = rival("Sam");
        Device alexPhone = register(alex);
        connect(alex, sam);
        UUID event = start(alex);

        // Aus der Benachrichtigung offline gewählt, später übertragen
        JsonNode created = sync(sam, op(event, "CREATE", Map.of("templateId", GOOD_LUCK.toString())));
        assertThat(created.get("status").asString()).isEqualTo("APPLIED");
        assertThat(created.get("server").get("templateId").asString()).isEqualTo(GOOD_LUCK.toString());
        assertThat(created.get("server").get("textDe").asString()).isEqualTo("Viel Erfolg!");
        assertThat(created.get("server").propertyNames()).doesNotContain("variant");
        Awaitility.await().atMost(5, TimeUnit.SECONDS).until(() -> pushService.receivedFor(alexPhone.name()).size() == 1);

        // Ändern (auch als CREATE, wenn das Gerät die Reaktion noch nicht kannte) und Zurücknehmen
        assertThat(sync(sam, op(event, "CREATE", Map.of("templateId", COMING.toString()))).get("server").get("textDe").asString()).isEqualTo("Ich komme auch!");
        assertThat(sync(sam, op(event, "DELETE", null)).get("status").asString()).isEqualTo("APPLIED");
        assertThat(jdbc.queryForObject("select count(*) from rival_reaction where owner_id = ?", Long.class, sam.ownerId())).isZero();
        // Unbekannte Felder werden abgelehnt
        assertThat(sync(sam, op(event, "UPDATE", Map.of("text", "frei"))).get("status").asString()).isEqualTo("REJECTED");

        // Verbindung beendet: verworfen statt die Warteschlange zu blockieren
        jdbc.update("delete from rival_connection where person_a = ? or person_b = ?", sam.ownerId(), sam.ownerId());
        assertThat(sync(sam, op(event, "CREATE", Map.of("templateId", GOOD_LUCK.toString()))).get("status").asString()).isEqualTo("DISCARDED");
        assertThat(sync(sam, op(UUID.randomUUID(), "CREATE", Map.of("templateId", GOOD_LUCK.toString()))).get("status").asString()).isEqualTo("DISCARDED");
    }

    @Test
    void limitMutedPausedAndRevoking() throws Exception {
        TestUser alex = rival("Alex");
        TestUser sam = rival("Sam");
        Device alexPhone = register(alex);
        connect(alex, sam);
        UUID event = start(alex);

        // Höchstens 30 je Stunde (docs/02 §3.8a); die Warteschlange erfährt den Grund und sendet später
        for (int i = 0; i < 30; i++) {
            jdbc.update("insert into rival_reaction_send (id, owner_id, sent_at) values (?, ?, now() - interval '10 minutes')", UUID.randomUUID(), sam.ownerId());
        }
        react(sam, event, GOOD_LUCK).andExpect(status().isTooManyRequests()).andExpect(header().exists("Retry-After"));
        JsonNode limited = sync(sam, op(event, "CREATE", Map.of("templateId", GOOD_LUCK.toString())));
        assertThat(limited.get("status").asString()).isEqualTo("REJECTED");
        assertThat(limited.get("errorKey").asString()).isEqualTo("error.rival.reactionLimit");
        jdbc.update("delete from rival_reaction_send where owner_id = ?", sam.ownerId());

        // Alex hat Sam stummgeschaltet: gespeichert, aber kein Push
        mute(alex, sam);
        react(sam, event, GOOD_LUCK).andExpect(status().isOk());
        dispatcher.dispatch();
        assertThat(jdbc.queryForObject("select status from rival_reaction where event_id = ?", String.class, event)).isEqualTo(DeliveryStatus.MUTED.wire());
        Thread.sleep(300);
        assertThat(pushService.receivedFor(alexPhone.name())).isEmpty();
        assertThat(received(alex)).as("im Verlauf").hasSize(1);

        // Pausiert: Reagieren geht nicht (FA-RIVAL-20)
        jdbc.update("update rival_profile set active = false where id = ?", sam.ownerId());
        react(sam, event, COMING).andExpect(status().isConflict());
        jdbc.update("update rival_profile set active = true where id = ?", sam.ownerId());

        // Widerruf: eigene Reaktionen und Zähler verschwinden; der Spiegel erfährt es
        mockMvc.perform(post("/api/rivals/consent/revoke").with(sam.login()).with(csrf())).andExpect(status().isNoContent());
        assertThat(jdbc.queryForObject("select count(*) from rival_reaction where owner_id = ?", Long.class, sam.ownerId())).isZero();
        assertThat(received(alex)).isEmpty();
        assertThat(jdbc.queryForObject("select count(*) from sync_change where owner_id = ? and entity = 'rival-reaction' and kind = 'DELETED'", Long.class, sam.ownerId())).isPositive();

        // Widerruf der Absenderin löscht auch fremde Reaktionen auf ihre Mitteilungen
        TestUser kim = rival("Kim");
        connect(alex, kim);
        UUID second = start(alex);
        react(kim, second, GOOD_LUCK).andExpect(status().isOk());
        mockMvc.perform(post("/api/rivals/consent/revoke").with(alex.login()).with(csrf())).andExpect(status().isNoContent());
        assertThat(jdbc.queryForObject("select count(*) from rival_reaction where owner_id = ?", Long.class, kim.ownerId())).isZero();
    }

    // --- Hilfen ---

    private ResultActions options(TestUser user, UUID event, String language) throws Exception {
        return mockMvc.perform(get("/api/rivals/events/{id}/reaction-options", event).param("language", language).with(user.login()));
    }

    private ResultActions react(TestUser user, UUID event, UUID template) throws Exception {
        return mockMvc.perform(
            put("/api/rivals/events/{id}/reaction", event)
                .with(user.login())
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content(json.writeValueAsString(Map.of("templateId", template)))
        );
    }

    private static List<String> texts(JsonNode options) {
        List<String> texts = new ArrayList<>();
        options.get("options").forEach(option -> texts.add(option.get("text").asString()));
        return texts;
    }

    /** Training „Tag A Push“ mit sechs Übungen gestartet; die Mitteilung. */
    private UUID start(TestUser user) {
        UUID workout = UUID.randomUUID();
        transactions.executeWithoutResult(status -> rivalEvents.onStarted(new WorkoutStarted(user.ownerId(), workout, null, "Tag A Push", 6, Instant.now())));
        return jdbc.queryForObject("select id from rival_event where owner_id = ? and workout_id = ?", UUID.class, user.ownerId(), workout);
    }

    private void sex(TestUser user, String sex) throws Exception {
        boolean exists = jdbc.queryForObject("select count(*) from fitness_profile where id = ?", Long.class, user.ownerId()) > 0;
        Map<String, Object> operation = new LinkedHashMap<>();
        operation.put("idempotencyKey", UUID.randomUUID());
        operation.put("entity", "fitness-profile");
        operation.put("id", user.ownerId());
        operation.put("op", exists ? "UPDATE" : "CREATE");
        operation.put("patch", Map.of("sex", sex));
        operation.put("clientTs", Instant.now());
        assertThat(sync(user, operation).get("status").asString()).isEqualTo("APPLIED");
    }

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

    private List<JsonNode> history(TestUser user) throws Exception {
        String body = mockMvc.perform(get("/api/rivals/history").with(user.login())).andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        List<JsonNode> result = new ArrayList<>();
        json.readTree(body).get("entries").forEach(result::add);
        return result;
    }

    /** Mitteilungen der Kontrahenten im Verlauf. */
    private List<JsonNode> incoming(TestUser user) throws Exception {
        return history(user).stream().filter(entry -> !entry.get("own").asBoolean()).toList();
    }

    /** Reaktionen der Kontrahenten unter eigenen Mitteilungen. */
    private List<JsonNode> received(TestUser user) throws Exception {
        List<JsonNode> result = new ArrayList<>();
        history(user).stream().filter(entry -> entry.get("own").asBoolean()).forEach(entry -> entry.get("reactions").forEach(result::add));
        return result;
    }

    private static Map<String, Object> op(UUID event, String type, Map<String, Object> patch) {
        Map<String, Object> op = new LinkedHashMap<>();
        op.put("idempotencyKey", UUID.randomUUID());
        op.put("entity", "rival-reaction");
        op.put("id", event);
        op.put("op", type);
        if (patch != null) {
            op.put("patch", patch);
        }
        op.put("clientTs", Instant.now());
        return op;
    }

    private JsonNode sync(TestUser user, Map<String, Object> operation) throws Exception {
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
