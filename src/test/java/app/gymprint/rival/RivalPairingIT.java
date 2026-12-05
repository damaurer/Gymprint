package app.gymprint.rival;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.request;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.account.data.UserDataRegistry;
import app.gymprint.rival.repository.RivalConnectionStore;
import app.gymprint.rival.service.RivalAccessPolicy;
import app.gymprint.rival.service.RivalPairingNotice;
import app.gymprint.rival.service.RivalPairingService;
import app.gymprint.rival.service.RivalProperties;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.event.ApplicationEvents;
import org.springframework.test.context.event.RecordApplicationEvents;
import org.springframework.test.web.servlet.ResultActions;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Akzeptanzkriterien aus #116 (Server): Verbinden per QR-Token und Zahlencode bis zur gegenseitigen Verbindung, Gültigkeit
 * und einmalige Verwendung (Screenshot-Fall), Fristen, Ratenbegrenzung, Höchstzahl, Blockierung und Ausschluss ohne
 * Grund, Einwilligung, Zugriff Dritter und zwei gleichzeitige Vorgänge.
 */
@RecordApplicationEvents
@ExtendWith(OutputCaptureExtension.class)
class RivalPairingIT extends AbstractRepositoryIT {

    @Autowired
    private JsonMapper json;

    @Autowired
    private JdbcTemplate jdbc;

    @Autowired
    private RivalAccessPolicy access;

    @Autowired
    private RivalConnectionStore connections;

    @Autowired
    private RivalPairingService pairing;

    @Autowired
    private RivalProperties properties;

    @Autowired
    private UserDataRegistry registry;

    @Autowired
    private ApplicationEvents events;

