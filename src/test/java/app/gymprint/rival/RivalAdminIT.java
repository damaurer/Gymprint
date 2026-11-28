package app.gymprint.rival;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.oidcLogin;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.admin.service.KpiService;
import app.gymprint.rival.repository.RivalConnectionStore;
import app.gymprint.rival.service.RivalAccessPolicy;
import app.gymprint.rival.service.RivalAnomalyJob;
import app.gymprint.rival.service.RivalEventService;
import app.gymprint.rival.service.RivalStatus;
import app.gymprint.security.AuthoritiesConstants;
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
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.test.web.servlet.request.RequestPostProcessor;
import org.springframework.transaction.support.TransactionTemplate;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Akzeptanzkriterien aus #121: Vorlagen pflegen (alle sechs Fassungen Pflicht, Reihenfolge bestimmt die Aktionen,
 * deaktiviert bleibt in alten Reaktionen lesbar, je Anlass eine aktiv, verwendete nicht löschbar), Meldungen nur mit
 * Nummern und ohne Verlauf, automatische Meldung bei vielen Verbindungen und Reaktionen, befristeter und dauerhafter
 * Ausschluss (Kontrahenten sehen „pausiert“), einstellbare Höchstzahl, Kennzahlen ohne Personenbezug, Protokoll.
 *
 * <p>Die Vorlagen sind global; jeder Test stellt den Grundbestand am Ende wieder her, damit andere Tests (vier aktive
 * je Anlass in fester Reihenfolge) unberührt bleiben.
 */
@ExtendWith(OutputCaptureExtension.class)
class RivalAdminIT extends AbstractRepositoryIT {

    private static final UUID GOOD_LUCK = UUID.fromString("5a1c0001-0000-4000-8000-000000000001");

    @Autowired
    private JsonMapper json;

    @Autowired
    private JdbcTemplate jdbc;

    @Autowired
    private RivalAccessPolicy access;

    @Autowired
    private RivalEventService rivalEvents;

    @Autowired
    private RivalAnomalyJob anomalies;

    @Autowired
    private KpiService kpis;

    @Autowired
    private TransactionTemplate transactions;

    private final List<UUID> createdTemplates = new ArrayList<>();

    @AfterEach
    void restoreTemplatesAndSettings() {
        // Grundbestand: vier aktive je Anlass in ihrer Reihenfolge; neue Vorlagen aus, ans Ende (verwendete lassen sich nicht löschen)
        jdbc.update("update rival_reaction_template set active = true, position = cast(right(cast(id as varchar), 1) as integer) where cast(id as varchar) like '5a1c000%'");
        for (UUID id : createdTemplates) {
            jdbc.update("update rival_reaction_template set active = false, position = 100 where id = ?", id);
        }
        jdbc.update("update rival_setting set max_rivals = null");
    }

