package app.gymprint.rival;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.oidcLogin;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.exercise.domain.Exercise;
import app.gymprint.rival.repository.RivalConnectionStore;
import app.gymprint.rival.service.RivalAccessPolicy;
import app.gymprint.rival.service.RivalDispatcher;
import app.gymprint.rival.service.RivalEventService;
import app.gymprint.security.AuthoritiesConstants;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import app.gymprint.workout.event.PersonalRecordAchieved;
import app.gymprint.workout.event.WorkoutStarted;
import app.gymprint.notification.FakePushService;
import app.gymprint.notification.service.WebPushTestDecryption;
import java.io.ByteArrayOutputStream;
import java.math.BigDecimal;
import java.math.BigInteger;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.interfaces.ECPrivateKey;
import java.security.interfaces.ECPublicKey;
import java.security.spec.ECGenParameterSpec;
import java.util.Base64;
import java.time.Instant;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;
import org.springframework.test.web.servlet.request.RequestPostProcessor;
import org.springframework.transaction.support.TransactionTemplate;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Gemeinsame Hilfen der Datenschutzprüfung des Kontrahenten-Modus (#122): Personen mit Einwilligung, Verbindungen,
 * Mitteilungen über die echten Ereignisse des Moduls {@code workout}, Reaktionen und Abfragen aus Sicht einer Person.
 */
abstract class AbstractRivalPrivacyIT extends AbstractRepositoryIT {

    static final UUID BENCH = Exercise.libraryId("ex-bench-press");

    @Autowired
    protected JsonMapper json;

    @Autowired
    protected JdbcTemplate jdbc;

    @Autowired
    protected RivalAccessPolicy access;

    @Autowired
    protected RivalDispatcher dispatcher;

    @Autowired
    protected RivalEventService rivalEvents;

    @Autowired
    protected TransactionTemplate transactions;

    /** Person mit Einwilligung in der aktuellen Fassung und Anzeigenamen {@code name}. */
    protected TestUser rival(String name) throws Exception {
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

    /** Bestätigte Verbindung, wie sie nach beiden Bestätigungen entsteht (#116). */
    protected void connect(TestUser first, TestUser second) {
        UUID[] pair = RivalConnectionStore.order(first.ownerId(), second.ownerId());
        jdbc.update(
            "insert into rival_connection (id, person_a, person_b, status, connected_at, created_at, updated_at) values (?, ?, ?, 'confirmed', now(), now(), now())",
            UUID.randomUUID(),
            pair[0],
            pair[1]
        );
    }

    /** {@code person} schaltet {@code other} stumm. */
    protected void mute(TestUser person, TestUser other) {
        UUID[] pair = RivalConnectionStore.order(person.ownerId(), other.ownerId());
        String column = pair[0].equals(person.ownerId()) ? "muted_by_a" : "muted_by_b";
        jdbc.update("update rival_connection set " + column + " = true where person_a = ? and person_b = ?", pair[0], pair[1]);
    }

    protected void pause(TestUser user) {
        jdbc.update("update rival_profile set active = false where id = ?", user.ownerId());
    }

    /** Trainingsstart mit Bezeichnung {@code planName}; liefert die veröffentlichte Mitteilung. */
    protected UUID start(TestUser user, String planName) {
        UUID workout = UUID.randomUUID();
        transactions.executeWithoutResult(status -> rivalEvents.onStarted(new WorkoutStarted(user.ownerId(), workout, null, planName, 4, Instant.now())));
        dispatcher.dispatch();
        return jdbc.queryForObject("select id from rival_event where owner_id = ? and workout_id = ?", UUID.class, user.ownerId(), workout);
    }

    /** Bestleistung (bestes Gewicht, zwei frühere Trainings) in der Übung {@code exerciseName}; nach dem Sammelfenster veröffentlicht. */
    protected UUID record(TestUser user, String exerciseName, String value) {
        UUID workout = UUID.randomUUID();
        PersonalRecordAchieved record = new PersonalRecordAchieved(
            user.ownerId(),
            workout,
            UUID.randomUUID(),
            BENCH,
            "heaviest_weight",
            5,
            new BigDecimal(value),
            "kg",
            workout,
            exerciseName,
            new BigDecimal("100"),
            2,
            Instant.now()
        );
        transactions.executeWithoutResult(status -> rivalEvents.onRecordAchieved(record));
        jdbc.update("update rival_event set due_at = now() - interval '1 second' where owner_id = ? and status = 'collecting'", user.ownerId());
        dispatcher.dispatch();
        return jdbc.queryForObject("select id from rival_event where owner_id = ? and workout_id = ? and status = 'published'", UUID.class, user.ownerId(), workout);
    }

    /** {@code user} reagiert mit der ersten angebotenen Vorlage auf {@code event}. */
    protected void react(TestUser user, UUID event) throws Exception {
        JsonNode options = read(mockMvc.perform(get("/api/rivals/events/{id}/reaction-options", event).with(user.login())).andExpect(status().isOk()).andReturn());
        UUID template = UUID.fromString(options.get("options").get(0).get("templateId").asString());
        mockMvc
            .perform(
                put("/api/rivals/events/{id}/reaction", event)
                    .with(user.login())
                    .with(csrf())
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(json.writeValueAsString(Map.of("templateId", template)))
            )
            .andExpect(status().isOk());
    }

    protected void end(TestUser user, TestUser other) throws Exception {
        mockMvc.perform(delete("/api/rivals/contacts/{id}", other.ownerId()).with(user.login()).with(csrf())).andExpect(status().isNoContent());
    }

    protected void block(TestUser user, TestUser other) throws Exception {
        mockMvc.perform(post("/api/rivals/contacts/{id}/block", other.ownerId()).with(user.login()).with(csrf())).andExpect(status().isNoContent());
    }

    protected void report(TestUser user, TestUser other, String note) throws Exception {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("reason", "name");
        body.put("note", note);
        body.put("end", false);
        mockMvc
            .perform(post("/api/rivals/contacts/{id}/report", other.ownerId()).with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(body)))
            .andExpect(status().isNoContent());
    }

    protected void revoke(TestUser user) throws Exception {
        mockMvc.perform(post("/api/rivals/consent/revoke").with(user.login()).with(csrf())).andExpect(status().isNoContent());
    }

    /** Geschlecht im Fitnessprofil, über den Abgleich wie im Client. */
    protected void sex(TestUser user, String sex) throws Exception {
        boolean exists = jdbc.queryForObject("select count(*) from fitness_profile where id = ?", Long.class, user.ownerId()) > 0;
        Map<String, Object> operation = new LinkedHashMap<>();
        operation.put("idempotencyKey", UUID.randomUUID());
        operation.put("entity", "fitness-profile");
        operation.put("id", user.ownerId());
        operation.put("op", exists ? "UPDATE" : "CREATE");
        operation.put("patch", Map.of("sex", sex));
        operation.put("clientTs", Instant.now());
        JsonNode result = read(
            mockMvc
                .perform(
                    post("/api/sync/push")
                        .with(user.login())
                        .with(csrf())
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(json.writeValueAsString(Map.of("operations", List.of(operation))))
                )
                .andExpect(status().isOk())
                .andReturn()
        );
        assertThat(result.get("results").get(0).get("status").asString()).isEqualTo("APPLIED");
    }

    /** Verlauf der Person (#120): eigene und fremde Mitteilungen. */
    protected List<JsonNode> history(TestUser user) throws Exception {
        JsonNode body = read(mockMvc.perform(get("/api/rivals/history").with(user.login())).andExpect(status().isOk()).andReturn());
        List<JsonNode> entries = new ArrayList<>();
        body.get("entries").forEach(entries::add);
        return entries;
    }

    protected List<JsonNode> contacts(TestUser user) throws Exception {
        JsonNode body = read(mockMvc.perform(get("/api/rivals/contacts").with(user.login())).andExpect(status().isOk()).andReturn());
        List<JsonNode> rivals = new ArrayList<>();
        body.get("rivals").forEach(rivals::add);
        return rivals;
    }

    /** Antwort auf {@code request}, wenn erfolgreich; sonst {@code null} (fremd oder nicht erlaubt). */
    protected JsonNode readIfOk(MockHttpServletRequestBuilder request) throws Exception {
        MvcResult result = mockMvc.perform(request).andReturn();
        if (result.getResponse().getStatus() != 200 || result.getResponse().getContentAsString().isBlank()) {
            return null;
        }
        return read(result);
    }

    protected JsonNode read(MvcResult result) throws Exception {
        return json.readTree(result.getResponse().getContentAsString(java.nio.charset.StandardCharsets.UTF_8));
    }

    protected static RequestPostProcessor admin(TestUser user) {
        return oidcLogin()
            .idToken(token -> token.subject(user.subject()).claim("preferred_username", "test-" + user.subject()))
            .authorities(new SimpleGrantedAuthority(AuthoritiesConstants.USER), new SimpleGrantedAuthority(AuthoritiesConstants.ADMIN));
    }

    /** Gerät mit Web-Push-Abonnement beim simulierten Push-Dienst. */
    protected Device register(TestUser user, FakePushService pushService) throws Exception {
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
    protected record Device(String name, KeyPair keys, byte[] auth) {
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

        String decrypt(byte[] body) throws Exception {
            return new String(
                WebPushTestDecryption.decrypt(body, (ECPrivateKey) keys.getPrivate(), Base64.getUrlDecoder().decode(p256dh()), auth),
                java.nio.charset.StandardCharsets.UTF_8
            );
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

    protected long count(String sql, Object... args) {
        Long value = jdbc.queryForObject(sql, Long.class, args);
        return value == null ? 0 : value;
    }
}
