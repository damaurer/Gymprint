package app.gymprint.rival;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.account.data.UserDataRegistry;
import app.gymprint.notification.FakePushService;
import app.gymprint.retention.RetentionJob;
import app.gymprint.retention.RetentionPolicy.Cadence;
import app.gymprint.rival.service.RivalStatus;
import app.gymprint.test.TestUser;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;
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
import tools.jackson.databind.JsonNode;

/**
 * Datenschutzpflichten des Kontrahenten-Modus (#122, FA-RIVAL-02, FA-RIVAL-24, NFA-14, E-71): Aufbewahrung, Widerruf
 * und Kontolöschung aus Sicht beider Seiten, Export, Push-Nutzlasten auf dem Sperrbildschirm und Protokolle.
 */
@ExtendWith(OutputCaptureExtension.class)
class RivalPrivacyIT extends AbstractRivalPrivacyIT {

    private static FakePushService pushService;

    @Autowired
    private RetentionJob retention;

    @Autowired
    private MeterRegistry meters;

    @Autowired
    private UserDataRegistry registry;

    @BeforeAll
    static void startPushService() throws Exception {
        pushService = new FakePushService();
    }

    @AfterAll
    static void stopPushService() {
        pushService.close();
    }

    @Test
    void messagesAndReactionsGoAfterNinetyDaysAndTheDeliveryProtocolAfterSeven() throws Exception {
        TestUser alex = rival("Alex");
        TestUser sam = rival("Sam");
        connect(alex, sam);
        UUID old = start(alex, "Alt");
        UUID week = start(alex, "Woche");
        UUID fresh = start(alex, "Heute");
        react(sam, old);
        react(sam, week);
        react(sam, fresh);
        // 91 Tage bzw. 8 Tage alt (Ereignis, Zustellung und Reaktion)
        for (Object[] age : List.of(new Object[] { old, "91 days" }, new Object[] { week, "8 days" })) {
            String interval = (String) age[1];
            jdbc.update("update rival_event set created_at = now() - interval '" + interval + "', occurred_at = now() - interval '" + interval + "' where id = ?", age[0]);
            jdbc.update("update rival_delivery set created_at = now() - interval '" + interval + "' where event_id = ?", age[0]);
            jdbc.update("update rival_reaction set reacted_at = now() - interval '" + interval + "' where event_id = ?", age[0]);
        }
        double events = meters.counter("gymprint.rival.retention", "kind", "event").count();
        double reactions = meters.counter("gymprint.rival.retention", "kind", "reaction").count();
        double protocols = meters.counter("gymprint.rival.retention", "kind", "protocol").count();

        retention.run(Cadence.DAILY);

        // Nach 90 Tagen alles weg
        assertThat(count("select count(*) from rival_event where id = ?", old)).isZero();
        assertThat(count("select count(*) from rival_delivery where event_id = ?", old)).isZero();
        assertThat(count("select count(*) from rival_reaction where event_id = ?", old)).isZero();
        // Nach 7 Tagen nur noch Verlauf: Zustand und Zeitpunkte des Sendens sind verworfen
        assertThat(jdbc.queryForMap("select status, claimed_at, sent_at from rival_delivery where event_id = ?", week)).containsEntry("status", "archived").containsEntry("claimed_at", null).containsEntry(
            "sent_at",
            null
        );
        assertThat(jdbc.queryForMap("select status, claimed_at, sent_at from rival_reaction where event_id = ?", week)).containsEntry("status", "archived").containsEntry("sent_at", null);
        assertThat(jdbc.queryForObject("select status from rival_delivery where event_id = ?", String.class, fresh)).isNotEqualTo("archived");
        assertThat(jdbc.queryForObject("select status from rival_reaction where event_id = ?", String.class, fresh)).isNotEqualTo("archived");
        assertThat(history(sam).stream().map(entry -> entry.get("id").asString())).containsExactlyInAnyOrder(week.toString(), fresh.toString());
        assertThat(history(alex).stream().filter(entry -> entry.get("id").asString().equals(week.toString())).findFirst().orElseThrow().get("reactions")).hasSize(1);
        // Metrik der gelöschten Einträge
        assertThat(meters.counter("gymprint.rival.retention", "kind", "event").count()).isGreaterThanOrEqualTo(events + 1);
        assertThat(meters.counter("gymprint.rival.retention", "kind", "reaction").count()).isGreaterThanOrEqualTo(reactions + 1);
        assertThat(meters.counter("gymprint.rival.retention", "kind", "protocol").count()).isGreaterThanOrEqualTo(protocols + 2);
        // Ein zweiter Lauf ändert nichts mehr an diesen Zeilen
        retention.run(Cadence.DAILY);
        assertThat(count("select count(*) from rival_delivery where event_id = ?", week)).isOne();
    }

