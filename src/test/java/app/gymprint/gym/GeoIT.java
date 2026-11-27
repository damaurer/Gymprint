package app.gymprint.gym;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.oidcLogin;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.config.PhotonStubTestcontainer;
import app.gymprint.gym.service.GymGeocoding;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import app.gymprint.security.AuthoritiesConstants;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.request.RequestPostProcessor;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Akzeptanzkriterien aus #81: Adressvorschläge und Rückwärtssuche über Photon (hier der WireMock-Stub aus
 * {@code ops/photon/stub}), Begrenzung auf DACH, nichts in Logs, Ausfall ohne Abschalten, Ratenbegrenzung und das
 * Nachtragen von Koordinaten offline angelegter Gyms.
 */
@ExtendWith(OutputCaptureExtension.class)
class GeoIT extends AbstractRepositoryIT {

    @Autowired
    private JsonMapper json;

    @Autowired
    private JdbcTemplate jdbc;

    @Autowired
    private GymGeocoding gymGeocoding;

    @Test
    void suggestionsComeOnlyFromDachAndAreMappedToASlimAddress(CapturedOutput output) throws Exception {
        int start = output.getAll().length();
        TestUser user = newUser();

        JsonNode cologne = suggest(user, Map.of("query", "Hohenzollernring Köln", "latitude", 50.93812, "longitude", 6.93954));
        assertThat(cologne.size()).as("Treffer ohne Punktkoordinaten fallen heraus").isEqualTo(3);
        JsonNode studio = cologne.get(0);
        assertThat(studio.get("name").asString()).isEqualTo("Kraftwerk Fitness Köln");
        assertThat(studio.get("street").asString()).isEqualTo("Hohenzollernring");
        assertThat(studio.get("houseNumber").asString()).isEqualTo("2");
        assertThat(studio.get("postalCode").asString()).isEqualTo("50672");
        assertThat(studio.get("city").asString()).isEqualTo("Köln");
        assertThat(studio.get("country").asString()).isEqualTo("DE");
        assertThat(studio.get("latitude").asDouble()).isEqualTo(50.9381);
        assertThat(studio.get("label").asString()).isEqualTo("Kraftwerk Fitness Köln, Hohenzollernring 2, 50672 Köln, Deutschland");
        assertThat(cologne.get(2).get("city").asString()).as("Ort ohne Straße").isEqualTo("Köln");

        assertThat(texts(suggest(user, Map.of("query", "Mariahilfer Straße Wien")), "country")).containsExactly("AT");
        assertThat(texts(suggest(user, Map.of("query", "Bahnhofstrasse Zürich")), "country")).containsExactly("CH");
        // Straßburg liegt im Rechteck um DACH, aber in Frankreich
        assertThat(texts(suggest(user, Map.of("query", "Strasbourg Kehl")), "city")).containsExactly("Kehl");
        // Unter drei Zeichen fragt der Server Photon gar nicht erst
        assertThat(suggest(user, Map.of("query", "Kö")).size()).isZero();
        assertThat(suggest(user, Map.of("query", "Gibt es nicht")).size()).isZero();

        // Weder Suchtext noch Koordinaten in einem Log (TNFA-05)
        String log = output.getAll().substring(start);
        assertThat(log).contains("POST /api/geo/suggest -> 200");
        assertThat(log).doesNotContain("Hohenzollernring", "Mariahilfer", "50.93", "6.93");
    }

    @Test
    void theReverseSearchTurnsALocationIntoAnAddress(CapturedOutput output) throws Exception {
        int start = output.getAll().length();
        TestUser user = newUser();

        JsonNode address = reverse(user, 52.54121, 13.41201);
        assertThat(address.get("street").asString()).isEqualTo("Schönhauser Allee");
        assertThat(address.get("houseNumber").asString()).isEqualTo("80");
        assertThat(address.get("postalCode").asString()).isEqualTo("10439");
        assertThat(address.get("city").asString()).isEqualTo("Berlin");
        // Nichts bekannt oder außerhalb von DACH: keine Adresse
        assertThat(reverse(user, 47.0, 9.0).isNull()).isTrue();
        assertThat(reverse(user, 40.4168, -3.7038).isNull()).as("Madrid").isTrue();

        assertThat(output.getAll().substring(start)).doesNotContain("52.54", "13.41", "Schönhauser");
    }

