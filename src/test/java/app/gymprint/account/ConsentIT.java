package app.gymprint.account;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.account.data.UserDataRegistry;
import app.gymprint.account.service.ConsentService;
import app.gymprint.account.service.ConsentStatusDto;
import app.gymprint.account.service.PrivacyNoticeService;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestIds;
import app.gymprint.test.TestUser;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;

/** Akzeptanzkriterien aus #45: Einwilligung vor der Nutzung, erneute Abfrage bei neuer Fassung, öffentliche Hinweise. */
class ConsentIT extends AbstractRepositoryIT {

    @Autowired
    private PrivacyNoticeService notices;

    @Autowired
    private ConsentService consents;

    @Autowired
    private UserDataRegistry registry;

    @Test
    void currentNoticeIsPublicInBothLanguages() throws Exception {
        mockMvc
            .perform(get("/api/public/privacy-notice"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.noticeVersion").value(notices.currentVersion()))
            .andExpect(jsonPath("$.textDe").isNotEmpty())
            .andExpect(jsonPath("$.textEn").isNotEmpty())
            .andExpect(jsonPath("$.validFrom").isNotEmpty())
            // Nur der Inhalt, keine internen Kennungen
            .andExpect(jsonPath("$.id").doesNotExist());
    }

    @Test
    void initialNoticeCoversFaAuth07() {
        String text = notices.list().stream().filter(notice -> notice.noticeVersion() == 1).findFirst().orElseThrow().textDe();
        assertThat(text).contains("Server in Deutschland", "anonymisierte Angaben", "Push", "nur auf deinem Gerät", "Kontrahenten-Modus");
    }

    @Test
    void newPersonMustConfirmBeforeUsingTheApp() throws Exception {
        TestUser person = newUserWithoutConsent();
        int current = notices.currentVersion();

        mockMvc
            .perform(get("/api/account/consent").with(person.login()))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.currentVersion").value(current))
            .andExpect(jsonPath("$.acceptedVersion").doesNotExist())
            .andExpect(jsonPath("$.required").value(true));
        // Fachendpunkte lehnt der Server mit eigenem Problemtyp ab, das Konto bleibt erreichbar
        mockMvc
            .perform(businessEndpoint().with(person.login()))
            .andExpect(status().isForbidden())
            .andExpect(jsonPath("$.type").value("/problems/consent-required"))
            .andExpect(jsonPath("$.errorKey").value("error.privacy.consentRequired"));
        mockMvc.perform(get("/api/account").with(person.login())).andExpect(status().isOk());

        mockMvc
            .perform(accept(person, current))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.acceptedVersion").value(current))
            .andExpect(jsonPath("$.acceptedAt").isNotEmpty())
            .andExpect(jsonPath("$.required").value(false));
        mockMvc.perform(businessEndpoint().with(person.login())).andExpect(status().isNotFound());

        // Version und Zeitpunkt sind gespeichert; eine zweite Bestätigung legt nichts doppelt an
        mockMvc.perform(accept(person, current)).andExpect(status().isOk());
        assertThat(consents.status(person.ownerId()).acceptedVersion()).isEqualTo(current);
        assertThat(registry.count(person.ownerId())).containsEntry("consent", 1L);
    }

    @Test
    void outdatedOrUnknownVersionIsAConflict() throws Exception {
        TestUser person = newUserWithoutConsent();
        mockMvc
            .perform(accept(person, notices.currentVersion() + 100))
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.errorKey").value("error.privacy.consentOutdated"));
        mockMvc
            .perform(post("/api/account/consent").with(person.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{}"))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.fieldErrors[0].field").value("noticeVersion"));
        assertThat(consents.status(person.ownerId()).required()).isTrue();
    }

    @Test
    void newVersionAsksAgainEvenWithinTheSameSession() throws Exception {
        TestUser person = newUserWithoutConsent();
        MockHttpSession session = new MockHttpSession();
        int previous = notices.currentVersion();
        mockMvc.perform(accept(person, previous).session(session)).andExpect(status().isOk());
        mockMvc.perform(businessEndpoint().with(person.login()).session(session)).andExpect(status().isNotFound());

        int next = PrivacyTestSupport.activateNewVersion(notices).noticeVersion();

        mockMvc
            .perform(businessEndpoint().with(person.login()).session(session))
            .andExpect(status().isForbidden())
            .andExpect(jsonPath("$.type").value("/problems/consent-required"));
        ConsentStatusDto status = consents.status(person.ownerId());
        assertThat(status.currentVersion()).isEqualTo(next);
        assertThat(status.acceptedVersion()).isEqualTo(previous);
        assertThat(status.required()).isTrue();

        mockMvc.perform(accept(person, next).session(session)).andExpect(status().isOk());
        mockMvc.perform(businessEndpoint().with(person.login()).session(session)).andExpect(status().isNotFound());
    }

    @Test
    void consentEndpointsRequireSignIn() throws Exception {
        mockMvc.perform(get("/api/account/consent")).andExpect(status().isUnauthorized());
        mockMvc
            .perform(post("/api/account/consent").with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"noticeVersion\": 1}"))
            .andExpect(status().isUnauthorized());
    }

    /** Ein Fachendpunkt aus dem Beispielmodul: mit Einwilligung 404 (fremde ID), ohne 403. */
    private static MockHttpServletRequestBuilder businessEndpoint() {
        return get("/api/example-notes/{id}", TestIds.id());
    }

    private MockHttpServletRequestBuilder accept(TestUser person, int version) {
        return post("/api/account/consent")
            .with(person.login())
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"noticeVersion\": " + version + "}");
    }

}
