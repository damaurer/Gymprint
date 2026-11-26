package app.gymprint.web;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.hamcrest.Matchers.matchesPattern;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.oidcLogin;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestIds;
import java.util.UUID;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.test.web.servlet.request.RequestPostProcessor;

/** Akzeptanzkriterien aus #31: Problem Details, Logs, Sicherheitsheader, Ratenbegrenzung. */
@ExtendWith(OutputCaptureExtension.class)
class CrossCuttingIT extends AbstractRepositoryIT {

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private JdbcTemplate jdbc;

    private static RequestPostProcessor user(UUID sub) {
        return oidcLogin().idToken(token -> token.subject(sub.toString()));
    }

    @Test
    void validationErrorsAreProblemDetailsWithFields() throws Exception {
        mockMvc
            .perform(
                post("/api/example-notes")
                    .with(user(TestIds.owner()))
                    .with(csrf())
                    .contentType(MediaType.APPLICATION_JSON)
                    .content("{\"text\": \"\"}")
            )
            .andExpect(status().isBadRequest())
            .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_PROBLEM_JSON))
            .andExpect(jsonPath("$.type").value("/problems/validation"))
            .andExpect(jsonPath("$.status").value(400))
            .andExpect(jsonPath("$.errorKey").value("error.validation"))
            .andExpect(jsonPath("$.correlationId").isNotEmpty())
            .andExpect(jsonPath("$.fieldErrors[0].field").value("text"))
            .andExpect(jsonPath("$.fieldErrors[0].errorKey").value("error.field.notBlank"));
    }

    @Test
    void notFoundConflictAndUnauthorizedAreProblemDetails() throws Exception {
        UUID owner = TestIds.owner();
        mockMvc
            .perform(get("/api/example-notes/{id}", TestIds.id()).with(user(owner)))
            .andExpect(status().isNotFound())
            .andExpect(jsonPath("$.type").value("/problems/not-found"))
            .andExpect(jsonPath("$.errorKey").value("error.notFound"));

        MvcResult created = mockMvc
            .perform(post("/api/example-notes").with(user(owner)).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"text\": \"Plan A\"}"))
            .andExpect(status().isCreated())
            .andReturn();
        String id = com.jayway.jsonpath.JsonPath.read(created.getResponse().getContentAsString(), "$.id");
        mockMvc
            .perform(
                put("/api/example-notes/{id}", id)
                    .with(user(owner))
                    .with(csrf())
                    .contentType(MediaType.APPLICATION_JSON)
                    .content("{\"version\": 7, \"text\": \"Plan B\"}")
            )
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.type").value("/problems/conflict"))
            .andExpect(jsonPath("$.errorKey").value("error.conflict"));

        mockMvc
            .perform(get("/api/example-notes/{id}", id))
            .andExpect(status().isUnauthorized())
            .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_PROBLEM_JSON))
            .andExpect(jsonPath("$.errorKey").value("error.unauthorized"));
    }

    @Test
    void logsAreJsonWithCorrelationIdAndWithoutContents(CapturedOutput output) throws Exception {
        mockMvc
            .perform(
                post("/api/example-notes?token=GEHEIMES-TOKEN&lat=52.5208&lon=13.4094&page=2")
                    .with(user(TestIds.owner()))
                    .with(csrf())
                    .header("X-Request-Id", "test-korrelation-1234")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content("{\"text\": \"Mein geheimer Trainingsinhalt\"}")
            )
            .andExpect(status().isCreated())
            .andExpect(header().string("X-Request-Id", "test-korrelation-1234"));

        String requestLine = output
            .getOut()
            .lines()
            .filter(line -> line.contains("test-korrelation-1234") && line.contains("/api/example-notes"))
            .findFirst()
            .orElseThrow(() -> new AssertionError("Kein Logeintrag mit Korrelations-ID"));
        assertThat(requestLine).startsWith("{").contains("\"correlationId\":\"test-korrelation-1234\"");
        assertThat(requestLine).contains("token=***", "lat=***", "lon=***", "page=2");
        assertThat(output.getAll()).doesNotContain("GEHEIMES-TOKEN", "52.5208", "13.4094", "Mein geheimer Trainingsinhalt");
    }

    @Test
    void securityHeadersAreSetAndCspHasNoInlineScripts() throws Exception {
        MvcResult result = mockMvc
            .perform(get("/"))
            .andExpect(status().isOk())
            .andExpect(header().string("X-Content-Type-Options", "nosniff"))
            .andExpect(header().string("X-Frame-Options", "DENY"))
            .andExpect(header().string("Referrer-Policy", "strict-origin-when-cross-origin"))
            .andExpect(header().string("Permissions-Policy", matchesPattern(".*camera=\\(self\\), microphone=\\(self\\), geolocation=\\(self\\).*")))
            .andExpect(header().string("Cache-Control", "no-store"))
            .andExpect(header().doesNotExist("Strict-Transport-Security"))
            .andReturn();

        String csp = result.getResponse().getHeader("Content-Security-Policy");
        assertThat(csp)
            .contains("default-src 'self'", "script-src 'self' 'wasm-unsafe-eval'", "object-src 'none'", "base-uri 'self'", "frame-ancestors 'none'")
            .contains("img-src 'self' data: blob:", "worker-src 'self' blob:", "connect-src 'self'")
            .doesNotContain("'unsafe-inline'", "'unsafe-eval'", "*");
        Matcher nonce = Pattern.compile("style-src 'self' 'nonce-([A-Za-z0-9+/=]+)'").matcher(csp);
        assertThat(nonce.find()).as("style-src mit Nonce").isTrue();
        assertThat(result.getResponse().getContentAsString()).contains("ngCspNonce=\"" + nonce.group(1) + "\"").doesNotContain("__CSP_NONCE__");

        // Jede Antwort bekommt eine neue Nonce
        String second = mockMvc.perform(get("/plans/42")).andReturn().getResponse().getHeader("Content-Security-Policy");
        assertThat(second).isNotEqualTo(csp);

        // HSTS nur über HTTPS
        mockMvc.perform(get("/").secure(true)).andExpect(header().string("Strict-Transport-Security", "max-age=31536000 ; includeSubDomains"));
    }

    @Test
    void rateLimitedRouteAnswers429WithRetryAfter() throws Exception {
        UUID owner = TestIds.owner();
        mockMvc.perform(get("/api/example-notes/limited").with(user(owner))).andExpect(status().isOk());
        mockMvc.perform(get("/api/example-notes/limited").with(user(owner))).andExpect(status().isOk());
        mockMvc
            .perform(get("/api/example-notes/limited").with(user(owner)))
            .andExpect(status().isTooManyRequests())
            .andExpect(header().string("Retry-After", matchesPattern("[1-9][0-9]*")))
            .andExpect(jsonPath("$.type").value("/problems/too-many-requests"))
            .andExpect(jsonPath("$.errorKey").value("error.tooManyRequests"));
        // Andere Personen haben eigene Zähler
        mockMvc.perform(get("/api/example-notes/limited").with(user(TestIds.owner()))).andExpect(status().isOk());
    }

    @Test
    void actuatorProbesArePublicAndLoggersNeedAdmin() throws Exception {
        mockMvc.perform(get("/management/health/liveness")).andExpect(status().isOk());
        mockMvc.perform(get("/management/health/readiness")).andExpect(status().isOk());
        mockMvc.perform(get("/management/loggers")).andExpect(status().isUnauthorized());
        mockMvc
            .perform(get("/management/loggers").with(oidcLogin().authorities(new org.springframework.security.core.authority.SimpleGrantedAuthority("ROLE_ADMIN"))))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.levels", org.hamcrest.Matchers.hasItems("INFO", "DEBUG")));
    }

    @Test
    void databaseErrorsDoNotCarryValues(CapturedOutput output) {
        // Eigene Tabelle statt temporärer: Jeder Aufruf kann eine andere Verbindung aus dem Pool nutzen
        jdbc.execute("create table cross_cutting_secret (text varchar(100) constraint ux_cross_cutting_secret_text unique)");
        try {
            jdbc.update("insert into cross_cutting_secret (text) values (?)", "Mein geheimes Gewicht 140 kg");
            assertThatThrownBy(() -> jdbc.update("insert into cross_cutting_secret (text) values (?)", "Mein geheimes Gewicht 140 kg"))
                .isInstanceOf(DataIntegrityViolationException.class)
                .hasStackTraceContaining("ux_cross_cutting_secret_text")
                .satisfies(exception -> {
                    for (Throwable cause = exception; cause != null; cause = cause.getCause()) {
                        assertThat(String.valueOf(cause.getMessage())).doesNotContain("geheimes Gewicht");
                    }
                });
        } finally {
            jdbc.execute("drop table cross_cutting_secret");
        }
        assertThat(output.getAll()).doesNotContain("geheimes Gewicht");
    }
}
