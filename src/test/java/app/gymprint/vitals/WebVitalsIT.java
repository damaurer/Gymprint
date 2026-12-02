package app.gymprint.vitals;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.test.AbstractRepositoryIT;
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;

/** Web Vitals aus dem Betrieb (#126, ADR 0099): ohne Anmeldung, nur begrenzte Labels, unplausible Werte verworfen. */
class WebVitalsIT extends AbstractRepositoryIT {

    @Autowired
    private MeterRegistry meters;

    @Test
    void recordsVitalsPerAreaAndDeviceWithoutSignIn() throws Exception {
        long before = count("gymprint.web.vitals.lcp", "/gyms/:id", "phone");
        send("{\"route\":\"/gyms/:id\",\"device\":\"phone\",\"lcp\":1800,\"inp\":120,\"cls\":0.02}").andExpect(status().isNoContent());

        assertThat(count("gymprint.web.vitals.lcp", "/gyms/:id", "phone")).isEqualTo(before + 1);
        assertThat(count("gymprint.web.vitals.inp", "/gyms/:id", "phone")).isPositive();
        assertThat(count("gymprint.web.vitals.cls", "/gyms/:id", "phone")).isPositive();
    }

    @Test
    void unknownRoutesAndDevicesBecomeOtherAndImplausibleValuesAreDropped() throws Exception {
        long other = count("gymprint.web.vitals.inp", "other", "other");
        long lcpOther = count("gymprint.web.vitals.lcp", "other", "other");
        send("{\"route\":\"/max.mustermann@example.org/123\",\"device\":\"fridge\",\"inp\":80,\"lcp\":999999}").andExpect(status().isNoContent());

        assertThat(count("gymprint.web.vitals.inp", "other", "other")).isEqualTo(other + 1);
        assertThat(count("gymprint.web.vitals.lcp", "other", "other")).isEqualTo(lcpOther);
        assertThat(meters.find("gymprint.web.vitals.inp").meters())
            .allSatisfy(meter -> assertThat(meter.getId().getTag("route")).doesNotContain("@").doesNotContain("123"));
    }

    @Test
    void rejectsRequestsWithoutRoute() throws Exception {
        send("{\"device\":\"phone\",\"lcp\":1000}").andExpect(status().isBadRequest());
    }

    private org.springframework.test.web.servlet.ResultActions send(String body) throws Exception {
        return mockMvc.perform(post("/api/public/vitals").with(csrf()).contentType(MediaType.APPLICATION_JSON).content(body));
    }

    private long count(String name, String route, String device) {
        DistributionSummary summary = meters.find(name).tag("route", route).tag("device", device).summary();
        return summary == null ? 0 : summary.count();
    }
}