    @Test
    void revokingRemovesOwnMessagesAndReactionsOnBothSidesButKeepsBlocks() throws Exception {
        TestUser alex = rival("Alex");
        TestUser sam = rival("Sam");
        TestUser kim = rival("Kim");
        TestUser blocked = rival("Blocked");
        connect(alex, sam);
        connect(alex, kim);
        connect(alex, blocked);
        block(alex, blocked);
        UUID alexStart = start(alex, "Tag A");
        UUID samStart = start(sam, "Tag S");
        react(alex, samStart);
        react(sam, alexStart);
        // Vorher: beide Seiten sehen einander
        assertThat(history(sam)).extracting(entry -> entry.get("sender").asString()).contains("Alex");
        assertThat(reactionsOn(sam, samStart)).extracting(line -> line.get("name").asString()).containsExactly("Alex");
        assertThat(contacts(sam)).extracting(contact -> contact.get("name").asString()).contains("Alex");

        revoke(alex);

        // Sicht der Kontrahenten: keine Mitteilung, keine Reaktion, keine Verbindung von Alex
        for (TestUser other : List.of(sam, kim)) {
            assertThat(history(other)).noneSatisfy(entry -> assertThat(entry.get("senderId").asString()).isEqualTo(alex.ownerId().toString()));
            assertThat(contacts(other)).noneSatisfy(contact -> assertThat(contact.get("id").asString()).isEqualTo(alex.ownerId().toString()));
            mockMvc.perform(get("/api/rivals/contacts/{id}", alex.ownerId()).with(other.login())).andExpect(status().isNotFound());
        }
        assertThat(reactionsOn(sam, samStart)).isEmpty();
        assertThat(count("select count(*) from rival_event where owner_id = ?", alex.ownerId())).isZero();
        assertThat(count("select count(*) from rival_reaction where owner_id = ?", alex.ownerId())).isZero();
        // Sams eigene Reaktion auf Alex' Mitteilung ging mit der Mitteilung
        assertThat(count("select count(*) from rival_reaction where owner_id = ?", sam.ownerId())).isZero();
        assertThat(count("select count(*) from rival_connection where status = 'confirmed' and (person_a = ? or person_b = ?)", alex.ownerId(), alex.ownerId())).isZero();

        // Sicht von Alex: Modus ohne Einwilligung; nach neuer Zustimmung leer, die Sperre bleibt
        assertThat(access.status(alex.ownerId())).isEqualTo(RivalStatus.NONE);
        mockMvc.perform(get("/api/rivals/history").with(alex.login())).andExpect(status().isForbidden());
        mockMvc
            .perform(
                post("/api/rivals/consent")
                    .with(alex.login())
                    .with(csrf())
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(json.writeValueAsString(Map.of("version", access.consentVersion(), "shareValues", true)))
            )
            .andExpect(status().isOk());
        assertThat(contacts(alex)).isEmpty();
        assertThat(history(alex)).isEmpty();
        JsonNode blockedList = read(mockMvc.perform(get("/api/rivals/blocked").with(alex.login())).andExpect(status().isOk()).andReturn());
        assertThat(blockedList).extracting(entry -> entry.get("name").asString()).containsExactly("Blocked");
    }

