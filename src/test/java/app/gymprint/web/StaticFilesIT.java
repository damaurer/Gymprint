package app.gymprint.web;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.test.AbstractRepositoryIT;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

/** Akzeptanzkriterium aus #38: Cache-Header für Dateien mit und ohne Hash, unverändert für die API. */
class StaticFilesIT extends AbstractRepositoryIT {

    @Autowired
    private MockMvc mockMvc;

    @Test
    void hashedFilesAreImmutableForAYear() throws Exception {
        mockMvc
            .perform(get("/cachetest-AbCdEf12.js"))
            .andExpect(status().isOk())
            .andExpect(header().string(HttpHeaders.CACHE_CONTROL, "max-age=31536000, public, immutable"))
            .andExpect(header().doesNotExist(HttpHeaders.PRAGMA));
    }

    @Test
    void filesWithoutHashAreRevalidated() throws Exception {
        mockMvc
            .perform(get("/cachetest.webmanifest"))
            .andExpect(status().isOk())
            .andExpect(header().string(HttpHeaders.CACHE_CONTROL, "no-cache"));
    }

    @Test
    void apiKeepsNoStore() throws Exception {
        mockMvc.perform(get("/api/account")).andExpect(header().string(HttpHeaders.CACHE_CONTROL, containsString("no-store")));
    }
}
