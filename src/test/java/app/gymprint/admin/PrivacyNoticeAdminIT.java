package app.gymprint.admin;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.oidcLogin;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.account.PrivacyTestSupport;
import app.gymprint.account.service.PrivacyNoticeService;
import app.gymprint.security.AuthoritiesConstants;
import app.gymprint.test.AbstractRepositoryIT;
import com.jayway.jsonpath.JsonPath;
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.request.RequestPostProcessor;

/** Datenschutzhinweise in der Administration (#45, FA-ADM-03): anlegen, ändern, aktivieren, unveränderlich. */
class PrivacyNoticeAdminIT extends AbstractRepositoryIT {

    private static final String BASE = "/api/admin/privacy-notices";

    @Autowired
    private PrivacyNoticeService notices;

    private static RequestPostProcessor admin() {
        return oidcLogin().authorities(new SimpleGrantedAuthority(AuthoritiesConstants.USER), new SimpleGrantedAuthority(AuthoritiesConstants.ADMIN));
    }

    @BeforeEach
    void noOpenDraft() {
        // Liegengebliebene Entwürfe aus abgebrochenen Läufen (wiederverwendeter Container) stören den Ablauf
        if (notices.openDrafts() > 0) {
            PrivacyTestSupport.activateNewVersion(notices);
        }
    }

    @Test
    void onlyAdminsMaintainNotices() throws Exception {
        mockMvc.perform(get(BASE).with(newUser().login())).andExpect(status().isForbidden());
        mockMvc
            .perform(post(BASE).with(newUser().login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(draft("a", "b")))
            .andExpect(status().isForbidden());
        mockMvc.perform(get(BASE)).andExpect(status().isUnauthorized());
    }

    @Test
    void draftIsEditableUntilActivatedThenImmutable() throws Exception {
        int before = notices.currentVersion();

        String created = mockMvc
            .perform(post(BASE).with(admin()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(draft("# Entwurf", "# Draft")))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.noticeVersion").value(before + 1))
            .andExpect(jsonPath("$.validFrom").doesNotExist())
            .andReturn()
            .getResponse()
            .getContentAsString();
        String id = JsonPath.read(created, "$.id");

        // Ein Entwurf zur Zeit; die Übersicht zählt ihn als offenen Punkt
        mockMvc
            .perform(post(BASE).with(admin()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(draft("x", "y")))
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.errorKey").value("error.privacy.draftExists"));
        mockMvc
            .perform(get("/api/admin/overview").with(admin()))
            .andExpect(jsonPath("$.areas[?(@.key == 'privacy')].openItems").value(1));

        // Ein Entwurf ist noch nicht aktuell
        mockMvc.perform(get("/api/public/privacy-notice")).andExpect(jsonPath("$.noticeVersion").value(before));

        mockMvc
            .perform(put(BASE + "/{id}", id).with(admin()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(change(0, "# Neu", "# New")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.textDe").value("# Neu"))
            .andExpect(jsonPath("$.version").value(1));
        mockMvc
            .perform(put(BASE + "/{id}", id).with(admin()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(change(0, "alt", "old")))
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.errorKey").value("error.conflict"));

        mockMvc
            .perform(post(BASE + "/{id}/activate", id).with(admin()).with(csrf()))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.validFrom").isNotEmpty());
        assertThat(notices.currentVersion()).isEqualTo(before + 1);
        mockMvc
            .perform(get("/api/public/privacy-notice"))
            .andExpect(jsonPath("$.noticeVersion").value(before + 1))
            .andExpect(jsonPath("$.textEn").value("# New"));

        // Aktiv heißt unveränderlich
        mockMvc
            .perform(put(BASE + "/{id}", id).with(admin()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(change(2, "anders", "other")))
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.type").value("/problems/privacy-notice-locked"))
            .andExpect(jsonPath("$.errorKey").value("error.privacy.noticeLocked"));
        mockMvc
            .perform(post(BASE + "/{id}/activate", id).with(admin()).with(csrf()))
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.errorKey").value("error.privacy.noticeLocked"));

        mockMvc
            .perform(get(BASE).with(admin()))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$[0].noticeVersion").value(before + 1))
            .andExpect(jsonPath("$[0].textDe").value("# Neu"));
    }

    @Test
    void validatesTextsAndUnknownIds() throws Exception {
        mockMvc
            .perform(post(BASE).with(admin()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(draft("", "# Draft")))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.fieldErrors[0].field").value("textDe"));
        mockMvc.perform(get(BASE + "/{id}", UUID.randomUUID()).with(admin())).andExpect(status().isNotFound());
    }

    private static String draft(String de, String en) {
        return "{\"textDe\": \"" + de + "\", \"textEn\": \"" + en + "\"}";
    }

    private static String change(long version, String de, String en) {
        return "{\"version\": " + version + ", \"textDe\": \"" + de + "\", \"textEn\": \"" + en + "\"}";
    }
}
