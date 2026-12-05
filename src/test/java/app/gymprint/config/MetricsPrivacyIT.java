package app.gymprint.config;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestIds;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.UUID;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.request.RequestPostProcessor;

/**
 * Metriken für Prometheus (#124, ADR 0097): Abruf nur mit Token, und die Ausgabe enthält keine UUIDs oder E-Mail-Adressen,
 * auch nicht nach Aufrufen mit IDs im Pfad und einem Messwert, der versehentlich Personen als Tag trägt.
 */
class MetricsPrivacyIT extends AbstractRepositoryIT {

    private static final String PATH = "/management/prometheus";
    private static final String TOKEN = "test-scrape-token";
    private static final Pattern UUID_PATTERN = Pattern.compile("(?i)[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}");
    private static final Pattern EMAIL_PATTERN = Pattern.compile("[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}");

    @Autowired
    private MeterRegistry registry;

    @Test
    void scrapeNeedsTheToken() throws Exception {
        mockMvc.perform(get(PATH)).andExpect(status().isUnauthorized());
        mockMvc.perform(get(PATH).header(HttpHeaders.AUTHORIZATION, "Bearer falsch")).andExpect(status().isUnauthorized());
        mockMvc.perform(get(PATH).header(HttpHeaders.AUTHORIZATION, "Bearer " + TOKEN + "x")).andExpect(status().isUnauthorized());
        mockMvc.perform(get(PATH).with(newUser().login())).andExpect(status().isForbidden());
        mockMvc.perform(get(PATH).header(HttpHeaders.AUTHORIZATION, "Bearer " + TOKEN)).andExpect(status().isOk());
        // Das Token gilt nur für die Metriken
        mockMvc.perform(get("/management/env").header(HttpHeaders.AUTHORIZATION, "Bearer " + TOKEN)).andExpect(status().isUnauthorized());
        mockMvc.perform(get("/api/admin/overview").header(HttpHeaders.AUTHORIZATION, "Bearer " + TOKEN)).andExpect(status().isUnauthorized());
    }

    @Test
    void outputHasNoUuidsOrEmailAddresses() throws Exception {
        RequestPostProcessor user = newUser().login();
        UUID id = TestIds.id();
        mockMvc.perform(get("/api/example-notes/{id}", id).with(user)).andExpect(status().isNotFound());
        mockMvc
            .perform(post("/api/example-notes").with(user).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"text\": \"Notiz\"}"))
            .andExpect(status().is2xxSuccessful());
        mockMvc.perform(get("/api/account").with(user)).andExpect(status().isOk());
        // Ein fehlerhafter Messwert mit Person und ID als Tag
        registry.counter("gymprint.test.privacy", "person", "max.mustermann@example.org", "gym", id.toString()).increment();

        String output = mockMvc
            .perform(get(PATH).header(HttpHeaders.AUTHORIZATION, "Bearer " + TOKEN))
            .andExpect(status().isOk())
            .andReturn()
            .getResponse()
            .getContentAsString();

        assertThat(output).contains("http_server_requests_seconds_count", "gymprint_test_privacy_total", "application=\"gymprint\"");
        assertThat(output).contains("gymprint_test_privacy_total{application=\"gymprint\",gym=\"redacted\",person=\"redacted\"}");
        assertThat(found(UUID_PATTERN, output)).as("UUIDs in der Ausgabe").isEmpty();
        assertThat(found(EMAIL_PATTERN, output)).as("E-Mail-Adressen in der Ausgabe").isEmpty();
    }

    private static String found(Pattern pattern, String text) {
        Matcher matcher = pattern.matcher(text);
        StringBuilder hits = new StringBuilder();
        while (matcher.find()) {
            int start = text.lastIndexOf('\n', matcher.start()) + 1;
            int end = text.indexOf('\n', matcher.end());
            hits.append(text, start, end < 0 ? text.length() : end).append('\n');
        }
        return hits.toString();
    }
}