    @Test
    void scanningAndConfirmingOnBothSidesCreatesExactlyOneMutualConnection(CapturedOutput output) throws Exception {
        TestUser alex = rival("Alex");
        TestUser sam = rival("Sam");

        JsonNode display = start(alex);
        String token = display.get("token").asString();
        String code = display.get("code").asString();
        assertThat(token).matches("[A-Za-z0-9_-]{22}");
        assertThat(code).matches("\\d{6}");
        // Gespeichert werden nur Prüfsummen
        assertThat(jdbc.queryForList("select value_hash from rival_pairing_token where owner_id = ?", String.class, alex.ownerId())).doesNotContain(token, code).contains(
            sha256("qr:" + token),
            sha256("code:" + code)
        );

        JsonNode scanned = json.readTree(redeem(sam, Map.of("token", token)).andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
        UUID pairingId = UUID.fromString(scanned.get("pairingId").asString());
        assertThat(scanned.get("name").asString()).isEqualTo("Alex");
        assertThat(scanned.get("role").asString()).isEqualTo("scanner");
        assertThat(scanned.get("state").asString()).isEqualTo("pending");
        Instant deadline = Instant.parse(scanned.get("confirmDeadline").asString());
        assertThat(Duration.between(Instant.now(), deadline)).isBetween(Duration.ofSeconds(100), Duration.ofSeconds(121));
        // Die zeigende Person erfährt über den Ereignisstrom, wer eingelöst hat
        assertThat(events.stream(RivalPairingNotice.class)).anySatisfy(notice -> {
            assertThat(notice.recipient()).isEqualTo(alex.ownerId());
            assertThat(notice.type()).isEqualTo(RivalPairingNotice.SCANNED);
            assertThat(notice.name()).isEqualTo("Sam");
        });
        mockMvc
            .perform(get("/api/rivals/pairing/{id}", pairingId).with(alex.login()))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.role").value("owner"))
            .andExpect(jsonPath("$.name").value("Sam"));

        // Das Token ist verbraucht, der Zahlencode ungültig, die Anzeige wechselt nicht weiter
        redeem(newRival(), Map.of("token", token)).andExpect(status().isGone()).andExpect(jsonPath("$.errorKey").value("error.rival.pairingExpired"));
        redeem(newRival(), Map.of("code", code)).andExpect(status().isGone());
        refresh(alex, display).andExpect(status().isConflict()).andExpect(jsonPath("$.errorKey").value("error.rival.displayEnded"));

        // Eine Bestätigung allein verbindet nicht
        confirm(sam, pairingId).andExpect(status().isOk()).andExpect(jsonPath("$.state").value("pending")).andExpect(jsonPath("$.confirmed").value(true));
        assertThat(connections.connected(alex.ownerId(), sam.ownerId())).isFalse();
        confirm(alex, pairingId).andExpect(status().isOk()).andExpect(jsonPath("$.state").value("connected"));

        assertThat(jdbc.queryForObject("select count(*) from rival_connection where (person_a = ? and person_b = ?) or (person_a = ? and person_b = ?)", Long.class, alex.ownerId(), sam.ownerId(), sam.ownerId(), alex.ownerId())).isEqualTo(1);
        // Gegenseitig (FA-RIVAL-06): beide sehen sich, beide zählen einen Kontrahenten
        assertThat(access.canRead(alex.ownerId(), sam.ownerId())).isTrue();
        assertThat(access.canRead(sam.ownerId(), alex.ownerId())).isTrue();
        mockMvc.perform(get("/api/rivals").with(alex.login())).andExpect(jsonPath("$.rivals").value(1));
        mockMvc.perform(get("/api/rivals").with(sam.login())).andExpect(jsonPath("$.rivals").value(1));
        assertThat(events.stream(RivalPairingNotice.class).filter(n -> n.type().equals(RivalPairingNotice.CONNECTED)).map(RivalPairingNotice::recipient)).containsExactlyInAnyOrder(
            alex.ownerId(),
            sam.ownerId()
        );

        // Ein drittes Mitglied sieht von beiden nichts (Abnahmekriterium 30)
        TestUser third = newRival();
        assertThat(access.canRead(third.ownerId(), alex.ownerId())).isFalse();
        assertThat(access.canRead(third.ownerId(), sam.ownerId())).isFalse();
        expectNotFoundForOtherUser(get("/api/rivals/pairing/{id}", pairingId));
        mockMvc.perform(get("/api/rivals/pairing/{id}", pairingId).with(third.login())).andExpect(status().isNotFound());
        mockMvc.perform(post("/api/rivals/pairing/{id}/confirm", pairingId).with(third.login()).with(csrf())).andExpect(status().isNotFound());

        // Schon verbunden: ein neuer Code verbindet nicht doppelt
        redeem(sam, Map.of("token", start(alex).get("token").asString())).andExpect(status().isConflict()).andExpect(jsonPath("$.errorKey").value("error.rival.alreadyConnected"));

        // Im Export nur der Name der anderen Person
        java.io.ByteArrayOutputStream export = new java.io.ByteArrayOutputStream();
        registry.exportTo(alex.ownerId(), Instant.now(), "rival"::equals, export);
        assertThat(export.toString(StandardCharsets.UTF_8)).contains("\"rivalConnection\"").contains("\"name\":\"Sam\"").doesNotContain(sam.ownerId().toString());

        // Weder Token noch Code im Protokoll
        assertThat(output.getAll()).doesNotContain(token).doesNotContain(sha256("qr:" + token));
    }

    @Test
    void aTokenIsWorthlessAfterFifteenSecondsAndTheCodeAfterSixty() throws Exception {
        TestUser alex = rival("Alex");
        JsonNode display = start(alex);
        Instant tokenExpires = Instant.parse(display.get("tokenExpiresAt").asString());
        Instant codeExpires = Instant.parse(display.get("codeExpiresAt").asString());
        assertThat(Duration.between(Instant.now(), tokenExpires)).isBetween(Duration.ofSeconds(10), properties.pairing().tokenValidity());
        assertThat(Duration.between(Instant.now(), codeExpires)).isBetween(Duration.ofSeconds(55), properties.pairing().codeValidity());
        assertThat(Duration.between(Instant.now(), Instant.parse(display.get("displayEndsAt").asString()))).isBetween(Duration.ofMinutes(4), Duration.ofMinutes(5));

        // Screenshot-Fall: das Token wird nach seiner Gültigkeit eingelöst
        jdbc.update("update rival_pairing_token set expires_at = now() - interval '1 second' where owner_id = ?", alex.ownerId());
        TestUser sam = rival("Sam");
        redeem(sam, Map.of("token", display.get("token").asString())).andExpect(status().isGone()).andExpect(jsonPath("$.errorKey").value("error.rival.pairingExpired"));
        redeem(sam, Map.of("code", display.get("code").asString())).andExpect(status().isGone());
        assertThat(connections.countConnected(sam.ownerId())).isZero();
    }

    @Test
    void atMostTwoQrTokensAndOneCodeAreValidAtOnce() throws Exception {
        TestUser alex = rival("Alex");
        JsonNode first = start(alex);
        JsonNode second = json.readTree(refresh(alex, first).andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
        JsonNode third = json.readTree(refresh(alex, first).andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
        // Der Zahlencode bleibt, bis er fast abgelaufen ist; der Server kennt ihn nicht mehr im Klartext
        assertThat(second.get("code").isNull()).isTrue();
        assertThat(third.get("codeExpiresAt").asString()).isEqualTo(first.get("codeExpiresAt").asString());
        assertThat(jdbc.queryForObject("select count(*) from rival_pairing_token where owner_id = ? and kind = 'qr' and expires_at > now()", Long.class, alex.ownerId())).isEqualTo(2);
        assertThat(jdbc.queryForObject("select count(*) from rival_pairing_token where owner_id = ? and kind = 'code'", Long.class, alex.ownerId())).isEqualTo(1);

        // Das älteste ist ungültig, das vorige gilt noch (Scan im Augenblick des Wechsels)
        redeem(rival("Sam"), Map.of("token", first.get("token").asString())).andExpect(status().isGone());
        redeem(rival("Kim"), Map.of("token", second.get("token").asString())).andExpect(status().isOk());

        // Fremde Anzeige: 404
        expectNotFoundForOtherUser(post("/api/rivals/pairing/displays/{id}/token", first.get("displayId").asString()));
    }

    @Test
    void endingTheDisplayInvalidatesAllTokens() throws Exception {
        TestUser alex = rival("Alex");
        JsonNode display = start(alex);
        mockMvc.perform(delete("/api/rivals/pairing/displays/{id}", display.get("displayId").asString()).with(alex.login()).with(csrf())).andExpect(status().isNoContent());
        redeem(rival("Sam"), Map.of("token", display.get("token").asString())).andExpect(status().isGone());
        refresh(alex, display).andExpect(status().isConflict());
    }

    @Test
    void guessingTheCodeFailsAtTheRateLimit() throws Exception {
        TestUser alex = rival("Alex");
        String code = start(alex).get("code").asString();
        TestUser guesser = rival("Mallory");
        String wrong = code.equals("000000") ? "000001" : "000000";
        for (int i = 0; i < properties.pairing().codeFailures(); i++) {
            redeem(guesser, Map.of("code", i == 0 ? "12ab" : wrong)).andExpect(status().isGone());
        }
        // Auch der richtige Code hilft dann nicht mehr
        redeem(guesser, Map.of("code", code)).andExpect(status().isTooManyRequests()).andExpect(header().exists("Retry-After"));
        assertThat(jdbc.queryForObject("select count(*) from rival_pairing_failure where owner_id = ?", Long.class, guesser.ownerId())).isEqualTo(5);

        // Eine andere Person kann ihn einlösen und verbindet sich ebenso über die Bestätigung beider
        TestUser sam = rival("Sam");
        JsonNode scanned = json.readTree(redeem(sam, Map.of("code", code)).andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
        UUID pairingId = UUID.fromString(scanned.get("pairingId").asString());
        confirm(alex, pairingId).andExpect(jsonPath("$.state").value("pending"));
        confirm(sam, pairingId).andExpect(jsonPath("$.state").value("connected"));
        assertThat(connections.connected(alex.ownerId(), sam.ownerId())).isTrue();
    }

    @Test
    void aCodeOnlyCountsWhileExactlyOneOpenCodeMatches() throws Exception {
        TestUser alex = rival("Alex");
        String code = start(alex).get("code").asString();
        // Zufällig derselbe Code bei einer zweiten Person
        TestUser kim = rival("Kim");
        start(kim);
        jdbc.update("update rival_pairing_token set value_hash = ? where owner_id = ? and kind = 'code'", sha256("code:" + code), kim.ownerId());
        redeem(rival("Sam"), Map.of("code", code)).andExpect(status().isGone());
    }

    @Test
    void theLimitOnEitherSidePreventsTheConnection() throws Exception {
        TestUser alex = rival("Alex");
        TestUser sam = rival("Sam");
        // Sam hat schon die Höchstzahl
        for (int i = 0; i < properties.maxRivals(); i++) {
            connections.insertConfirmed(UUID.randomUUID(), sam.ownerId(), newOwner(), Instant.now());
        }
        redeem(sam, Map.of("token", start(alex).get("token").asString())).andExpect(status().isConflict()).andExpect(jsonPath("$.errorKey").value("error.rival.limitReached"));
        // ebenso von der anderen Seite
        redeem(alex, Map.of("token", start(sam).get("token").asString())).andExpect(status().isConflict()).andExpect(jsonPath("$.errorKey").value("error.rival.limitReached"));
        assertThat(connections.connected(alex.ownerId(), sam.ownerId())).isFalse();
    }

    @Test
    void blockingExclusionAndPausingOnlyAnswerNotPossible() throws Exception {
        TestUser alex = rival("Alex");
        TestUser blocked = rival("Blocked");
        UUID[] pair = RivalConnectionStore.order(alex.ownerId(), blocked.ownerId());
        jdbc.update(
            "insert into rival_connection (id, person_a, person_b, status, blocked_by, connected_at, created_at, updated_at) values (?, ?, ?, 'blocked', ?, now(), now(), now())",
            UUID.randomUUID(),
            pair[0],
            pair[1],
            alex.ownerId()
        );
        // Wer blockiert wurde, erfährt nur „nicht möglich“, in beide Richtungen
        String unavailable = "error.rival.pairingUnavailable";
        redeem(blocked, Map.of("token", start(alex).get("token").asString())).andExpect(status().isConflict()).andExpect(jsonPath("$.errorKey").value(unavailable));
        redeem(alex, Map.of("token", start(blocked).get("token").asString())).andExpect(status().isConflict()).andExpect(jsonPath("$.errorKey").value(unavailable));
        assertThat(access.canRead(alex.ownerId(), blocked.ownerId())).isFalse();

        // Ausgeschlossene Gegenseite: derselbe Fehler
        TestUser excluded = rival("Excluded");
        String excludedToken = start(excluded).get("token").asString();
        jdbc.update("update rival_profile set excluded_at = now() where id = ?", excluded.ownerId());
        redeem(alex, Map.of("token", excludedToken)).andExpect(status().isConflict()).andExpect(jsonPath("$.errorKey").value(unavailable));

        // Pausierte Gegenseite
        TestUser paused = rival("Paused");
        String pausedToken = start(paused).get("token").asString();
        jdbc.update("update rival_profile set active = false where id = ?", paused.ownerId());
        redeem(alex, Map.of("token", pausedToken)).andExpect(status().isConflict()).andExpect(jsonPath("$.errorKey").value(unavailable));

        // Die eigene Person
        redeem(alex, Map.of("token", start(alex).get("token").asString())).andExpect(status().isConflict()).andExpect(jsonPath("$.errorKey").value(unavailable));
    }

    @Test
    void withoutConsentThereIsNeitherTokenNorRedeeming() throws Exception {
        TestUser alex = rival("Alex");
        String token = start(alex).get("token").asString();
        TestUser stranger = newUser();
        mockMvc.perform(post("/api/rivals/pairing/displays").with(stranger.login()).with(csrf())).andExpect(status().isForbidden()).andExpect(jsonPath("$.errorKey").value("error.rival.consentRequired"));
        redeem(stranger, Map.of("token", token)).andExpect(status().isForbidden()).andExpect(jsonPath("$.errorKey").value("error.rival.consentRequired"));
        mockMvc.perform(get("/api/rivals/pairing/events").with(stranger.login())).andExpect(status().isForbidden());
        // Pausiert: ebenso nichts
        TestUser paused = rival("Paused");
        jdbc.update("update rival_profile set active = false where id = ?", paused.ownerId());
        mockMvc.perform(post("/api/rivals/pairing/displays").with(paused.login()).with(csrf())).andExpect(status().isConflict()).andExpect(jsonPath("$.errorKey").value("error.rival.paused"));
        redeem(paused, Map.of("token", token)).andExpect(status().isConflict()).andExpect(jsonPath("$.errorKey").value("error.rival.paused"));
        // Token und Code zugleich oder keins: ungültig
        redeem(alex, Map.of()).andExpect(status().isBadRequest());
        redeem(alex, Map.of("token", token, "code", "123456")).andExpect(status().isBadRequest());
    }

    @Test
    void withoutBothConfirmationsWithinTwoMinutesNothingIsCreated() throws Exception {
        TestUser alex = rival("Alex");
        TestUser sam = rival("Sam");
        UUID pairingId = scan(alex, sam);
        confirm(sam, pairingId).andExpect(status().isOk());
        jdbc.update("update rival_pairing_token set confirm_deadline = now() - interval '1 second' where id = ?", pairingId);
        mockMvc.perform(get("/api/rivals/pairing/{id}", pairingId).with(alex.login())).andExpect(jsonPath("$.state").value("expired"));
        confirm(alex, pairingId).andExpect(status().isGone()).andExpect(jsonPath("$.errorKey").value("error.rival.pairingDeadline"));
        assertThat(connections.connected(alex.ownerId(), sam.ownerId())).isFalse();
        assertThat(events.stream(RivalPairingNotice.class)).anySatisfy(notice -> {
            assertThat(notice.recipient()).isEqualTo(sam.ownerId());
            assertThat(notice.type()).isEqualTo(RivalPairingNotice.NOT_CONNECTED);
        });
        // Auch nachdem der Vorgang verworfen ist, heißt eine späte Bestätigung „Zeit abgelaufen“, nicht „nicht möglich“
        confirm(sam, pairingId).andExpect(status().isGone()).andExpect(jsonPath("$.errorKey").value("error.rival.pairingDeadline"));
    }

    @Test
    void noTokenOutlivesTheDisplay() throws Exception {
        TestUser alex = rival("Alex");
        JsonNode display = start(alex);
        jdbc.update("update rival_pairing_display set ends_at = now() + interval '5 seconds' where owner_id = ?", alex.ownerId());
        jdbc.update("update rival_pairing_token set expires_at = now() + interval '1 second' where owner_id = ? and kind = 'code'", alex.ownerId());
        JsonNode next = json.readTree(refresh(alex, display).andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
        Instant endsAt = Instant.parse(next.get("displayEndsAt").asString());
        assertThat(next.get("code").isNull()).isFalse();
        assertThat(Instant.parse(next.get("tokenExpiresAt").asString())).isBeforeOrEqualTo(endsAt);
        assertThat(Instant.parse(next.get("codeExpiresAt").asString())).isBeforeOrEqualTo(endsAt);
    }

    @Test
    void parallelGuessesDoNotOvertakeTheCodeLimit() throws Exception {
        TestUser alex = rival("Alex");
        String code = start(alex).get("code").asString();
        TestUser guesser = rival("Mallory");
        String wrong = code.equals("000000") ? "000001" : "000000";
        ExecutorService pool = Executors.newFixedThreadPool(8);
        try {
            List<Callable<Object>> calls = new ArrayList<>();
            for (int i = 0; i < 12; i++) {
                calls.add(() -> {
                    try {
                        return pairing.redeem(guesser.ownerId(), new RivalPairingService.RedeemCommand(null, wrong));
                    } catch (RuntimeException e) {
                        return e;
                    }
                });
            }
            for (Future<Object> result : pool.invokeAll(calls)) {
                assertThat(result.get()).isInstanceOf(RuntimeException.class);
            }
        } finally {
            pool.shutdown();
        }
        assertThat(jdbc.queryForObject("select count(*) from rival_pairing_failure where owner_id = ?", Long.class, guesser.ownerId())).isEqualTo((long) properties.pairing().codeFailures());
    }

    @Test
    void decliningOnOneSideTellsTheOtherOnlyNotConnected() throws Exception {
        TestUser alex = rival("Alex");
        TestUser sam = rival("Sam");
        UUID pairingId = scan(alex, sam);
        mockMvc.perform(post("/api/rivals/pairing/{id}/decline", pairingId).with(alex.login()).with(csrf())).andExpect(status().isNoContent());
        confirm(sam, pairingId).andExpect(status().isConflict()).andExpect(jsonPath("$.errorKey").value("error.rival.pairingUnavailable"));
        mockMvc.perform(get("/api/rivals/pairing/{id}", pairingId).with(sam.login())).andExpect(jsonPath("$.state").value("not_connected"));
        assertThat(events.stream(RivalPairingNotice.class)).anySatisfy(notice -> {
            assertThat(notice.recipient()).isEqualTo(sam.ownerId());
            assertThat(notice.type()).isEqualTo(RivalPairingNotice.NOT_CONNECTED);
            assertThat(notice.name()).isNull();
        });
        assertThat(connections.connected(alex.ownerId(), sam.ownerId())).isFalse();
    }

    @Test
    void twoSimultaneousPairingsOfTheSamePairCreateOneConnection() throws Exception {
        TestUser alex = rival("Alex");
        TestUser sam = rival("Sam");
        // Beide zeigen und scannen gleichzeitig: zwei offene Vorgänge für dasselbe Paar
        UUID first = scan(alex, sam);
        UUID second = scan(sam, alex);
        ExecutorService pool = Executors.newFixedThreadPool(4);
        try {
            List<Callable<Object>> calls = new ArrayList<>();
            calls.add(() -> pairing.confirm(alex.ownerId(), first));
            calls.add(() -> pairing.confirm(sam.ownerId(), first));
            calls.add(() -> pairing.confirm(alex.ownerId(), second));
            calls.add(() -> pairing.confirm(sam.ownerId(), second));
            for (Future<Object> result : pool.invokeAll(calls)) {
                result.get();
            }
        } finally {
            pool.shutdown();
        }
        assertThat(jdbc.queryForObject("select count(*) from rival_connection where person_a = ? and person_b = ?", Long.class, (Object[]) RivalConnectionStore.order(alex.ownerId(), sam.ownerId()))).isEqualTo(1);
        assertThat(connections.countConnected(alex.ownerId())).isEqualTo(1);
    }

    @Test
    void displaysAreLimitedPerHour() throws Exception {
        TestUser alex = rival("Alex");
        for (int i = 0; i < properties.pairing().displaysPerHour(); i++) {
            start(alex);
        }
        mockMvc.perform(post("/api/rivals/pairing/displays").with(alex.login()).with(csrf())).andExpect(status().isTooManyRequests()).andExpect(header().exists("Retry-After"));
        // Nur die letzte Anzeige ist offen
        assertThat(jdbc.queryForObject("select count(*) from rival_pairing_display where owner_id = ? and ends_at > now()", Long.class, alex.ownerId())).isEqualTo(1);
    }

    @Test
    void revokingTheConsentEndsConnectionsButKeepsBlocks() throws Exception {
        TestUser alex = rival("Alex");
        TestUser sam = rival("Sam");
        UUID pairingId = scan(alex, sam);
        confirm(alex, pairingId);
        confirm(sam, pairingId).andExpect(jsonPath("$.state").value("connected"));
        TestUser blocked = rival("Blocked");
        UUID[] pair = RivalConnectionStore.order(alex.ownerId(), blocked.ownerId());
        jdbc.update(
            "insert into rival_connection (id, person_a, person_b, status, blocked_by, connected_at, created_at, updated_at) values (?, ?, ?, 'blocked', ?, now(), now(), now())",
            UUID.randomUUID(),
            pair[0],
            pair[1],
            alex.ownerId()
        );
        start(alex);
        // Ein offener Vorgang mit einer dritten Person: sie erfährt nur „nicht verbunden“
        TestUser kim = rival("Kim");
        UUID pending = scan(kim, alex);

        mockMvc.perform(post("/api/rivals/consent/revoke").with(alex.login()).with(csrf())).andExpect(status().isNoContent());
        assertThat(connections.connected(alex.ownerId(), sam.ownerId())).isFalse();
        assertThat(connections.countBlockedBy(alex.ownerId())).isEqualTo(1);
        assertThat(jdbc.queryForObject("select count(*) from rival_pairing_token where owner_id = ? or scanner_id = ?", Long.class, alex.ownerId(), alex.ownerId())).isZero();
        assertThat(events.stream(RivalPairingNotice.class)).anySatisfy(notice -> {
            assertThat(notice.recipient()).isEqualTo(kim.ownerId());
            assertThat(notice.pairingId()).isEqualTo(pending);
            assertThat(notice.type()).isEqualTo(RivalPairingNotice.NOT_CONNECTED);
        });
        mockMvc.perform(get("/api/rivals/pairing/{id}", pending).with(kim.login())).andExpect(status().isNotFound());
    }

    @Test
    void theEventStreamOpensOnlyInActiveMode() throws Exception {
        TestUser alex = rival("Alex");
        mockMvc.perform(get("/api/rivals/pairing/events").with(alex.login()).accept(MediaType.TEXT_EVENT_STREAM)).andExpect(request().asyncStarted());
    }

    // --- Hilfen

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

    private TestUser newRival() throws Exception {
        return rival("Other");
    }

    private JsonNode start(TestUser user) throws Exception {
        return json.readTree(
            mockMvc.perform(post("/api/rivals/pairing/displays").with(user.login()).with(csrf())).andExpect(status().isOk()).andReturn().getResponse().getContentAsString()
        );
    }

    private ResultActions refresh(TestUser user, JsonNode display) throws Exception {
        return mockMvc.perform(post("/api/rivals/pairing/displays/{id}/token", display.get("displayId").asString()).with(user.login()).with(csrf()));
    }

    private ResultActions redeem(TestUser user, Map<String, String> body) throws Exception {
        return mockMvc.perform(post("/api/rivals/pairing/redeem").with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(body)));
    }

    private ResultActions confirm(TestUser user, UUID pairingId) throws Exception {
        return mockMvc.perform(post("/api/rivals/pairing/{id}/confirm", pairingId).with(user.login()).with(csrf()));
    }

    /** {@code owner} zeigt, {@code scanner} löst das QR-Token ein; liefert den Vorgang. */
    private UUID scan(TestUser owner, TestUser scanner) throws Exception {
        String token = start(owner).get("token").asString();
        JsonNode scanned = json.readTree(redeem(scanner, Map.of("token", token)).andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
        return UUID.fromString(scanned.get("pairingId").asString());
    }

    private static String sha256(String value) throws Exception {
        return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(value.getBytes(StandardCharsets.UTF_8)));
    }
}
