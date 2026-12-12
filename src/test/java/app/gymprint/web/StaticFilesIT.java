package app.gymprint.web;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.multipart;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import static org.assertj.core.api.Assertions.assertThat;

import app.gymprint.test.AbstractRepositoryIT;
import java.nio.file.Files;
import java.nio.file.attribute.FileTime;
import java.time.Instant;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.core.io.ClassPathResource;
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

    /**
     * Jib setzt im Image jede Datei auf 1970-01-01T00:00:01Z. Mit {@code Last-Modified} beantwortete der Server jede
     * Nachfrage mit 304, und der Browser behielt Übersetzungen alter Versionen (roher Schlüssel
     * {@code onboardingInvite.steps.questions} nach dem Update). Maßgeblich ist deshalb das ETag aus dem Inhalt.
     */
    @Test
    void filesWithoutHashAreRevalidatedByContentNotByFileTime() throws Exception {
        var file = new ClassPathResource("static/cachetest.webmanifest").getFile().toPath();
        Files.setLastModifiedTime(file, FileTime.from(Instant.ofEpochSecond(1)));

        var first = mockMvc
            .perform(get("/cachetest.webmanifest").header(HttpHeaders.IF_MODIFIED_SINCE, "Thu, 01 Jan 1970 00:00:01 GMT"))
            .andExpect(status().isOk())
            .andExpect(header().doesNotExist(HttpHeaders.LAST_MODIFIED))
            .andExpect(header().exists(HttpHeaders.ETAG))
            .andReturn()
            .getResponse();
        assertThat(first.getContentLength()).isPositive();

        String etag = first.getHeader(HttpHeaders.ETAG);
        mockMvc
            .perform(get("/cachetest.webmanifest").header(HttpHeaders.IF_NONE_MATCH, etag))
            .andExpect(status().isNotModified())
            .andExpect(header().string(HttpHeaders.CACHE_CONTROL, "no-cache"));
        mockMvc
            .perform(get("/cachetest.webmanifest").header(HttpHeaders.IF_NONE_MATCH, "\"0older\""))
            .andExpect(status().isOk())
            .andExpect(header().string(HttpHeaders.ETAG, etag));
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
