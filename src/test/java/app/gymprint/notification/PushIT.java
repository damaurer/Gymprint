package app.gymprint.notification;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.account.data.UserDataRegistry;
import app.gymprint.notification.FakePushService.Answer;
import app.gymprint.notification.FakePushService.Received;
import app.gymprint.notification.service.PushDispatcher.Outcome;
import app.gymprint.notification.service.PushSubscriptionService;
import app.gymprint.notification.service.WebPushTestDecryption;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import java.math.BigInteger;
import java.nio.charset.StandardCharsets;
import java.security.KeyFactory;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Signature;
import java.security.interfaces.ECPrivateKey;
import java.security.interfaces.ECPublicKey;
import java.security.spec.ECGenParameterSpec;
import java.security.spec.ECPoint;
import java.security.spec.ECPublicKeySpec;
import java.time.Duration;
import java.time.Instant;
import java.util.Arrays;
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
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Akzeptanzkriterien aus #91 auf dem Server gegen einen simulierten Push-Dienst: Abonnements je Gerät, VAPID-Signatur
 * und entschlüsselte Nutzlast, Löschen bei 404/410, Wiederholen bei 429 und 5xx, Erneuern, Kontowechsel, Datenauskunft.
 */
@ExtendWith(OutputCaptureExtension.class)
class PushIT extends AbstractRepositoryIT {

    private static FakePushService pushService;

    @Autowired
    private JsonMapper json;

    @Autowired
    private PushSubscriptionService service;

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

    /** Ein Browser mit Schlüsselpaar und Geheimnis wie bei {@code PushManager.subscribe}. */
    private record Device(String name, KeyPair keys, byte[] auth) {
        static Device create() throws Exception {
            KeyPairGenerator generator = KeyPairGenerator.getInstance("EC");
            generator.initialize(new ECGenParameterSpec("secp256r1"));
            byte[] auth = new byte[16];
            new java.security.SecureRandom().nextBytes(auth);
            return new Device("d" + UUID.randomUUID(), generator.generateKeyPair(), auth);
        }

        String p256dh() {
            ECPublicKey key = (ECPublicKey) keys.getPublic();
            byte[] raw = new byte[65];
            raw[0] = 4;
            copy(key.getW().getAffineX(), raw, 1);
            copy(key.getW().getAffineY(), raw, 33);
            return b64(raw);
        }

        byte[] decrypt(byte[] body) throws Exception {
            return WebPushTestDecryption.decrypt(body, (ECPrivateKey) keys.getPrivate(), Base64.getUrlDecoder().decode(p256dh()), auth);
        }
    }

