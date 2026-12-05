package app.gymprint.web;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.test.AbstractRepositoryIT;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

/**
 * Sprachmodell vom eigenen Server (#73, ADR 0046): ohne Anmeldung (Programmdatei, keine Personendaten), mit
 * {@code Range} zum Fortsetzen eines Downloads, und ohne Treffer 404 statt der App-Shell.
 */
class VoiceModelIT extends AbstractRepositoryIT {

    private static final String MODEL = "/voice/models/onnx-community/silero-vad/onnx/model.onnx";

    @Autowired
    private MockMvc mockMvc;

    @Test
    void servesTheModelListWithoutSignIn() throws Exception {
        mockMvc
            .perform(get("/voice/models/model.json"))
            .andExpect(status().isOk())
            .andExpect(header().string(HttpHeaders.CACHE_CONTROL, "no-cache"))
            .andExpect(content().json("{\"version\":\"test\"}"));
    }

    @Test
    void resumesADownloadWithRange() throws Exception {
        mockMvc
            .perform(get(MODEL).header(HttpHeaders.RANGE, "bytes=4000-"))
            .andExpect(status().isPartialContent())
            .andExpect(header().string(HttpHeaders.CONTENT_RANGE, "bytes 4000-4095/4096"))
            .andExpect(header().string(HttpHeaders.CONTENT_LENGTH, "96"));
    }

    @Test
    void ignoresTheChecksumQueryOfTheDownload() throws Exception {
        mockMvc.perform(get(MODEL + "?sha=abc")).andExpect(status().isOk()).andExpect(header().string(HttpHeaders.CONTENT_LENGTH, "4096"));
    }

    @Test
    void unknownFilesAreNotFound() throws Exception {
        mockMvc.perform(get("/voice/models/onnx-community/whisper-base/config.json")).andExpect(status().isNotFound());
        mockMvc.perform(get("/voice/models/../application-test.yml")).andExpect(status().is4xxClientError());
    }
}
