package app.gymprint.gym;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.oidcLogin;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.exercise.domain.Exercise;
import app.gymprint.gym.service.EquipmentReports;
import app.gymprint.security.AuthoritiesConstants;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.MutableClock;
import app.gymprint.test.TestUser;
import io.micrometer.core.instrument.MeterRegistry;
import java.time.Duration;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;
import org.springframework.test.web.servlet.request.RequestPostProcessor;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Falsch zugeordnete Geräte entfernen (ADR 0119): die Administration immer, wer das Gerät hinzugefügt hat sofort, alle
 * anderen per Stimme („nicht mehr da“); wirksam bei zwei Stimmen von Personen mit dem Gym als festem Gym oder Favorit,
 * ohne Wartezeit, ein Widerspruch hebt die Stimmen auf.
 */
@Import(EquipmentRemovalIT.Clocks.class)
class EquipmentRemovalIT extends AbstractRepositoryIT {

    private static final UUID ROW = Exercise.libraryId("ex-row");

    @TestConfiguration(proxyBeanMethods = false)
    static class Clocks {

        @Bean
        @Primary
        MutableClock testClock() {
            return new MutableClock();
        }
    }

    @Autowired
    private MutableClock clock;

    @Autowired
    private JsonMapper json;

    @Autowired
    private JdbcTemplate jdbc;

    @Autowired
    private EquipmentReports reports;

    @Autowired
    private MeterRegistry meters;

    private final Set<String> admins = new HashSet<>();

    @AfterEach
    void resetClock() {
        clock.reset();
    }

    @Test
    void whoAddedADeviceRemovesItAtOnceOthersOnlyVote() throws Exception {
        TestUser adder = newUser();
        TestUser other = newUser();
        String token = token();
        UUID gym = gym(adder, "Eigenes " + token);
        UUID item = device(adder, gym, "Rudergerät " + token);

        assertThat(item(equipment(adder, gym), item).get("removable").asBoolean()).isTrue();
        JsonNode seen = item(equipment(other, gym), item);
        assertThat(seen.get("removable").asBoolean()).isFalse();
        assertThat(seen.get("removalVoter").asBoolean()).isFalse();
        assertThat(seen.get("removalVotesNeeded").asInt()).isEqualTo(2);
        assertThat(seen.has("addedBy")).isFalse();

        // Andere: „Aus dem Gym nehmen“ ist eine Stimme, für sie sofort, für alle nicht
        JsonNode vote = read(perform(other, post("/api/gym-equipment/" + item + "/remove"), null).andExpect(status().isOk()));
        assertThat(vote.get("status").asString()).isEqualTo("removed");
        assertThat(vote.get("effectiveStatus").asString()).isEqualTo("available");
        assertThat(vote.get("removalVotes").asInt()).as("ohne Bezug zum Gym zählt die Stimme nicht").isZero();

        // Wer es hinzugefügt hat: sofort für alle, im Verlauf mit Grund
        JsonNode removed = read(perform(adder, post("/api/gym-equipment/" + item + "/remove"), null).andExpect(status().isOk()));
        assertThat(removed.get("effectiveStatus").asString()).isEqualTo("removed");
        assertThat(jdbc.queryForObject("select count(*) from equipment_status_report where gym_equipment_id = ? and closed_at is null", Long.class, item)).isZero();
        assertThat(
            jdbc.queryForObject("select count(*) from gym_change_log where gym_equipment_id = ? and kind = 'equipment-removed' and new_value ->> 'reason' = 'own'", Long.class, item)
        ).isOne();
        assertThat(meters.counter("gymprint.gym.equipment.removals", "way", "own").count()).isPositive();
    }

