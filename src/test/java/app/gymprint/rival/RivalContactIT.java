package app.gymprint.rival;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.rival.repository.RivalConnectionStore;
import app.gymprint.rival.repository.RivalEventStore.DeliveryStatus;
import app.gymprint.rival.service.RivalAccessPolicy;
import app.gymprint.rival.service.RivalDispatcher;
import app.gymprint.rival.service.RivalEventService;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import app.gymprint.workout.event.WorkoutStarted;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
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
 * Akzeptanzkriterien aus #120: Übersicht mit Zustand und Verlauf, Beenden auf einer Seite (Abnahmekriterium 30),
 * Blockieren und Freigeben, Stummschalten ohne Wirkung auf den Absender, pausierte Kontrahenten, Dritte sehen nichts,
 * Lesestand über die Synchronisation, Melden ohne Preisgabe der meldenden Person.
 */
@ExtendWith(OutputCaptureExtension.class)
class RivalContactIT extends AbstractRepositoryIT {

    private static final UUID GOOD_LUCK = UUID.fromString("5a1c0001-0000-4000-8000-000000000001");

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

    @Test
    void overviewShowsRivalsWithStateAndTheHistoryOfBothDirections(CapturedOutput output) throws Exception {
        TestUser alex = rival("Alex Hartmann");
        TestUser sam = rival("Sam Becker");
        TestUser lea = rival("Lea Hahn");
        TestUser third = rival("Third");
        connect(alex, sam);
        connect(alex, lea);
        jdbc.update("update rival_profile set active = false where id = ?", lea.ownerId());

        UUID samStart = start(sam, "Tag A Push");
        UUID alexStart = start(alex, "Tag B Pull");
        react(sam, alexStart, GOOD_LUCK);

        JsonNode contacts = contacts(alex);
        assertThat(contacts.get("status").asString()).isEqualTo("active");
        assertThat(contacts.get("max").asInt()).isEqualTo(100);
        List<JsonNode> rivals = list(contacts.get("rivals"));
        assertThat(rivals).extracting(r -> r.get("name").asString()).containsExactly("Sam Becker", "Lea Hahn");
        JsonNode samContact = rivals.getFirst();
        assertThat(samContact.get("id").asString()).isEqualTo(sam.ownerId().toString());
        assertThat(samContact.get("firstName").asString()).isEqualTo("Sam");
        assertThat(samContact.get("lastStartedPlan").asString()).isEqualTo("Tag A Push");
        assertThat(samContact.get("lastStartedAt").isNull()).isFalse();
        assertThat(samContact.get("paused").asBoolean()).isFalse();
        assertThat(rivals.get(1).get("paused").asBoolean()).as("pausiert (FA-RIVAL-20)").isTrue();
        assertThat(rivals.get(1).get("lastStartedAt").isNull()).isTrue();
        // Eingegangen: Sams Start und Sams Reaktion
        assertThat(contacts.get("incoming")).hasSize(2);
        assertThat(contacts.toString()).doesNotContain("trainiert gerade", "female", "email");

        // Verlauf: Sams Start mit Auswahl der Reaktionen, eigener Start mit Sams Reaktion
        List<JsonNode> history = entries(alex, null);
        assertThat(history).hasSize(2);
        JsonNode own = history.stream().filter(e -> e.get("own").asBoolean()).findFirst().orElseThrow();
        assertThat(own.get("id").asString()).isEqualTo(alexStart.toString());
        assertThat(own.get("text").asString()).isEqualTo("Du hast ein Training gestartet: Tag B Pull · 6 Übungen");
        assertThat(own.get("reactions")).singleElement().satisfies(line -> {
            assertThat(line.get("name").asString()).isEqualTo("Sam Becker");
            assertThat(line.get("text").asString()).isEqualTo("Viel Erfolg!");
        });
        JsonNode incoming = history.stream().filter(e -> !e.get("own").asBoolean()).findFirst().orElseThrow();
        assertThat(incoming.get("id").asString()).isEqualTo(samStart.toString());
        assertThat(incoming.get("sender").asString()).isEqualTo("Sam Becker");
        assertThat(incoming.get("options")).hasSize(4);
        assertThat(incoming.get("chosen").isNull()).isTrue();

        // Je Person gefiltert; Dritte und fremde IDs 404
        assertThat(entries(alex, lea)).isEmpty();
        assertThat(entries(alex, sam)).hasSize(2);
        mockMvc.perform(get("/api/rivals/history").param("rival", third.ownerId().toString()).with(alex.login())).andExpect(status().isNotFound());
        mockMvc.perform(get("/api/rivals/contacts/{id}", third.ownerId()).with(alex.login())).andExpect(status().isNotFound());
        assertThat(entries(third, null)).isEmpty();
        assertThat(list(contacts(third).get("rivals"))).isEmpty();
        mockMvc.perform(get("/api/rivals/contacts").with(newUser().login())).andExpect(status().isForbidden());

        // Detail mit Wochenvergleich (FA-RIVAL-25): je ein geteilter Start
        JsonNode detail = json.readTree(mockMvc.perform(get("/api/rivals/contacts/{id}", sam.ownerId()).with(alex.login())).andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
        assertThat(detail.get("rival").get("name").asString()).isEqualTo("Sam Becker");
        assertThat(detail.get("week").get("mineWorkouts").asInt()).isEqualTo(1);
        assertThat(detail.get("week").get("theirWorkouts").asInt()).isEqualTo(1);

        // Blättern mit Cursor
        String page = mockMvc.perform(get("/api/rivals/history").param("limit", "1").with(alex.login())).andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        JsonNode first = json.readTree(page);
        assertThat(first.get("entries")).hasSize(1);
        String second = mockMvc
            .perform(get("/api/rivals/history").param("limit", "1").param("before", first.get("next").asString()).with(alex.login()))
            .andExpect(status().isOk())
            .andReturn()
            .getResponse()
            .getContentAsString();
        assertThat(json.readTree(second).get("entries").get(0).get("id").asString()).isNotEqualTo(first.get("entries").get(0).get("id").asString());
        assertThat(json.readTree(second).get("next").isNull()).isTrue();
        mockMvc.perform(get("/api/rivals/history").param("before", "kaputt").with(alex.login())).andExpect(status().isBadRequest());

        assertThat(output.getAll()).doesNotContain("Tag A Push", "Viel Erfolg");
    }

    @Test
    void endingRemovesTheSharedHistoryOnBothSidesAndStopsFurtherMessages() throws Exception {
        TestUser alex = rival("Alex");
        TestUser sam = rival("Sam");
        TestUser kim = rival("Kim");
        connect(alex, sam);
        connect(alex, kim);
        UUID alexStart = start(alex, "Tag B Pull");
        UUID samStart = start(sam, "Tag A Push");
        react(sam, alexStart, GOOD_LUCK);
        react(alex, samStart, GOOD_LUCK);
        react(kim, alexStart, GOOD_LUCK);

        // Sam beendet; Alex bekommt keine Nachricht darüber
        mockMvc.perform(delete("/api/rivals/contacts/{id}", alex.ownerId()).with(sam.login()).with(csrf())).andExpect(status().isNoContent());
        mockMvc.perform(delete("/api/rivals/contacts/{id}", alex.ownerId()).with(sam.login()).with(csrf())).andExpect(status().isNotFound());

        // Beide Listen ohne die Verbindung, gemeinsamer Verlauf bei beiden weg (Abnahmekriterium 30)
        assertThat(list(contacts(sam).get("rivals"))).isEmpty();
        assertThat(list(contacts(alex).get("rivals"))).extracting(r -> r.get("name").asString()).containsExactly("Kim");
        assertThat(entries(sam, null)).as("nur noch der eigene Start ohne Alex' Reaktion").singleElement().satisfies(entry -> {
            assertThat(entry.get("own").asBoolean()).isTrue();
            assertThat(entry.get("reactions")).isEmpty();
        });
        assertThat(entries(alex, null)).singleElement().satisfies(entry -> {
            assertThat(entry.get("own").asBoolean()).isTrue();
            assertThat(entry.get("reactions")).as("Kims Reaktion bleibt").singleElement().satisfies(line -> assertThat(line.get("name").asString()).isEqualTo("Kim"));
        });
        assertThat(jdbc.queryForObject("select count(*) from rival_delivery where event_id = ?", Long.class, alexStart)).as("Mitteilung bleibt für Kim").isOne();
        assertThat(jdbc.queryForObject("select count(*) from sync_change where owner_id = ? and entity = 'rival-reaction' and kind = 'DELETED'", Long.class, alex.ownerId())).isOne();
        assertThat(jdbc.queryForObject("select count(*) from sync_change where owner_id = ? and entity = 'rival-mute' and kind = 'DELETED'", Long.class, alex.ownerId())).isOne();

        // Keine weiteren Mitteilungen in beide Richtungen
        UUID later = start(sam, "Tag C Beine");
        UUID laterAlex = start(alex, "Tag D");
        assertThat(dispatcher.deliveryStatus(later, alex.ownerId())).isEmpty();
        assertThat(dispatcher.deliveryStatus(laterAlex, sam.ownerId())).isEmpty();

        // Neu verbunden: der alte Verlauf kommt nicht zurück
        connect(alex, sam);
        assertThat(entries(sam, alex)).isEmpty();
        assertThat(entries(alex, sam)).isEmpty();
    }

    @Test
    void endingWaitsForADeliveryCreatedAtTheSameTimeAndRemovesIt() throws Exception {
        TestUser alex = rival("Alex");
        TestUser sam = rival("Sam");
        connect(alex, sam);
        UUID samStart = start(sam, "Tag A Push");
        jdbc.update("delete from rival_delivery where event_id = ?", samStart);
        UUID[] pair = RivalConnectionStore.order(alex.ownerId(), sam.ownerId());
        CountDownLatch locked = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            // Wie RivalDispatcher.createDeliveries: Verbindung mit „for share“ gelesen, Zustellung erst danach angelegt
            Future<?> publishing = executor.submit(() ->
                transactions.executeWithoutResult(status -> {
                    jdbc.queryForList("select id from rival_connection where person_a = ? and person_b = ? and status = 'confirmed' for share", pair[0], pair[1]);
                    locked.countDown();
                    try {
                        release.await(10, TimeUnit.SECONDS);
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                    }
                    jdbc.update(
                        "insert into rival_delivery (id, event_id, recipient_id, status, created_at) values (?, ?, ?, 'pending', now())",
                        UUID.randomUUID(),
                        samStart,
                        alex.ownerId()
                    );
                })
            );
            assertThat(locked.await(10, TimeUnit.SECONDS)).isTrue();
            Future<?> ending = executor.submit(() -> {
                mockMvc.perform(delete("/api/rivals/contacts/{id}", sam.ownerId()).with(alex.login()).with(csrf())).andExpect(status().isNoContent());
                return null;
            });
            // Beenden wartet auf die laufende Zustellung, statt vor ihr zu löschen
            assertThatThrownBy(() -> ending.get(500, TimeUnit.MILLISECONDS)).isInstanceOf(TimeoutException.class);
            release.countDown();
            publishing.get(10, TimeUnit.SECONDS);
            ending.get(10, TimeUnit.SECONDS);
        } finally {
            release.countDown();
            executor.shutdownNow();
        }
        assertThat(jdbc.queryForObject("select count(*) from rival_delivery where event_id = ?", Long.class, samStart)).as("Abnahmekriterium 30").isZero();
        assertThat(list(contacts(alex).get("rivals"))).isEmpty();
    }