    @Test
    void whenPhotonFailsTheUserGets503AndGymprintStaysReady(CapturedOutput output) throws Exception {
        int start = output.getAll().length();
        TestUser user = newUser();
        String slow = PhotonStubTestcontainer.addMapping(
            """
            {"priority": 1, "request": {"method": "GET", "urlPath": "/api", "queryParameters": {"q": {"contains": "Zeitlupe"}}},
             "response": {"status": 200, "fixedDelayMilliseconds": 1500, "jsonBody": {"features": []}}}"""
        );
        String broken = PhotonStubTestcontainer.addMapping(
            """
            {"priority": 1, "request": {"method": "GET", "urlPath": "/status"}, "response": {"status": 500}}"""
        );
        try {
            perform(user, post("/api/geo/suggest"), Map.of("query", "Zeitlupe Straße"))
                .andExpect(status().isServiceUnavailable())
                .andExpect(jsonPath("$.type").value("/problems/geo-unavailable"))
                .andExpect(jsonPath("$.errorKey").value("error.geo.unavailable"));

            mockMvc
                .perform(get("/management/health").with(admin()))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("UP"))
                .andExpect(jsonPath("$.components.photon.status").value("DEGRADED"));
            mockMvc.perform(get("/management/health/readiness")).andExpect(status().isOk());
        } finally {
            PhotonStubTestcontainer.removeMapping(slow);
            PhotonStubTestcontainer.removeMapping(broken);
        }
        assertThat(output.getAll().substring(start)).doesNotContain("Zeitlupe");