    @Test
    void deletingTheAccountClearsBothSidesAndKeepsReportsWithoutThePerson() throws Exception {
        TestUser alex = rival("Alex");
        TestUser sam = rival("Sam");
        TestUser blocker = rival("Blocker");
        TestUser blockedByAlex = rival("Blockiert");
        TestUser admin = newUser();
        connect(alex, sam);
        connect(alex, blocker);
        connect(alex, blockedByAlex);
        UUID alexStart = start(alex, "Tag A");
        UUID samStart = start(sam, "Tag S");
        react(alex, samStart);
        react(sam, alexStart);
        report(sam, alex, "Name passt nicht");
        report(alex, sam, "Komische Reaktionen");
        block(blocker, alex);
        block(alex, blockedByAlex);
        // Eine schon bearbeitete Meldung über Alex behält ihr Ergebnis
        UUID earlier = UUID.randomUUID();
        jdbc.update(
            "insert into rival_report (id, reporter_id, reported_id, reason, ended, status, result, created_at, resolved_at) values (?, ?, ?, 'other', false, 'done', 'Verwarnt', now() - interval '1 day', now())",
            earlier,
            blocker.ownerId(),
            alex.ownerId()
        );
        UUID aboutAlex = jdbc.queryForObject("select id from rival_report where reported_id = ? and status = 'open'", UUID.class, alex.ownerId());
        UUID byAlex = jdbc.queryForObject("select id from rival_report where reporter_id = ?", UUID.class, alex.ownerId());

        transactions.executeWithoutResult(status -> registry.deleteAll(alex.ownerId()));

        // Profil, Verbindungen und Sperren in beide Richtungen sind weg
        assertThat(count("select count(*) from rival_profile where id = ?", alex.ownerId())).isZero();
        assertThat(count("select count(*) from rival_connection where person_a = ? or person_b = ? or blocked_by = ?", alex.ownerId(), alex.ownerId(), alex.ownerId())).isZero();
        assertThat(read(mockMvc.perform(get("/api/rivals/blocked").with(blocker.login())).andExpect(status().isOk()).andReturn())).isEmpty();
        // Bei Sam: keine Mitteilung, keine Reaktion von Alex
        assertThat(history(sam)).noneSatisfy(entry -> assertThat(entry.get("senderId").asString()).isEqualTo(alex.ownerId().toString()));
        assertThat(reactionsOn(sam, samStart)).isEmpty();
        assertThat(contacts(sam)).isEmpty();
        // Meldungen: offene über Alex geschlossen ohne Person, frühere mit Ergebnis, eigene ohne meldende Person
        assertThat(jdbc.queryForMap("select status, closure, reported_id, reporter_id from rival_report where id = ?", aboutAlex))
            .containsEntry("status", "done")
            .containsEntry("closure", "account_deleted")
            .containsEntry("reported_id", null)
            .containsEntry("reporter_id", sam.ownerId());
        assertThat(jdbc.queryForMap("select status, result, reported_id from rival_report where id = ?", earlier)).containsEntry("status", "done").containsEntry("result", "Verwarnt").containsEntry(
            "reported_id",
            null
        );
        assertThat(jdbc.queryForMap("select status, reporter_id from rival_report where id = ?", byAlex)).containsEntry("status", "open").containsEntry("reporter_id", null);
        // Die Administration zeigt sie ohne Nummer der gelöschten Person
        JsonNode closed = read(mockMvc.perform(get("/api/admin/rivals/reports/{id}", aboutAlex).with(admin(admin))).andExpect(status().isOk()).andReturn());
        assertThat(closed.get("closure").asString()).isEqualTo("account_deleted");
        assertThat(closed.get("reported").get("number").isNull()).isTrue();
        assertThat(closed.get("result").isNull()).isTrue();
        mockMvc.perform(post("/api/admin/rivals/reports/{id}/exclude", aboutAlex).with(admin(admin)).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"reason\":\"x\"}")).andExpect(
            status().isConflict()
        );
        JsonNode reports = read(mockMvc.perform(get("/api/admin/rivals/reports").with(admin(admin))).andExpect(status().isOk()).andReturn());
        assertThat(reports.toString()).doesNotContain(alex.ownerId().toString());
        // Export der meldenden Person: Name der gelöschten Person leer
        JsonNode samExport = export(sam);
        assertThat(samExport.get("rivalReport")).anySatisfy(record -> assertThat(record.get("reportedName").isNull()).isTrue());
    }

    @Test
    void theExportHoldsRivalNamesOwnMessagesAndOwnReactionsButNothingFromOthers() throws Exception {
        int n = ThreadLocalRandom.current().nextInt(100_000, 999_999);
        TestUser alex = rival("Alex" + n);
        TestUser sam = rival("Sam" + n);
        TestUser kim = rival("Kim" + n);
        connect(alex, sam);
        connect(alex, kim);
        UUID own = start(alex, "Eigentag" + n);
        record(alex, "Eigencurl" + n, "105.5");
        UUID samStart = start(sam, "Fremdtag" + n);
        start(kim, "Kimtag" + n);
        react(alex, samStart);
        react(sam, own);

        JsonNode rival = export(alex);

        assertThat(rival.get("rivalConnection")).extracting(entry -> entry.get("name").asString()).containsExactlyInAnyOrder("Sam" + n, "Kim" + n);
        assertThat(rival.get("rivalEvent")).hasSize(2);
        assertThat(rival.get("rivalEvent").toString()).contains("Eigentag" + n, "Eigencurl" + n, "105.5");
        assertThat(rival.get("rivalReaction")).singleElement().satisfies(reaction -> assertThat(reaction.get("kind").asString()).isEqualTo("started"));
        // Nichts von anderen: weder ihre Mitteilungen noch Sams Reaktion auf die eigene
        String whole = mockMvc.perform(get("/api/account/export").with(alex.login())).andExpect(status().isOk()).andReturn().getResponse().getContentAsString(java.nio.charset.StandardCharsets.UTF_8);
        assertThat(whole).doesNotContain("Fremdtag" + n, "Kimtag" + n);
        String samReaction = jdbc.queryForObject("select text_de from rival_reaction where owner_id = ?", String.class, sam.ownerId());
        String alexReaction = jdbc.queryForObject("select text_de from rival_reaction where owner_id = ?", String.class, alex.ownerId());
        assertThat(rival.get("rivalReaction").get(0).get("textDe").asString()).isEqualTo(alexReaction);
        assertThat(rival.get("rivalReaction").toString()).doesNotContain("Sam" + n);
        assertThat(samReaction).isNotNull();
    }

    @Test
    void lockScreenPayloadsCarryOnlyNameOccasionExerciseAndValue() throws Exception {
        TestUser alex = rival("Alex Sperr");
        TestUser sam = rival("Sam Sperr");
        TestUser hidden = rival("Hidden Sperr");
        connect(alex, sam);
        connect(alex, hidden);
        sex(alex, "female");
        jdbc.update("update rival_profile set hide_details = true where id = ?", hidden.ownerId());
        Device samPhone = register(sam, pushService);
        Device hiddenPhone = register(hidden, pushService);
        Device alexPhone = register(alex, pushService);

        start(alex, "Tag B Pull");
        // Beide Mitteilungen werden nebenläufig zugestellt; erst den Start abwarten, damit die Reihenfolge feststeht
        Awaitility.await().atMost(5, TimeUnit.SECONDS).until(() -> pushService.receivedFor(samPhone.name()).size() == 1 && pushService.receivedFor(hiddenPhone.name()).size() == 1);
        UUID record = record(alex, "Kreuzheben", "142.5");
        Awaitility.await().atMost(5, TimeUnit.SECONDS).until(() -> pushService.receivedFor(samPhone.name()).size() == 2 && pushService.receivedFor(hiddenPhone.name()).size() == 2);
        react(sam, record);
        Awaitility.await().atMost(5, TimeUnit.SECONDS).until(() -> pushService.receivedFor(alexPhone.name()).size() == 1);

        List<JsonNode> shown = payloads(samPhone);
        assertThat(shown.get(0).get("title").asString()).isEqualTo("Alex Sperr");
        assertThat(shown.get(0).get("body").asString()).contains("Tag B Pull");
        assertThat(shown.get(1).get("body").asString()).contains("Bankdrücken LH", "142,5 kg × 5");
        List<JsonNode> masked = payloads(hiddenPhone);
        for (JsonNode payload : masked) {
            assertThat(payload.get("title").asString()).isEqualTo("Gymprint");
            assertThat(payload.get("body").asString()).isEqualTo("Neues von einem Kontrahenten");
            assertThat(payload.toString()).doesNotContain("Alex", "Tag B Pull", "Bankdrücken", "142");
        }
        JsonNode reaction = payloads(alexPhone).getFirst();
        assertThat(reaction.get("title").asString()).contains("Sam Sperr");
        List<JsonNode> all = new ArrayList<>(shown);
        all.addAll(masked);
        all.add(reaction);
        for (JsonNode payload : all) {
            // Nur bekannte Felder; nie Geschlecht, Gym, Dauer oder Ende eines Trainings
            assertThat(payload.propertyNames()).isSubsetOf(Set.of("kind", "title", "body", "url", "tag", "event", "eventId", "actions", "renotify", "silent", "timestamp", "data"));
            assertThat(payload.toString().toLowerCase(java.util.Locale.ROOT).replace("gymprint", "")).doesNotContain("female", "\"sex\"", "gym", "duration", "dauer", "ended", "minuten");
        }
    }

    @Test
    void namesContentsAndTokensNeverReachTheLogs(CapturedOutput output) throws Exception {
        int n = ThreadLocalRandom.current().nextInt(100_000, 999_999);
        TestUser alex = rival("Logalex" + n);
        TestUser sam = rival("Logsam" + n);
        // Kopplung: Token und Zahlencode nur im Body
        JsonNode display = read(mockMvc.perform(post("/api/rivals/pairing/displays").with(alex.login()).with(csrf())).andExpect(status().isOk()).andReturn());
        String token = display.get("token").asString();
        String code = display.get("code").asString();
        JsonNode scanned = read(
            mockMvc
                .perform(post("/api/rivals/pairing/redeem").with(sam.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(Map.of("token", token))))
                .andExpect(status().isOk())
                .andReturn()
        );
        UUID pairing = UUID.fromString(scanned.get("pairingId").asString());
        mockMvc.perform(post("/api/rivals/pairing/{id}/confirm", pairing).with(alex.login()).with(csrf())).andExpect(status().is2xxSuccessful());
        mockMvc.perform(post("/api/rivals/pairing/{id}/confirm", pairing).with(sam.login()).with(csrf())).andExpect(status().is2xxSuccessful());
        UUID alexStart = start(alex, "Logtag" + n);
        record(alex, "Logcurl" + n, "117.5");
        react(sam, alexStart);
        String reaction = jdbc.queryForObject("select text_de from rival_reaction where owner_id = ?", String.class, sam.ownerId());
        report(sam, alex, "Lognotiz" + n);
        history(sam);
        contacts(sam);
        revoke(alex);
        transactions.executeWithoutResult(status -> registry.deleteAll(sam.ownerId()));

        String logs = output.getAll();
        assertThat(logs).contains("Einwilligung in den Kontrahenten-Modus widerrufen");
        assertThat(logs).doesNotContain("Logalex" + n, "Logsam" + n, "Logtag" + n, "Logcurl" + n, "117.5", "117,5", "Lognotiz" + n, token, code, reaction);
    }

    private List<JsonNode> payloads(Device device) throws Exception {
        List<JsonNode> result = new ArrayList<>();
        for (FakePushService.Received received : pushService.receivedFor(device.name())) {
            result.add(json.readTree(device.decrypt(received.body())));
        }
        return result;
    }

    private List<JsonNode> reactionsOn(TestUser user, UUID event) throws Exception {
        for (JsonNode entry : history(user)) {
            if (entry.get("id").asString().equals(event.toString())) {
                List<JsonNode> lines = new ArrayList<>();
                entry.get("reactions").forEach(lines::add);
                return lines;
            }
        }
        return List.of();
    }

    private JsonNode export(TestUser user) throws Exception {
        String body = mockMvc.perform(get("/api/account/export").with(user.login())).andExpect(status().isOk()).andReturn().getResponse().getContentAsString(java.nio.charset.StandardCharsets.UTF_8);
        return json.readTree(body).get("sections").get("rival");
    }
}