    @Test
    void twoVotesOfPeopleWithTheGymAsHomeOrFavoriteRemoveItWithoutWaiting() throws Exception {
        TestUser adder = newUser();
        TestUser member = newUser();
        TestUser fan = newUser();
        TestUser stranger = newUser();
        String token = token();
        UUID gym = gym(adder, "Stimmen " + token);
        UUID item = device(adder, gym, "Beinpresse " + token);
        preference(member, Map.of("homeGymId", gym.toString()));
        preference(fan, Map.of("favorites", List.of(gym.toString())));

        assertThat(item(equipment(member, gym), item).get("removalVoter").asBoolean()).isTrue();

        // Eine Stimme ohne Bezug zählt nicht, eine mit Bezug zählt, läuft aber nicht ab
        report(stranger, item, "removed");
        JsonNode first = read(perform(member, post("/api/gym-equipment/" + item + "/remove"), null).andExpect(status().isOk()));
        assertThat(first.get("removalVotes").asInt()).isOne();
        JsonNode pending = item(equipment(adder, gym), item);
        assertThat(pending.get("effectiveStatus").asString()).isEqualTo("available");
        assertThat(pending.get("pendingStatus").asString()).isEqualTo("removed");
        assertThat(pending.get("pendingEffectiveAt").isNull()).isTrue();
        clock.advance(Duration.ofDays(5));
        reports.applyDue();
        assertThat(item(equipment(adder, gym), item).get("effectiveStatus").asString()).isEqualTo("available");

        // Zweite Stimme mit Bezug: für alle entfernt
        JsonNode second = report(fan, item, "removed");
        assertThat(second.get("effectiveStatus").asString()).isEqualTo("removed");
        assertThat(item(equipment(adder, gym, true), item).get("status").asString()).isEqualTo("removed");
        assertThat(
            jdbc.queryForObject("select count(*) from gym_change_log where gym_equipment_id = ? and new_value ->> 'reason' = 'voted'", Long.class, item)
        ).isOne();
    }

    @Test
    void anObjectionLiftsTheVotes() throws Exception {
        TestUser adder = newUser();
        TestUser member = newUser();
        TestUser fan = newUser();
        String token = token();
        UUID gym = gym(adder, "Einspruch " + token);
        UUID item = device(adder, gym, "Kabelzug " + token);
        preference(member, Map.of("homeGymId", gym.toString()));
        preference(fan, Map.of("favorites", List.of(gym.toString())));

        report(member, item, "removed");
        // „Stimmt“ einer anderen Person: Stimmen aufgehoben
        perform(adder, post("/api/gym-equipment/" + item + "/confirm"), null).andExpect(status().isOk());
        JsonNode after = report(fan, item, "removed");
        assertThat(after.get("effectiveStatus").asString()).isEqualTo("available");
        assertThat(after.get("removalVotes").asInt()).isOne();
    }

    @Test
    void theAdministrationAlwaysRemovesAndOthersCannotUseItsEndpoint() throws Exception {
        TestUser adder = newUser();
        TestUser admin = newUser();
        String token = token();
        UUID gym = gym(adder, "Admin " + token);
        UUID item = device(adder, gym, "Hantelbank " + token);

        perform(adder, post("/api/admin/gyms/equipment/" + item + "/remove"), null).andExpect(status().isForbidden());
        admins.add(admin.subject());
        JsonNode removed = read(perform(admin, post("/api/admin/gyms/equipment/" + item + "/remove"), null).andExpect(status().isOk()));
        assertThat(removed.get("effectiveStatus").asString()).isEqualTo("removed");
        assertThat(
            jdbc.queryForObject("select count(*) from gym_change_log where gym_equipment_id = ? and by_admin and new_value ->> 'reason' = 'admin'", Long.class, item)
        ).isOne();
        // Zweimal ändert nichts, unbekannt ist 404
        perform(admin, post("/api/admin/gyms/equipment/" + item + "/remove"), null).andExpect(status().isOk());
        perform(admin, post("/api/admin/gyms/equipment/" + UUID.randomUUID() + "/remove"), null).andExpect(status().isNotFound());
    }

