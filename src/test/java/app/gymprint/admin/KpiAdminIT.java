package app.gymprint.admin;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.oidcLogin;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.admin.service.KpiService;
import app.gymprint.repository.DailyCounterStore;
import app.gymprint.security.AuthoritiesConstants;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import io.micrometer.core.instrument.MeterRegistry;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Pattern;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.request.RequestPostProcessor;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Kennzahlenseite (#103, FA-ADM-05): aktive Konten, KI-Anfragen, Fehlerquote, Kontingent-Ablehnungen und
 * Push-Zustellquote als Kacheln und Verlauf über 30 Tage; nur Summen, keine Person (Form der Antwort fest), nur für
 * Administratoren, dieselben Kacheln als Micrometer-Messwerte.
 */
class KpiAdminIT extends AbstractRepositoryIT {

    /** Feldnamen, die eine Person bezeichnen würden; in der Antwort verboten. */
    private static final Pattern PERSON_FIELD = Pattern.compile("(?i).*(owner|user|profile|person|subject|email|name|mail|account_id|accountId).*");

    @Autowired
    private DailyCounterStore counters;

    @Autowired
    private JdbcTemplate jdbc;

    @Autowired
    private JsonMapper json;

    @Autowired
    private MeterRegistry meters;

    @Autowired
    private KpiService kpis;

    @Test
    void theKpisShowSumsWithoutAnyPerson() throws Exception {
        TestUser person = newUser();
        // Eine Anfrage macht die Person heute aktiv
        mockMvc.perform(get("/api/account").with(person.login()));
        LocalDate today = LocalDate.now(ZoneOffset.UTC);
        assertThat(jdbc.queryForObject("select last_seen_on from user_profile where id = ?", java.sql.Date.class, person.ownerId()).toLocalDate()).isEqualTo(today);
        counters.increment(today, "ai.rejected.quota", 2);
        counters.increment(today, "push.delivered", 3);
        counters.increment(today, "push.gone", 1);
        clearCache();

        String body = mockMvc
            .perform(get("/api/admin/kpis").with(admin(newUser())))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.sections[0].key").value("accounts"))
            .andExpect(jsonPath("$.sections[?(@.key == 'ai')]").exists())
            .andExpect(jsonPath("$.sections[?(@.key == 'push')]").exists())
            .andReturn()
            .getResponse()
            .getContentAsString();
        JsonNode overview = json.readTree(body);
        assertThat(tile(overview, "accounts", "active_7d")).isGreaterThanOrEqualTo(1);
        assertThat(tile(overview, "accounts", "active_30d")).isGreaterThanOrEqualTo(tile(overview, "accounts", "active_7d"));
        assertThat(tile(overview, "ai", "quota_rejections_30d")).isGreaterThanOrEqualTo(2);
        assertThat(tile(overview, "push", "delivery_rate_30d")).isBetween(0.0, 100.0);
        for (JsonNode section : overview.get("sections")) {
            for (JsonNode series : section.get("series")) {
                assertThat(series.get("points")).as(series.get("key").asString()).hasSize(KpiService.DAYS);
            }
        }

        // Form der Antwort: keine Feldnamen mit Personenbezug, keine ID oder Anschrift der Person
        List<String> fields = new ArrayList<>();
        collectFields(overview, fields);
        assertThat(fields).isNotEmpty().noneMatch(field -> PERSON_FIELD.matcher(field).matches());
        assertThat(fields.stream().distinct().sorted().toList()).containsExactly(
            "computedAt",
            "day",
            "from",
            "key",
            "points",
            "sections",
            "series",
            "tiles",
            "to",
            "unit",
            "value"
        );
        assertThat(body).doesNotContain(person.ownerId().toString(), person.subject());

        assertThat(meters.find("gymprint.kpi").tag("section", "accounts").tag("key", "active_30d").gauge()).isNotNull();
    }

    @Test
    void onlyAdministratorsSeeTheKpis() throws Exception {
        mockMvc.perform(get("/api/admin/kpis").with(newUser().login())).andExpect(status().isForbidden());
        mockMvc.perform(get("/api/admin/kpis")).andExpect(status().isUnauthorized());
        mockMvc.perform(get("/api/admin/overview").with(admin(newUser()))).andExpect(jsonPath("$.areas[?(@.key == 'kpis')]").exists());
    }

    private void clearCache() throws Exception {
        java.lang.reflect.Field cached = KpiService.class.getDeclaredField("cached");
        cached.setAccessible(true);
        cached.set(kpis, null);
    }

    private static double tile(JsonNode overview, String section, String key) {
        for (JsonNode candidate : overview.get("sections")) {
            if (candidate.get("key").asString().equals(section)) {
                for (JsonNode tile : candidate.get("tiles")) {
                    if (tile.get("key").asString().equals(key)) {
                        return tile.get("value").asDouble();
                    }
                }
            }
        }
        throw new AssertionError(section + "/" + key);
    }

    private static void collectFields(JsonNode node, List<String> fields) {
        if (node.isObject()) {
            node.properties().forEach(entry -> {
                fields.add(entry.getKey());
                collectFields(entry.getValue(), fields);
            });
        } else if (node.isArray()) {
            node.forEach(child -> collectFields(child, fields));
        }
    }

    private static RequestPostProcessor admin(TestUser user) {
        return oidcLogin()
            .idToken(token -> token.subject(user.subject()).claim("preferred_username", "test-" + user.subject()))
            .authorities(new SimpleGrantedAuthority(AuthoritiesConstants.USER), new SimpleGrantedAuthority(AuthoritiesConstants.ADMIN));
    }
}