    @Test
    void templatesAreMaintainedSortedAndKeptForOldReactions(CapturedOutput output) throws Exception {
        TestUser admin = newUser();
        mockMvc.perform(get("/api/admin/rivals/reaction-templates").with(admin.login())).andExpect(status().isForbidden());
        mockMvc.perform(get("/api/admin/overview").with(admin(admin))).andExpect(jsonPath("$.areas[?(@.key == 'reactions')]").exists());

        JsonNode overview = read(mockMvc.perform(get("/api/admin/rivals/reaction-templates").with(admin(admin))).andExpect(status().isOk()));
        assertThat(overview.get("pushFormat").get("de").asString()).isEqualTo("reagiert: {0}");
        assertThat(overview.get("pushFormat").get("en").asString()).isEqualTo("reacted: {0}");
        assertThat(overview.get("notificationActions").asInt()).isEqualTo(2);
        List<JsonNode> started = list(overview.get("templates")).stream().filter(t -> t.get("occasion").asString().equals("started")).toList();
        assertThat(started).hasSizeGreaterThanOrEqualTo(4);
        assertThat(started.getFirst().get("id").asString()).isEqualTo(GOOD_LUCK.toString());

        // Alle sechs Fassungen sind Pflicht
        Map<String, Object> texts = texts("Stark gemacht!", "Stark gemacht, Kämpferin!", "Stark gemacht, Kämpfer!", "Well done!", "Well done, queen!", "Well done, king!");
        Map<String, Object> incomplete = new LinkedHashMap<>(texts);
        incomplete.put("deFemale", " ");
        create(admin, Map.of("occasion", "started", "emoji", "💥", "active", true, "texts", incomplete))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.errorKey").value("error.rival.templateInvalid"))
            .andExpect(jsonPath("$.field").value("deFemale"));
        Map<String, Object> tooLong = new LinkedHashMap<>(texts);
        tooLong.put("enMale", "x".repeat(121));
        create(admin, Map.of("occasion", "started", "active", true, "texts", tooLong)).andExpect(jsonPath("$.field").value("enMale"));
        create(admin, Map.of("occasion", "unknown", "active", true, "texts", texts)).andExpect(status().isBadRequest());

        JsonNode created = read(create(admin, Map.of("occasion", "started", "emoji", "💥", "active", true, "texts", texts)).andExpect(status().isCreated()));
        UUID fresh = UUID.fromString(created.get("id").asString());
        createdTemplates.add(fresh);
        assertThat(created.get("position").asInt()).isGreaterThan(started.getLast().get("position").asInt());
        assertThat(created.get("used").asBoolean()).isFalse();

        // Reihenfolge: die neue nach vorn; die ersten beiden aktiven erscheinen als Aktionen in der Benachrichtigung
        List<String> order = new ArrayList<>();
        order.add(fresh.toString());
        started.forEach(t -> order.add(t.get("id").asString()));
        mockMvc
            .perform(put("/api/admin/rivals/reaction-templates/order").with(admin(admin)).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(Map.of("occasion", "started", "ids", order.subList(0, 2)))))
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.errorKey").value("error.rival.templateOrder"));
        mockMvc
            .perform(put("/api/admin/rivals/reaction-templates/order").with(admin(admin)).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(Map.of("occasion", "started", "ids", order))))
            .andExpect(status().isOk());

        TestUser alex = rival("Alex Admintest");
        TestUser sam = rival("Sam Admintest");
        connect(alex, sam);
        UUID event = start(alex);
        JsonNode options = read(mockMvc.perform(get("/api/rivals/events/{id}/reaction-options", event).with(sam.login())).andExpect(status().isOk()));
        assertThat(options.get("options").get(0).get("templateId").asString()).isEqualTo(fresh.toString());
        assertThat(options.get("options").get(0).get("text").asString()).isEqualTo("Stark gemacht!");
        assertThat(options.get("options").get(1).get("templateId").asString()).isEqualTo(GOOD_LUCK.toString());

        // Reagieren, dann abschalten: die Reaktion bleibt lesbar, die Vorlage verschwindet aus der Auswahl
        mockMvc
            .perform(put("/api/rivals/events/{id}/reaction", event).with(sam.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(Map.of("templateId", fresh))))
            .andExpect(status().isOk());
        JsonNode template = templates(admin).stream().filter(t -> t.get("id").asString().equals(fresh.toString())).findFirst().orElseThrow();
        assertThat(template.get("used").asBoolean()).isTrue();
        update(admin, fresh, Map.of("version", template.get("version").asLong(), "emoji", "💥", "active", false, "texts", texts)).andExpect(status().isOk());
        update(admin, fresh, Map.of("version", template.get("version").asLong(), "emoji", "💥", "active", false, "texts", texts)).andExpect(status().isConflict());
        JsonNode history = read(mockMvc.perform(get("/api/rivals/history").with(alex.login())).andExpect(status().isOk()));
        assertThat(history.get("entries").get(0).get("reactions").get(0).get("text").asString()).isEqualTo("Stark gemacht!");
        JsonNode after = read(mockMvc.perform(get("/api/rivals/events/{id}/reaction-options", event).with(sam.login())).andExpect(status().isOk()));
        assertThat(list(after.get("options"))).extracting(o -> o.get("templateId").asString()).doesNotContain(fresh.toString());

        // Verwendete Vorlagen lassen sich nicht löschen, unbenutzte schon
        mockMvc.perform(delete("/api/admin/rivals/reaction-templates/{id}", fresh).with(admin(admin)).with(csrf())).andExpect(status().isConflict()).andExpect(jsonPath("$.errorKey").value("error.rival.templateInUse"));
        UUID unused = UUID.fromString(read(create(admin, Map.of("occasion", "record", "active", false, "texts", texts))).get("id").asString());
        mockMvc.perform(delete("/api/admin/rivals/reaction-templates/{id}", unused).with(admin(admin)).with(csrf())).andExpect(status().isNoContent());

        // Je Anlass bleibt mindestens eine aktiv
        List<JsonNode> active = templates(admin).stream().filter(t -> t.get("occasion").asString().equals("record") && t.get("active").asBoolean()).toList();
        for (JsonNode t : active.subList(0, active.size() - 1)) {
            update(admin, UUID.fromString(t.get("id").asString()), Map.of("version", t.get("version").asLong(), "active", false, "texts", texts(t))).andExpect(status().isOk());
        }
        JsonNode last = active.getLast();
        update(admin, UUID.fromString(last.get("id").asString()), Map.of("version", last.get("version").asLong(), "active", false, "texts", texts(last)))
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.errorKey").value("error.rival.templateLastActive"));

        // Protokoll ohne Texte
        List<String> actions = jdbc.queryForList("select action from admin_audit_event where target_type = 'rival_reaction_template' and actor_id = ?", String.class, admin.ownerId());
        assertThat(actions).contains("rival.template.create", "rival.template.reorder", "rival.template.update", "rival.template.delete");
        assertThat(jdbc.queryForList("select detail from admin_audit_event where actor_id = ?", String.class, admin.ownerId()).toString()).doesNotContain("Stark gemacht");
        assertThat(output.getOut()).doesNotContain("Stark gemacht");
    }

    @Test
    void reportsShowOnlyNumbersAndExclusionLooksPausedToRivals(CapturedOutput output) throws Exception {
        TestUser admin = newUser();
        TestUser alex = rival("Alex Meldetest");
        TestUser sam = rival("Sam Meldetest");
        connect(alex, sam);
        report(alex, sam, Map.of("reason", "unwanted", "note", "kennt mich nicht", "end", false)).andExpect(status().isNoContent());

        String body = mockMvc.perform(get("/api/admin/rivals/reports").with(admin(admin))).andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        assertThat(body).doesNotContain("Alex Meldetest", "Sam Meldetest", alex.ownerId().toString(), sam.ownerId().toString(), "\"history\"", "\"connections\"");
        JsonNode reports = json.readTree(body);
        JsonNode report = list(reports.get("open")).stream().filter(r -> "kennt mich nicht".equals(r.get("note").asString())).findFirst().orElseThrow();
        assertThat(report.get("reason").asString()).isEqualTo("unwanted");
        assertThat(report.get("source").asString()).isEqualTo("member");
        int alexNumber = report.get("reporter").asInt();
        int samNumber = report.get("reported").get("number").asInt();
        assertThat(alexNumber).isBetween(1000, 999_999).isNotEqualTo(samNumber);
        assertThat(report.get("reported").get("openReports").asInt()).isEqualTo(1);
        assertThat(reports.get("openCount").asLong()).isPositive();
        mockMvc.perform(get("/api/admin/overview").with(admin(admin))).andExpect(jsonPath("$.areas[?(@.key == 'rivalReports')].openItems").exists());
        mockMvc.perform(get("/api/admin/rivals/reports").with(alex.login())).andExpect(status().isForbidden());

        // Befristet ausschließen: Modus aus, Einschalten gesperrt, keine Mitteilungen, Kontrahent sieht nur „pausiert“
        UUID reportId = UUID.fromString(report.get("id").asString());
        mockMvc
            .perform(post("/api/admin/rivals/reports/{id}/exclude", reportId).with(admin(admin)).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(Map.of("reason", "Belästigung", "until", Instant.now().minusSeconds(60)))))
            .andExpect(status().isBadRequest());
        Instant until = Instant.now().plus(7, ChronoUnit.DAYS);
        JsonNode closed = read(
            mockMvc
                .perform(post("/api/admin/rivals/reports/{id}/exclude", reportId).with(admin(admin)).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(Map.of("reason", "Belästigung", "until", until))))
                .andExpect(status().isOk())
        );
        assertThat(closed.get("status").asString()).isEqualTo("done");
        assertThat(closed.get("reported").get("excluded").asBoolean()).isTrue();
        assertThat(access.status(sam.ownerId())).isEqualTo(RivalStatus.EXCLUDED);
        mockMvc
            .perform(post("/api/rivals/consent").with(sam.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(Map.of("version", access.consentVersion(), "shareValues", true))))
            .andExpect(status().isForbidden())
            .andExpect(jsonPath("$.errorKey").value("error.rival.excluded"));
        assertThat(sync(sam, Map.of("active", true)).get("errorKey").asString()).isEqualTo("error.rival.excluded");
        UUID workout = UUID.randomUUID();
        transactions.executeWithoutResult(s -> rivalEvents.onStarted(new WorkoutStarted(sam.ownerId(), workout, null, "Tag A", 4, Instant.now())));
        assertThat(jdbc.queryForObject("select count(*) from rival_event where owner_id = ?", Integer.class, sam.ownerId())).isZero();
        JsonNode contacts = read(mockMvc.perform(get("/api/rivals/contacts").with(alex.login())).andExpect(status().isOk()));
        assertThat(contacts.get("rivals").get(0).get("paused").asBoolean()).isTrue();
        assertThat(contacts.toString()).doesNotContain("excluded");
        JsonNode state = read(mockMvc.perform(get("/api/sync/snapshot").with(sam.login())).andExpect(status().isOk()));
        assertThat(state.toString()).contains("excludedUntil");

        List<JsonNode> exclusions = list(read(mockMvc.perform(get("/api/admin/rivals/exclusions").with(admin(admin))).andExpect(status().isOk())));
        assertThat(exclusions).anySatisfy(e -> {
            assertThat(e.get("number").asInt()).isEqualTo(samNumber);
            assertThat(e.get("reason").asString()).isEqualTo("Belästigung");
        });

        // Läuft die Frist ab, darf die Person wieder einschalten
        jdbc.update("update rival_profile set excluded_until = now() - interval '1 minute' where id = ?", sam.ownerId());
        assertThat(access.status(sam.ownerId())).isEqualTo(RivalStatus.PAUSED);
        assertThat(sync(sam, Map.of("active", true)).get("status").asString()).isEqualTo("APPLIED");
        assertThat(access.status(sam.ownerId())).isEqualTo(RivalStatus.ACTIVE);

        // Dauerhaft über die Nummer, dann aufheben: Modus bleibt aus, bis die Person einschaltet
        mockMvc
            .perform(post("/api/admin/rivals/exclusions").with(admin(admin)).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(Map.of("number", samNumber, "reason", "Wiederholt"))))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.until").isEmpty());
        assertThat(access.status(sam.ownerId())).isEqualTo(RivalStatus.EXCLUDED);
        mockMvc.perform(post("/api/admin/rivals/exclusions/{number}/lift", samNumber).with(admin(admin)).with(csrf())).andExpect(status().isNoContent());
        assertThat(access.status(sam.ownerId())).isEqualTo(RivalStatus.PAUSED);
        mockMvc.perform(post("/api/admin/rivals/exclusions/{number}/lift", 1).with(admin(admin)).with(csrf())).andExpect(status().isNotFound());

        // Meldung schließen mit Ergebnis
        report(sam, alex, Map.of("reason", "name", "end", false)).andExpect(status().isNoContent());
        JsonNode second = list(read(mockMvc.perform(get("/api/admin/rivals/reports").with(admin(admin)))).get("open")).stream().filter(r -> r.get("reporter").asInt() == samNumber).findFirst().orElseThrow();
        UUID secondId = UUID.fromString(second.get("id").asString());
        mockMvc.perform(post("/api/admin/rivals/reports/{id}/close", secondId).with(admin(admin)).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"result\":\" \"}")).andExpect(status().isBadRequest());
        mockMvc.perform(post("/api/admin/rivals/reports/{id}/close", secondId).with(admin(admin)).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"result\":\"Name stimmt\"}")).andExpect(status().isOk()).andExpect(jsonPath("$.status").value("done"));
        mockMvc
            .perform(post("/api/admin/rivals/reports/{id}/close", secondId).with(admin(admin)).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"result\":\"noch einmal\"}"))
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.errorKey").value("error.rival.reportClosed"));
        mockMvc.perform(get("/api/admin/rivals/reports/{id}", UUID.randomUUID()).with(admin(admin))).andExpect(status().isNotFound());

        List<String> actions = jdbc.queryForList("select action from admin_audit_event where actor_id = ?", String.class, admin.ownerId());
        assertThat(actions).contains("rival.exclude", "rival.exclusion.lift", "rival.report.close");
        assertThat(jdbc.queryForList("select detail from admin_audit_event where actor_id = ?", String.class, admin.ownerId()).toString()).doesNotContain(sam.ownerId().toString(), "Sam");
        assertThat(output.getOut()).doesNotContain("kennt mich nicht", "Belästigung", "Name stimmt");
    }

    @Test
    void theNightlyRunReportsManyConnectionsAndReactionsOnce() throws Exception {
        TestUser admin = newUser();
        UUID busy = newOwner();
        for (int i = 0; i < 50; i++) {
            UUID other = newOwner();
            UUID[] pair = RivalConnectionStore.order(busy, other);
            jdbc.update(
                "insert into rival_connection (id, person_a, person_b, status, connected_at, created_at, updated_at) values (?, ?, ?, 'confirmed', now() - interval '1 hour', now(), now())",
                UUID.randomUUID(),
                pair[0],
                pair[1]
            );
        }
        UUID chatty = newOwner();
        for (int i = 0; i < 100; i++) {
            jdbc.update("insert into rival_reaction_send (id, owner_id, sent_at) values (?, ?, now() - interval '2 hours')", UUID.randomUUID(), chatty);
        }

        anomalies.detect();
        anomalies.detect();

        assertThat(jdbc.queryForObject("select count(*) from rival_report where reported_id = ? and source = 'auto'", Integer.class, busy)).isEqualTo(1);
        assertThat(jdbc.queryForObject("select count(*) from rival_report where reported_id = ? and source = 'auto'", Integer.class, chatty)).isEqualTo(1);
        JsonNode reports = read(mockMvc.perform(get("/api/admin/rivals/reports").with(admin(admin))).andExpect(status().isOk()));
        JsonNode many = list(reports.get("open")).stream().filter(r -> r.get("reason").asString().equals("many_connections") && r.get("count").asInt() == 50).findFirst().orElseThrow();
        assertThat(many.get("source").asString()).isEqualTo("auto");
        assertThat(many.get("reporter").isNull()).isTrue();
        assertThat(many.get("limit").asInt()).isEqualTo(100);
        assertThat(many.get("days").asInt()).isEqualTo(2);
        assertThat(list(reports.get("open"))).anySatisfy(r -> {
            assertThat(r.get("reason").asString()).isEqualTo("many_reactions");
            assertThat(r.get("count").asInt()).isEqualTo(100);
        });
    }

    @Test
    void theMaximumIsAdjustableAndTheKpisHaveNoPerson() throws Exception {
        TestUser admin = newUser();
        JsonNode settings = read(mockMvc.perform(get("/api/admin/rivals/settings").with(admin(admin))).andExpect(status().isOk()));
        assertThat(settings.get("maxRivals").asInt()).isEqualTo(100);
        assertThat(settings.get("defaultMaxRivals").asInt()).isEqualTo(100);
        long version = settings.get("version").asLong();
        changeMax(admin, version, 0).andExpect(status().isBadRequest()).andExpect(jsonPath("$.field").value("maxRivals"));
        changeMax(admin, version, 1).andExpect(status().isOk()).andExpect(jsonPath("$.maxRivals").value(1)).andExpect(jsonPath("$.history[0].detail").value("maxRivals=100->1"));
        changeMax(admin, version, 2).andExpect(status().isConflict());

        // Wirkt beim nächsten Verbinden: wer schon einen hat, kann keinen weiteren verbinden; bestehende bleiben
        TestUser alex = rival("Alex Grenztest");
        TestUser sam = rival("Sam Grenztest");
        connect(alex, sam);
        JsonNode contacts = read(mockMvc.perform(get("/api/rivals/contacts").with(alex.login())).andExpect(status().isOk()));
        assertThat(contacts.get("max").asInt()).isEqualTo(1);
        assertThat(contacts.get("rivals")).hasSize(1);
        TestUser lea = rival("Lea Grenztest");
        String display = mockMvc.perform(post("/api/rivals/pairing/displays").with(lea.login()).with(csrf())).andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        String token = json.readTree(display).get("token").asString();
        mockMvc
            .perform(post("/api/rivals/pairing/redeem").with(alex.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(Map.of("token", token))))
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.errorKey").value("error.rival.limitReached"));

        java.lang.reflect.Field cached = KpiService.class.getDeclaredField("cached");
        cached.setAccessible(true);
        cached.set(kpis, null);
        String body = mockMvc.perform(get("/api/admin/kpis").with(admin(admin))).andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        JsonNode section = list(json.readTree(body).get("sections")).stream().filter(s -> s.get("key").asString().equals("rivals")).findFirst().orElseThrow();
        assertThat(list(section.get("tiles"))).extracting(t -> t.get("key").asString()).containsExactly("active_persons", "connections", "events_30d", "reactions_30d", "max_rivals");
        assertThat(list(section.get("series"))).extracting(s -> s.get("key").asString()).containsExactly("connections_daily", "events_daily", "reactions_daily");
        assertThat(body).doesNotContain(alex.ownerId().toString(), "Grenztest");
    }

    // --- Hilfen

    private ResultActions create(TestUser admin, Map<String, Object> body) throws Exception {
        return mockMvc.perform(post("/api/admin/rivals/reaction-templates").with(admin(admin)).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(body)));
    }

    private ResultActions update(TestUser admin, UUID id, Map<String, Object> body) throws Exception {
        return mockMvc.perform(put("/api/admin/rivals/reaction-templates/{id}", id).with(admin(admin)).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(body)));
    }

    private ResultActions changeMax(TestUser admin, long version, int max) throws Exception {
        return mockMvc.perform(put("/api/admin/rivals/settings").with(admin(admin)).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(Map.of("version", version, "maxRivals", max))));
    }

    private List<JsonNode> templates(TestUser admin) throws Exception {
        return list(read(mockMvc.perform(get("/api/admin/rivals/reaction-templates").with(admin(admin)))).get("templates"));
    }

    private static Map<String, Object> texts(String deNeutral, String deFemale, String deMale, String enNeutral, String enFemale, String enMale) {
        Map<String, Object> texts = new LinkedHashMap<>();
        texts.put("deNeutral", deNeutral);
        texts.put("deFemale", deFemale);
        texts.put("deMale", deMale);
        texts.put("enNeutral", enNeutral);
        texts.put("enFemale", enFemale);
        texts.put("enMale", enMale);
        return texts;
    }

    @SuppressWarnings("unchecked")
    private Map<String, Object> texts(JsonNode template) {
        return json.convertValue(template.get("texts"), Map.class);
    }

    private ResultActions report(TestUser user, TestUser reported, Map<String, Object> body) throws Exception {
        return mockMvc.perform(
            post("/api/rivals/contacts/{id}/report", reported.ownerId()).with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(body))
        );
    }

    private JsonNode sync(TestUser user, Map<String, Object> patch) throws Exception {
        Map<String, Object> op = new LinkedHashMap<>();
        op.put("idempotencyKey", UUID.randomUUID());
        op.put("entity", "rival-profile");
        op.put("id", user.ownerId());
        op.put("op", "UPDATE");
        op.put("patch", patch);
        op.put("clientTs", Instant.now());
        String body = mockMvc
            .perform(post("/api/sync/push").with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(Map.of("operations", List.of(op)))))
            .andExpect(status().isOk())
            .andReturn()
            .getResponse()
            .getContentAsString();
        return json.readTree(body).get("results").get(0);
    }

    private UUID start(TestUser user) {
        UUID workout = UUID.randomUUID();
        transactions.executeWithoutResult(s -> rivalEvents.onStarted(new WorkoutStarted(user.ownerId(), workout, null, "Tag A", 4, Instant.now())));
        return jdbc.queryForObject("select id from rival_event where owner_id = ? and workout_id = ?", UUID.class, user.ownerId(), workout);
    }

    private TestUser rival(String name) throws Exception {
        TestUser user = newUser();
        jdbc.update("update user_profile set display_name = ? where id = ?", name, user.ownerId());
        mockMvc
            .perform(post("/api/rivals/consent").with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(Map.of("version", access.consentVersion(), "shareValues", true))))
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

    private JsonNode read(ResultActions result) throws Exception {
        return json.readTree(result.andReturn().getResponse().getContentAsString());
    }

    private static List<JsonNode> list(JsonNode array) {
        List<JsonNode> result = new ArrayList<>();
        array.forEach(result::add);
        return result;
    }

    private static RequestPostProcessor admin(TestUser user) {
        return oidcLogin()
            .idToken(token -> token.subject(user.subject()).claim("preferred_username", "test-" + user.subject()))
            .authorities(new SimpleGrantedAuthority(AuthoritiesConstants.USER), new SimpleGrantedAuthority(AuthoritiesConstants.ADMIN));
    }
}