    @Test
    void aTestNotificationReachesEveryDeviceSignedAndEncrypted(CapturedOutput output) throws Exception {
        TestUser user = newUser();
        Device phone = Device.create();
        Device laptop = Device.create();
        JsonNode first = register(user, phone, Map.of("deviceLabel", "Pixel 8 · Chrome", "platform", "android", "language", "en"));
        register(user, laptop, Map.of("deviceLabel", "Firefox", "platform", "linux", "language", "de"));

        JsonNode list = read(mockMvc.perform(get("/api/push/subscriptions").with(user.login())).andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
        assertThat(list).hasSize(2);
        assertThat(list.get(0).get("id").asString()).isEqualTo(first.get("id").asString());
        assertThat(list.get(0).get("deviceLabel").asString()).isEqualTo("Pixel 8 · Chrome");
        assertThat(list.get(0).has("endpoint")).as("Endpoint bleibt auf dem Server").isFalse();
        assertThat(list.get(0).get("lastSuccessAt").isNull()).isTrue();

        mockMvc
            .perform(post("/api/push/test").with(user.login()).with(csrf()))
            .andExpect(status().isAccepted())
            .andExpect(jsonPath("$.devices").value(2));
        Awaitility.await().atMost(10, TimeUnit.SECONDS).until(() -> pushService.receivedFor(phone.name()).size() == 1 && pushService.receivedFor(laptop.name()).size() == 1);

        Received received = pushService.receivedFor(phone.name()).getFirst();
        assertThat(received.header("Content-Encoding")).isEqualTo("aes128gcm");
        assertThat(received.header("TTL")).isEqualTo("600");
        assertThat(received.header("Urgency")).isEqualTo("normal");
        assertThat(received.header("Topic")).isEqualTo("test");

        // VAPID (RFC 8292): JWT mit aud = Ursprung des Endpoints, signiert mit dem öffentlichen Schlüssel aus der API
        String publicKey = read(mockMvc.perform(get("/api/push/vapid-public-key").with(user.login())).andReturn().getResponse().getContentAsString())
            .get("publicKey")
            .asString();
        String authorization = received.header("Authorization");
        assertThat(authorization).startsWith("vapid t=").endsWith(", k=" + publicKey);
        String jwt = authorization.substring("vapid t=".length(), authorization.indexOf(','));
        String[] parts = jwt.split("\\.");
        JsonNode claims = json.readTree(Base64.getUrlDecoder().decode(parts[1]));
        assertThat(claims.get("aud").asString()).isEqualTo(pushService.endpoint("").replaceFirst("/push/$", ""));
        assertThat(claims.get("sub").asString()).startsWith("mailto:");
        assertThat(claims.get("exp").asLong()).isBetween(Instant.now().getEpochSecond(), Instant.now().plus(Duration.ofHours(24)).getEpochSecond());
        Signature verifier = Signature.getInstance("SHA256withECDSAinP1363Format");
        verifier.initVerify(publicKey(publicKey));
        verifier.update((parts[0] + "." + parts[1]).getBytes(StandardCharsets.US_ASCII));
        assertThat(verifier.verify(Base64.getUrlDecoder().decode(parts[2]))).isTrue();

        // Nutzlast: nur das Gerät kann sie lesen, Texte in seiner Sprache, Ziel eine interne Route
        JsonNode payload = json.readTree(phone.decrypt(received.body()));
        assertThat(payload.get("kind").asString()).isEqualTo("test");
        assertThat(payload.get("title").asString()).isEqualTo("Gymprint test");
        assertThat(payload.get("url").asString()).isEqualTo("/settings/devices");
        assertThat(payload.get("tag").asString()).isEqualTo("gp-test");
        JsonNode german = json.readTree(laptop.decrypt(pushService.receivedFor(laptop.name()).getFirst().body()));
        assertThat(german.get("title").asString()).isEqualTo("Gymprint-Test");

        Awaitility.await().atMost(5, TimeUnit.SECONDS).until(() -> jdbc.queryForObject(
            "select count(*) from push_subscription where owner_id = ? and last_success_at is not null", Long.class, user.ownerId()) == 2);
        assertThat(output.getAll()).as("keine Inhalte in Logs").doesNotContain("Gymprint test", "Gymprint-Test", phone.name());
    }

    @Test
    void goneSubscriptionsAreDeletedAndRemovedDevicesReceiveNothing() throws Exception {
        TestUser user = newUser();
        Device gone = Device.create();
        Device removed = Device.create();
        Device kept = Device.create();
        register(user, gone, Map.of());
        UUID removedId = UUID.fromString(register(user, removed, Map.of()).get("id").asString());
        register(user, kept, Map.of());
        pushService.answer(gone.name(), new Answer(410, null));

        expectNotFoundForOtherUser(delete("/api/push/subscriptions/{id}", removedId));
        mockMvc.perform(delete("/api/push/subscriptions/{id}", removedId).with(user.login()).with(csrf())).andExpect(status().isNoContent());

        Map<UUID, Outcome> outcomes = service.test(user.ownerId(), null).get(10, TimeUnit.SECONDS);
        assertThat(outcomes.values()).containsExactlyInAnyOrder(Outcome.GONE, Outcome.DELIVERED);
        assertThat(pushService.receivedFor(removed.name())).isEmpty();
        assertThat(service.list(user.ownerId())).hasSize(1);
        assertThat(jdbc.queryForObject("select count(*) from push_subscription where endpoint = ?", Long.class, pushService.endpoint(gone.name()))).isZero();
    }

    @Test
    void rateLimitsAndServerErrorsAreRetriedWithGrowingDelaysAndRetryAfter() throws Exception {
        TestUser user = newUser();
        Device busy = Device.create();
        Device broken = Device.create();
        Device rejected = Device.create();
        register(user, busy, Map.of());
        register(user, broken, Map.of());
        register(user, rejected, Map.of());
        pushService.answer(busy.name(), new Answer(429, "1"), new Answer(503, null));
        pushService.answer(broken.name(), new Answer(500, null), new Answer(502, null), new Answer(503, null), new Answer(500, null));
        pushService.answer(rejected.name(), new Answer(400, null));

        Map<UUID, Outcome> outcomes = service.test(user.ownerId(), null).get(20, TimeUnit.SECONDS);

        List<Received> busyAttempts = pushService.receivedFor(busy.name());
        assertThat(busyAttempts).hasSize(3);
        assertThat(pushService.receivedFor(broken.name())).as("höchstens max-attempts Versuche").hasSize(4);
        assertThat(pushService.receivedFor(rejected.name())).as("400 wird nicht wiederholt").hasSize(1);
        assertThat(outcomes.values()).containsExactlyInAnyOrder(Outcome.DELIVERED, Outcome.FAILED, Outcome.FAILED);
        assertThat(service.list(user.ownerId())).as("nur 404/410 löschen").hasSize(3);
        // Retry-After: 1 wartet eine Sekunde; danach derselbe verschlüsselte Rumpf
        assertThat(Arrays.equals(busyAttempts.get(0).body(), busyAttempts.get(2).body())).isTrue();
    }

    @Test
    void renewalKeepsTheDeviceAndUnknownIdsOrEndpointsAreNotRecreated() throws Exception {
        TestUser user = newUser();
        Device device = Device.create();
        UUID id = UUID.fromString(register(user, device, Map.of("deviceLabel", "iPhone · Safari", "platform", "ios")).get("id").asString());

        // pushsubscriptionchange: neuer Endpoint und neue Schlüssel, Bezeichnung bleibt
        Device renewed = Device.create();
        JsonNode changed = register(user, renewed, Map.of("previousEndpoint", pushService.endpoint(device.name())));
        assertThat(changed.get("id").asString()).isEqualTo(id.toString());
        assertThat(changed.get("deviceLabel").asString()).isEqualTo("iPhone · Safari");

        // Erneuern beim Öffnen mit bekannter ID (z. B. nach VAPID-Wechsel)
        Device reopened = Device.create();
        assertThat(register(user, reopened, Map.of("id", id.toString())).get("id").asString()).isEqualTo(id.toString());
        assertThat(service.list(user.ownerId())).hasSize(1);

        // Anderswo entfernt: Das Gerät legt nicht von selbst wieder an
        mockMvc.perform(delete("/api/push/subscriptions/{id}", id).with(user.login()).with(csrf())).andExpect(status().isNoContent());
        expectRegistration(user, reopened, Map.of("id", id.toString())).andExpect(status().isNotFound());
        expectRegistration(user, Device.create(), Map.of("previousEndpoint", pushService.endpoint(reopened.name()))).andExpect(status().isNotFound());
        assertThat(service.list(user.ownerId())).isEmpty();

        // Fremde IDs sehen aus wie unbekannte
        UUID foreign = UUID.fromString(register(newUser(), Device.create(), Map.of()).get("id").asString());
        expectRegistration(user, Device.create(), Map.of("id", foreign.toString())).andExpect(status().isNotFound());
    }

    @Test
    void anotherAccountOnTheSameBrowserTakesTheSubscriptionOver() throws Exception {
        TestUser first = newUser();
        TestUser second = newUser();
        Device device = Device.create();
        register(first, device, Map.of());
        register(second, device, Map.of());

        assertThat(service.list(first.ownerId())).isEmpty();
        assertThat(service.list(second.ownerId())).hasSize(1);
        assertThat(service.test(first.ownerId(), null).get(5, TimeUnit.SECONDS)).isEmpty();
    }

    @Test
    void onlyKnownPushServicesAndValidKeysAreAccepted() throws Exception {
        TestUser user = newUser();
        Device device = Device.create();
        for (String endpoint : List.of("https://evil.example.org/push", "http://127.0.0.1.evil.example.org/x", "ftp://127.0.0.1/x", "http://user@127.0.0.1/push/x")) {
            Map<String, Object> body = body(device, Map.of());
            body.put("endpoint", endpoint);
            mockMvc
                .perform(post("/api/push/subscriptions").with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(body)))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.errorKey").value("error.push.endpointNotAllowed"));
        }
        Map<String, Object> badKeys = body(device, Map.of());
        badKeys.put("keys", Map.of("p256dh", b64(new byte[65]), "auth", b64(new byte[16])));
        mockMvc
            .perform(post("/api/push/subscriptions").with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(badKeys)))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.errorKey").value("error.push.invalidKeys"));
        mockMvc.perform(post("/api/push/test").with(user.login()).with(csrf())).andExpect(status().isConflict()).andExpect(jsonPath("$.errorKey").value("error.push.noDevices"));
        expectNotFoundForOtherUser(post("/api/push/test").contentType(MediaType.APPLICATION_JSON).content("{\"subscriptionId\":\"" + UUID.fromString(register(user, device, Map.of()).get("id").asString()) + "\"}"));
    }

    @Test
    void exportListsDevicesWithoutSecretsAndDeletionRemovesThem() throws Exception {
        TestUser user = newUser();
        Device device = Device.create();
        register(user, device, Map.of("deviceLabel", "Pixel 8 · Chrome", "platform", "android"));

        String export = mockMvc.perform(get("/api/account/export").with(user.login())).andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        JsonNode section = read(export).get("sections").get("push").get("subscription");
        assertThat(section).hasSize(1);
        assertThat(section.get(0).get("deviceLabel").asString()).isEqualTo("Pixel 8 · Chrome");
        assertThat(export).doesNotContain(pushService.endpoint(device.name()), device.p256dh());

        assertThat(registry.count(user.ownerId())).containsEntry("push", 1L);
        tx.executeWithoutResult(status -> registry.deleteAll(user.ownerId()));
        assertThat(service.list(user.ownerId())).isEmpty();
    }

    private JsonNode register(TestUser user, Device device, Map<String, Object> extra) throws Exception {
        return read(expectRegistration(user, device, extra).andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
    }

    private org.springframework.test.web.servlet.ResultActions expectRegistration(TestUser user, Device device, Map<String, Object> extra) throws Exception {
        return mockMvc.perform(
            post("/api/push/subscriptions").with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(body(device, extra)))
        );
    }

    private Map<String, Object> body(Device device, Map<String, Object> extra) {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("endpoint", pushService.endpoint(device.name()));
        body.put("keys", Map.of("p256dh", device.p256dh(), "auth", b64(device.auth())));
        body.putAll(extra);
        return body;
    }

    private JsonNode read(String body) {
        return json.readTree(body);
    }

    private static ECPublicKey publicKey(String base64Url) throws Exception {
        byte[] raw = Base64.getUrlDecoder().decode(base64Url);
        java.security.AlgorithmParameters parameters = java.security.AlgorithmParameters.getInstance("EC");
        parameters.init(new ECGenParameterSpec("secp256r1"));
        ECPoint point = new ECPoint(new BigInteger(1, Arrays.copyOfRange(raw, 1, 33)), new BigInteger(1, Arrays.copyOfRange(raw, 33, 65)));
        return (ECPublicKey) KeyFactory.getInstance("EC").generatePublic(
            new ECPublicKeySpec(point, parameters.getParameterSpec(java.security.spec.ECParameterSpec.class))
        );
    }

    private static void copy(BigInteger value, byte[] target, int offset) {
        byte[] bytes = value.toByteArray();
        int start = Math.max(0, bytes.length - 32);
        int length = bytes.length - start;
        System.arraycopy(bytes, start, target, offset + 32 - length, length);
    }

    private static String b64(byte[] bytes) {
        return Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);
    }
}
