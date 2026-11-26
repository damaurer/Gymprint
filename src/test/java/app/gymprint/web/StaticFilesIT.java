package app.gymprint.web;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.multipart;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.test.AbstractRepositoryIT;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.HttpHeaders;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.test.web.servlet.MockMvc;

/**
 * Akzeptanzkriterium aus #38: Cache-Header für Dateien mit und ohne Hash, unverändert für die API. Dazu der Rückfall
 * des Share Targets ohne Service Worker (#63).
 */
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

    @Test
    void shareTargetWithoutServiceWorkerRedirectsToTheImportDialog() throws Exception {
        var file = new MockMultipartFile("file", "push.gymprint.json", "application/json", "{}".getBytes());
        mockMvc
            .perform(multipart("/share-target").file(file))
            .andExpect(status().isSeeOther())
            .andExpect(header().string(HttpHeaders.LOCATION, "/plans?import=shared"));
    }

    @Test
    void otherPostsStillNeedTheCsrfToken() throws Exception {
        mockMvc.perform(post("/share-target/other")).andExpect(status().isForbidden());
    }
}