    @Test
    void undoingAnAdditionIsOnlyForWhoAddedIt() throws Exception {
        TestUser adder = newUser();
        TestUser other = newUser();
        String token = token();
        UUID gym = gym(adder, "Rückgängig " + token);
        UUID item = device(adder, gym, "Ruder " + token);
        UUID added = jdbc.queryForObject("select id from gym_change_log where gym_equipment_id = ? and kind = 'equipment-added'", UUID.class, item);

        perform(other, post("/api/gym-changes/" + added + "/revert"), null)
            .andExpect(status().isForbidden())
            .andExpect(jsonPath("$.errorKey").value("error.gym.removalNotAllowed"));
        perform(adder, post("/api/gym-changes/" + added + "/revert"), null).andExpect(status().isOk());
        assertThat(item(equipment(other, gym, true), item).get("status").asString()).isEqualTo("removed");
    }

    // --- Hilfen ---

    private static String token() {
        return Long.toString(ThreadLocalRandom.current().nextLong(1_000_000, 9_999_999));
    }

    private UUID gym(TestUser user, String name) throws Exception {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("name", name);
        body.put("city", name + " Stadt");
        body.put("country", "DE");
        body.put("createDespiteDuplicates", true);
        return id(read(perform(user, post("/api/gyms"), body).andExpect(status().isCreated())));
    }

    private UUID device(TestUser user, UUID gym, String name) throws Exception {
        Map<String, Object> model = new LinkedHashMap<>();
        model.put("name", name);
        model.put("typeId", "eq-machine");
        model.put("exerciseIds", List.of(ROW));
        UUID modelId = id(read(perform(user, post("/api/equipment-models"), model).andExpect(status().isCreated())).get("model"));
        return id(read(perform(user, post("/api/gyms/" + gym + "/equipment"), Map.of("modelId", modelId)).andExpect(status().isCreated())));
    }

    private void preference(TestUser user, Map<String, Object> patch) throws Exception {
        Map<String, Object> op = new LinkedHashMap<>();
        op.put("idempotencyKey", UUID.randomUUID());
        op.put("entity", "gym-preference");
        op.put("id", user.ownerId());
        op.put("op", "CREATE");
        op.put("patch", patch);
        op.put("clientTs", clock.instant());
        JsonNode result = read(perform(user, post("/api/sync/push"), Map.of("operations", List.of(op))).andExpect(status().isOk())).get("results").get(0);
        assertThat(result.get("status").asString()).as(result.toString()).isEqualTo("APPLIED");
    }

    private JsonNode report(TestUser user, UUID item, String status) throws Exception {
        return read(perform(user, post("/api/gym-equipment/" + item + "/status"), Map.of("status", status)).andExpect(status().isOk()));
    }

    private JsonNode equipment(TestUser user, UUID gymId) throws Exception {
        return equipment(user, gymId, false);
    }

    private JsonNode equipment(TestUser user, UUID gymId, boolean includeRemoved) throws Exception {
        return read(perform(user, get("/api/gyms/" + gymId + "/equipment").param("includeRemoved", Boolean.toString(includeRemoved)), null).andExpect(status().isOk()));
    }

    private static JsonNode item(JsonNode list, UUID id) {
        for (JsonNode area : list.get("areas")) {
            for (JsonNode item : area.get("items")) {
                if (item.get("id").asString().equals(id.toString())) {
                    return item;
                }
            }
        }
        throw new AssertionError("Gerät fehlt: " + id);
    }

    private JsonNode read(ResultActions actions) throws Exception {
        return json.readTree(actions.andReturn().getResponse().getContentAsString());
    }

    private ResultActions perform(TestUser user, MockHttpServletRequestBuilder request, Object body) throws Exception {
        request.with(login(user)).with(csrf());
        if (body != null) {
            request.contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(body));
        }
        return mockMvc.perform(request);
    }

    private RequestPostProcessor login(TestUser user) {
        if (!admins.contains(user.subject())) {
            return user.login();
        }
        return oidcLogin()
            .idToken(token -> token.subject(user.subject()).claim("preferred_username", "test-" + user.subject()))
            .authorities(new SimpleGrantedAuthority(AuthoritiesConstants.USER), new SimpleGrantedAuthority(AuthoritiesConstants.ADMIN));
    }

    private static UUID id(JsonNode node) {
        return UUID.fromString(node.get("id").asString());
    }
}