    @Test
    void blockingKeepsALockWithoutHistoryUntilReleased() throws Exception {
        TestUser alex = rival("Alex");
        TestUser sam = rival("Sam");
        connect(alex, sam);
        UUID samStart = start(sam, "Tag A Push");

        mockMvc.perform(post("/api/rivals/contacts/{id}/block", sam.ownerId()).with(alex.login()).with(csrf())).andExpect(status().isNoContent());
        assertThat(entries(alex, null)).isEmpty();
        assertThat(list(contacts(sam).get("rivals"))).isEmpty();
        assertThat(dispatcher.deliveryStatus(samStart, alex.ownerId())).isEmpty();
        assertThat(access.canRead(alex.ownerId(), sam.ownerId())).isFalse();
        assertThat(jdbc.queryForObject("select status from rival_connection where blocked_by = ?", String.class, alex.ownerId())).isEqualTo(RivalConnectionStore.BLOCKED);

        // Liste der Blockierten nur für die blockierende Person; Sam kann nicht freigeben
        JsonNode blocked = json.readTree(mockMvc.perform(get("/api/rivals/blocked").with(alex.login())).andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
        assertThat(blocked).singleElement().satisfies(row -> assertThat(row.get("name").asString()).isEqualTo("Sam"));
        assertThat(json.readTree(mockMvc.perform(get("/api/rivals/blocked").with(sam.login())).andReturn().getResponse().getContentAsString())).isEmpty();
        mockMvc.perform(delete("/api/rivals/blocked/{id}", alex.ownerId()).with(sam.login()).with(csrf())).andExpect(status().isNotFound());
        assertThat(json.readTree(mockMvc.perform(get("/api/rivals").with(alex.login())).andReturn().getResponse().getContentAsString()).get("blocked").asInt()).isOne();

        // Freigeben: Sperre weg, aber keine Verbindung
        mockMvc.perform(delete("/api/rivals/blocked/{id}", sam.ownerId()).with(alex.login()).with(csrf())).andExpect(status().isNoContent());
        assertThat(jdbc.queryForObject("select count(*) from rival_connection where person_a in (?, ?)", Long.class, alex.ownerId(), sam.ownerId())).isZero();
    }

    @Test
    void mutingOnlySilencesTheOwnNotificationsAndGoesThroughTheQueue() throws Exception {
        TestUser alex = rival("Alex");
        TestUser sam = rival("Sam");
        TestUser third = rival("Third");
        connect(alex, sam);

        JsonNode result = sync(alex, op("rival-mute", sam.ownerId(), "UPDATE", Map.of("muted", true)));
        assertThat(result.get("status").asString()).isEqualTo("APPLIED");
        assertThat(result.get("server").get("muted").asBoolean()).isTrue();
        assertThat(list(contacts(alex).get("rivals")).getFirst().get("muted").asBoolean()).isTrue();
        assertThat(list(contacts(sam).get("rivals")).getFirst().get("muted").asBoolean()).as("Sam erfährt nichts").isFalse();

        UUID samStart = start(sam, "Tag A Push");
        UUID alexStart = start(alex, "Tag B Pull");
        assertThat(dispatcher.deliveryStatus(samStart, alex.ownerId())).contains(DeliveryStatus.MUTED);
        assertThat(dispatcher.deliveryStatus(alexStart, sam.ownerId())).as("ohne Wirkung auf den Absender").isNotEqualTo(java.util.Optional.of(DeliveryStatus.MUTED));
        assertThat(entries(alex, sam)).as("weiter im Verlauf").hasSize(2);

        // Ohne Verbindung verworfen, unbekannte Felder abgelehnt
        assertThat(sync(alex, op("rival-mute", third.ownerId(), "UPDATE", Map.of("muted", true))).get("status").asString()).isEqualTo("DISCARDED");
        assertThat(sync(alex, op("rival-mute", sam.ownerId(), "UPDATE", Map.of("muted", true, "x", 1))).get("status").asString()).isEqualTo("REJECTED");

        // Lesestand über das Profil, nur vorwärts
        Instant read = Instant.now().truncatedTo(ChronoUnit.MILLIS);
        assertThat(sync(alex, op("rival-profile", alex.ownerId(), "UPDATE", Map.of("readAt", read.toString()))).get("status").asString()).isEqualTo("APPLIED");
        sync(alex, op("rival-profile", alex.ownerId(), "UPDATE", Map.of("readAt", read.minusSeconds(60).toString())));
        assertThat(jdbc.queryForObject("select read_at from rival_profile where id = ?", java.sql.Timestamp.class, alex.ownerId()).toInstant()).isEqualTo(read);
    }

    @Test
    void reportsReachTheAdministrationWithoutRevealingTheReporter(CapturedOutput output) throws Exception {
        TestUser alex = rival("Alex");
        TestUser sam = rival("Sam");
        TestUser third = rival("Third");
        connect(alex, sam);

        report(alex, sam, Map.of("reason", "reactions", "note", "Geheime Beschreibung", "end", false)).andExpect(status().isNoContent());
        assertThat(jdbc.queryForObject("select count(*) from rival_report where reported_id = ? and reporter_id = ? and status = 'open'", Long.class, sam.ownerId(), alex.ownerId())).isOne();
        assertThat(list(contacts(alex).get("rivals"))).as("ohne Beenden bleibt die Verbindung").hasSize(1);
        // Sam sieht in keiner Antwort, wer gemeldet hat
        assertThat(contacts(sam).toString()).doesNotContain("report", "Geheime");

        report(alex, sam, Map.of("reason", "unwanted", "end", true)).andExpect(status().isNoContent());
        assertThat(list(contacts(alex).get("rivals"))).isEmpty();
        assertThat(jdbc.queryForObject("select ended from rival_report where reason = 'unwanted' and reporter_id = ?", Boolean.class, alex.ownerId())).isTrue();

        report(third, sam, Map.of("reason", "other")).andExpect(status().isNotFound());
        report(alex, third, Map.of("reason", "nonsense")).andExpect(status().isBadRequest());
        assertThat(output.getAll()).doesNotContain("Geheime Beschreibung");

    }

    // --- Hilfen ---

    private JsonNode contacts(TestUser user) throws Exception {
        return json.readTree(mockMvc.perform(get("/api/rivals/contacts").with(user.login())).andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
    }

    private List<JsonNode> entries(TestUser user, TestUser rival) throws Exception {
        var request = get("/api/rivals/history").with(user.login());
        if (rival != null) {
            request = request.param("rival", rival.ownerId().toString());
        }
        return list(json.readTree(mockMvc.perform(request).andExpect(status().isOk()).andReturn().getResponse().getContentAsString()).get("entries"));
    }

    private static List<JsonNode> list(JsonNode array) {
        List<JsonNode> result = new ArrayList<>();
        array.forEach(result::add);
        return result;
    }

    private org.springframework.test.web.servlet.ResultActions report(TestUser user, TestUser reported, Map<String, Object> body) throws Exception {
        return mockMvc.perform(
            post("/api/rivals/contacts/{id}/report", reported.ownerId()).with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(body))
        );
    }

    private void react(TestUser user, UUID event, UUID template) throws Exception {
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

    /** Training mit sechs Übungen gestartet; die Mitteilung. */
    private UUID start(TestUser user, String plan) {
        UUID workout = UUID.randomUUID();
        transactions.executeWithoutResult(status -> rivalEvents.onStarted(new WorkoutStarted(user.ownerId(), workout, null, plan, 6, Instant.now())));
        return jdbc.queryForObject("select id from rival_event where owner_id = ? and workout_id = ?", UUID.class, user.ownerId(), workout);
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
            "insert into rival_connection (id, person_a, person_b, status, connected_at, created_at, updated_at) values (?, ?, ?, 'confirmed', now() - interval '1 day', now(), now())",
            UUID.randomUUID(),
            pair[0],
            pair[1]
        );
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
}