        mockMvc
            .perform(get("/management/health").with(admin()))
            .andExpect(jsonPath("$.components.photon.status").value("UP"))
            .andExpect(jsonPath("$.components.photon.details.importDate").value("2026-11-01T02:00:00Z"));
        assertThat(suggest(user, Map.of("query", "Schönhauser Allee")).size()).as("wieder erreichbar").isEqualTo(2);
    }

    @Test
    void moreThan30RequestsPerMinuteGive429WithRetryAfter() throws Exception {
        TestUser user = newUser();
        for (int i = 0; i < 30; i++) {
            perform(user, post("/api/geo/suggest"), Map.of("query", "ab")).andExpect(status().isOk());
        }
        perform(user, post("/api/geo/suggest"), Map.of("query", "ab"))
            .andExpect(status().isTooManyRequests())
            .andExpect(header().exists("Retry-After"));
        perform(user, post("/api/geo/reverse"), Map.of("latitude", 52.5, "longitude", 13.4)).andExpect(status().isTooManyRequests());
        // Andere Personen sind davon nicht betroffen
        perform(newUser(), post("/api/geo/suggest"), Map.of("query", "ab")).andExpect(status().isOk());
    }

    @Test
    void aGymCreatedOfflineGetsCoordinatesFromItsAddress() throws Exception {
        TestUser user = newUser();
        String token = UUID.randomUUID().toString().substring(0, 8);
        UUID id = UUID.randomUUID();
        Map<String, Object> patch = new LinkedHashMap<>();
        patch.put("name", "Offline Kraftraum " + token);
        patch.put("address", "Hohenzollernring 2");
        patch.put("postalCode", "50672");
        patch.put("city", "Köln");
        patch.put("country", "DE");
        patch.put("createDespiteDuplicates", true);

        JsonNode applied = push(user, community(id, patch));
        assertThat(applied.get("status").asString()).isEqualTo("APPLIED");
        assertThat(applied.get("server").get("latitude").isNull()).isTrue();

        // Der erste Versuch läuft gleich nach dem Commit im Hintergrund
        Map<String, Object> row = awaitCoordinates(id);
        assertThat(row.get("latitude")).isEqualTo(50.9379);
        assertThat(row.get("longitude")).isEqualTo(6.9406);
        assertThat(row.get("coordinates_source")).isEqualTo("address");
        assertThat(row.get("geocode_due_at")).isNull();
        JsonNode gym = json.readTree(perform(user, get("/api/gyms/" + id), null).andReturn().getResponse().getContentAsString());
        assertThat(gym.get("coordinatesSource").asString()).isEqualTo("address");
        assertThat(
            jdbc.queryForObject("select count(*) from sync_change where scope = ? and entity_id = ? and kind = 'UPDATED'", Long.class, "gym:" + id, id)
        ).as("Geräte bekommen die Koordinaten beim nächsten Abgleich").isOne();

        // Unbekannte Adresse: bleibt ohne Koordinaten und wird später erneut versucht
        UUID unknown = UUID.randomUUID();
        Map<String, Object> elsewhere = new LinkedHashMap<>(patch);
        elsewhere.put("name", "Nirgendwo Studio " + token);
        elsewhere.put("address", "Gibtsnichtweg 99");
        elsewhere.put("postalCode", "99999");
        elsewhere.put("city", "Nirgendwo " + token);
        assertThat(push(user, community(unknown, elsewhere)).get("status").asString()).isEqualTo("APPLIED");
        // Der Versuch nach dem Commit misslingt; ein zweiter Lauf vor der Fälligkeit nimmt das Gym nicht mit
        Map<String, Object> failed = awaitAttempt(unknown);
        assertThat(jdbc.queryForList("select id from gym where geocode_due_at <= now()", UUID.class)).doesNotContain(unknown);
        assertThat(failed.get("latitude")).isNull();
        assertThat((Integer) failed.get("geocode_attempts")).isPositive();
        assertThat(((java.sql.Timestamp) failed.get("geocode_due_at")).toInstant()).isAfter(Instant.now().plus(Duration.ofMinutes(4)));

        // Koordinaten vom Gerät: kein Versuch
        UUID located = UUID.randomUUID();
        Map<String, Object> withLocation = new LinkedHashMap<>(patch);
        withLocation.put("name", "Standort Studio " + token);
        withLocation.put("latitude", 50.94);
        withLocation.put("longitude", 6.94);
        push(user, community(located, withLocation));
        Map<String, Object> device = jdbc.queryForMap("select coordinates_source, geocode_due_at from gym where id = ?", located);
        assertThat(device.get("coordinates_source")).isEqualTo("device");
        assertThat(device.get("geocode_due_at")).isNull();
    }

    @Test
    void anOutageDoesNotUseUpAttemptsAndGymsWithoutAddressLeaveTheQueue() throws Exception {
        TestUser user = newUser();
        String token = UUID.randomUUID().toString().substring(0, 8);
        String outage = PhotonStubTestcontainer.addMapping(
            """
            {"priority": 1, "request": {"method": "GET", "urlPath": "/api", "queryParameters": {"q": {"contains": "Ausfallgasse"}}},
             "response": {"status": 500}}"""
        );
        UUID down = UUID.randomUUID();
        try {
            Map<String, Object> patch = new LinkedHashMap<>();
            patch.put("name", "Ausfall Studio " + token);
            patch.put("address", "Ausfallgasse 1");
            patch.put("postalCode", "50672");
            patch.put("city", "Köln");
            patch.put("country", "DE");
            patch.put("createDespiteDuplicates", true);
            assertThat(push(user, community(down, patch)).get("status").asString()).isEqualTo("APPLIED");
            // Der Versuch nach dem Commit erreicht Photon nicht: später erneut, ohne einen Versuch zu verbrauchen
            Instant deadline = Instant.now().plus(Duration.ofSeconds(10));
            Map<String, Object> row;
            while (true) {
                row = jdbc.queryForMap("select geocode_attempts, geocode_due_at from gym where id = ?", down);
                if (((java.sql.Timestamp) row.get("geocode_due_at")).toInstant().isAfter(Instant.now().plus(Duration.ofMinutes(1)))) {
                    break;
                }
                assertThat(Instant.now()).as("Versuch aus der Adresse").isBefore(deadline);
                Thread.sleep(100);
            }
            assertThat((Integer) row.get("geocode_attempts")).isZero();
        } finally {
            PhotonStubTestcontainer.removeMapping(outage);
        }

        // Fällig, aber ohne Adresse (z. B. aus der Migration): verlässt die Warteliste, statt jeden Lauf zu belegen
        UUID bare = UUID.randomUUID();
        Map<String, Object> withoutAddress = new LinkedHashMap<>();
        withoutAddress.put("name", "Ohne Adresse " + token);
        withoutAddress.put("city", "Köln");
        withoutAddress.put("country", "DE");
        withoutAddress.put("createDespiteDuplicates", true);
        assertThat(push(user, community(bare, withoutAddress)).get("status").asString()).isEqualTo("APPLIED");
        jdbc.update("update gym set geocode_due_at = now() - interval '1 hour' where id = ?", bare);
        assertThat(gymGeocoding.attempt(bare)).isEqualTo(GymGeocoding.Outcome.SKIPPED);
        assertThat(jdbc.queryForObject("select geocode_due_at from gym where id = ?", java.sql.Timestamp.class, bare)).isNull();
    }

    private Map<String, Object> awaitAttempt(UUID id) throws InterruptedException {
        Instant deadline = Instant.now().plus(Duration.ofSeconds(10));
        while (true) {
            Map<String, Object> row = jdbc.queryForMap("select latitude, geocode_attempts, geocode_due_at from gym where id = ?", id);
            if ((Integer) row.get("geocode_attempts") > 0) {
                return row;
            }
            assertThat(Instant.now()).as("Versuch aus der Adresse").isBefore(deadline);
            Thread.sleep(100);
        }
    }

    private Map<String, Object> awaitCoordinates(UUID id) throws InterruptedException {
        Instant deadline = Instant.now().plus(Duration.ofSeconds(10));
        while (true) {
            Map<String, Object> row = jdbc.queryForMap(
                "select latitude, longitude, coordinates_source, geocode_due_at from gym where id = ?",
                id
            );
            if (row.get("latitude") != null) {
                return row;
            }
            assertThat(Instant.now()).as("Koordinaten aus der Adresse").isBefore(deadline);
            Thread.sleep(100);
        }
    }

    private static RequestPostProcessor admin() {
        return oidcLogin().authorities(new SimpleGrantedAuthority(AuthoritiesConstants.USER), new SimpleGrantedAuthority(AuthoritiesConstants.ADMIN));
    }

    private JsonNode suggest(TestUser user, Map<String, Object> body) throws Exception {
        String response = perform(user, post("/api/geo/suggest"), body).andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        return json.readTree(response).get("suggestions");
    }

    private JsonNode reverse(TestUser user, double latitude, double longitude) throws Exception {
        String response = perform(user, post("/api/geo/reverse"), Map.of("latitude", latitude, "longitude", longitude))
            .andExpect(status().isOk())
            .andReturn()
            .getResponse()
            .getContentAsString();
        return json.readTree(response).get("address");
    }

    private ResultActions perform(TestUser user, MockHttpServletRequestBuilder request, Object body) throws Exception {
        request.with(user.login()).with(csrf());
        if (body != null) {
            request.contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(body));
        }
        return mockMvc.perform(request);
    }

    private static Map<String, Object> community(UUID id, Map<String, Object> patch) {
        Map<String, Object> op = new LinkedHashMap<>();
        op.put("idempotencyKey", UUID.randomUUID());
        op.put("entity", "gym");
        op.put("id", id);
        op.put("op", "COMMUNITY");
        op.put("patch", patch);
        op.put("clientTs", Instant.now());
        return op;
    }

    private JsonNode push(TestUser user, Map<String, Object> operation) throws Exception {
        String body = perform(user, post("/api/sync/push"), Map.of("operations", List.of(operation)))
            .andExpect(status().isOk())
            .andReturn()
            .getResponse()
            .getContentAsString();
        return json.readTree(body).get("results").get(0);
    }

    private static List<String> texts(JsonNode items, String field) {
        List<String> texts = new ArrayList<>();
        items.forEach(item -> texts.add(item.get(field).asString()));
        return texts;
    }
}
