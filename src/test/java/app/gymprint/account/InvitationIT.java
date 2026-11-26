package app.gymprint.account;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.oidcLogin;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.account.keycloak.KeycloakAdminClient;
import app.gymprint.account.service.InvitationService;
import app.gymprint.config.KeycloakTestcontainer;
import app.gymprint.config.Mailpit;
import app.gymprint.security.AuthoritiesConstants;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.KeycloakBrowser;
import app.gymprint.test.MutableClock;
import app.gymprint.test.TestUser;
import com.jayway.jsonpath.JsonPath;
import dasniko.testcontainers.keycloak.KeycloakContainer;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.keycloak.admin.client.resource.UsersResource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.http.MediaType;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;
import org.springframework.test.web.servlet.request.RequestPostProcessor;

/**
 * Einladungen gegen echten Keycloak und Mailpit (#46): Link kommt an, Passwort setzen, erste Anmeldung, Status
 * „angenommen“; Link nur einmal; Ablauf mit verstellter Uhr und Widerruf hinterlassen keinen Benutzer.
 */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Import({ KeycloakTestcontainer.class, InvitationIT.Clocks.class })
class InvitationIT extends AbstractRepositoryIT {

    private static final String ADMIN_API = "/api/admin/invitations";
    private static final String PASSWORD = "Eingeladen-2026!";

    @TestConfiguration(proxyBeanMethods = false)
    static class Clocks {

        @Bean
        @Primary
        MutableClock testClock() {
            return new MutableClock();
        }
    }

    @LocalServerPort
    private int port;

    @Autowired
    private KeycloakContainer keycloak;

    @Autowired
    private MutableClock clock;

    @Autowired
    private InvitationService invitations;

    @Autowired
    private KeycloakAdminClient keycloakAdmin;

    private TestUser admin;

    @BeforeEach
    void setUp() {
        KeycloakTestcontainer.allowRedirectsTo(keycloak, port);
        admin = newUser();
        invitations.changeMemberQuota(0);
    }

    @AfterEach
    void resetClock() {
        clock.reset();
    }

    @Test
    void invitedPersonSetsPasswordSignsInOnceAndTheInvitationIsAccepted() throws Exception {
        String email = email();
        String id = invite(email);
        assertThat(keycloakUsers().searchByEmail(email, true)).singleElement().satisfies(user -> {
            assertThat(user.isEnabled()).isTrue();
            assertThat(user.getRequiredActions()).contains("UPDATE_PASSWORD", "VERIFY_EMAIL");
        });
        expectStatus(id, "OPEN");

        // Ohne gesetztes Passwort keine Anmeldung
        KeycloakBrowser stranger = new KeycloakBrowser(port, keycloak.getAuthServerUrl());
        assertThat(stranger.submitLogin(stranger.loginPage().body(), email, "").statusCode()).isEqualTo(200);

        // E-Mail im Gymprint-Stil auf Deutsch mit Gültigkeit (#47)
        Mailpit.Message mail = Mailpit.latestMessageTo(email, 1);
        assertThat(mail.subject()).isEqualTo("Deine Einladung zu Gymprint");
        assertThat(mail.text()).contains("Du bist zu Gymprint eingeladen.", "Der Link gilt 7 Tage");
        assertThat(mail.html()).contains("GYMPRINT", "Passwort setzen</a>", "<strong>7 Tage</strong>");

        String link = Mailpit.latestActionLinkTo(email, 1);
        KeycloakBrowser invited = new KeycloakBrowser(port, keycloak.getAuthServerUrl());
        HttpResponse<String> done = invited.completeActions(link, email, PASSWORD, "Ina", "Eingeladen");
        assertThat(done.statusCode()).as(done.body()).isIn(200, 302);
        // Passwort setzen und Profil in der Du-Form des Themes, ohne Sie-Texte aus dem Standard von Keycloak (#47)
        assertThat(invited.actionPages()).anySatisfy(page -> assertThat(page).contains("Passwort setzen", "Passwort fest"))
            .anySatisfy(page -> assertThat(page).contains("Dein Profil"))
            .allSatisfy(page -> assertThat(page).doesNotContainPattern("\\b(Sie|Ihr|Ihre)\\b"));
        assertThat(keycloakUsers().searchByEmail(email, true).getFirst().isEmailVerified()).isTrue();

        // Erste Anmeldung in Gymprint nimmt die Einladung an
        new KeycloakBrowser(port, keycloak.getAuthServerUrl()).signIn(email, PASSWORD);
        expectStatus(id, "ACCEPTED");

        // Der Link funktioniert nur einmal
        HttpResponse<String> again = new KeycloakBrowser(port, keycloak.getAuthServerUrl()).get(link);
        assertThat(again.body()).doesNotContain("password-new");

        // Angenommen lässt sich weder widerrufen noch erneut senden
        mockMvc.perform(post(ADMIN_API + "/{id}/revoke", id).with(admin()).with(csrf())).andExpect(status().isConflict())
            .andExpect(jsonPath("$.errorKey").value("error.invitation.closed"));
        // Ein bestehendes Konto wird erkannt
        mockMvc.perform(invitation(email)).andExpect(status().isConflict()).andExpect(jsonPath("$.errorKey").value("error.invitation.accountExists"));
    }

    @Test
    void duplicateInvitationIsReportedAndResendSendsANewLink() throws Exception {
        String email = email();
        String id = invite(email);
        mockMvc
            .perform(invitation(email.toUpperCase()))
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.errorKey").value("error.invitation.pending"));

        clock.advance(Duration.ofDays(3));
        String resent = mockMvc
            .perform(post(ADMIN_API + "/{id}/resend", id).with(admin()).with(csrf()))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.status").value("OPEN"))
            .andReturn()
            .getResponse()
            .getContentAsString();
        assertThat(Mailpit.latestActionLinkTo(email, 2)).isNotBlank();
        // Neue Frist ab dem erneuten Senden
        assertThat((String) JsonPath.read(resent, "$.expiresAt")).isGreaterThan(clock.instant().plus(Duration.ofDays(6)).toString());
    }

    @Test
    void revokingDeletesTheKeycloakUserAndTheLinkNoLongerWorks() throws Exception {
        String email = email();
        String id = invite(email);
        String link = Mailpit.latestActionLinkTo(email, 1);

        mockMvc
            .perform(post(ADMIN_API + "/{id}/revoke", id).with(admin()).with(csrf()))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.status").value("REVOKED"));
        assertThat(keycloakUsers().searchByEmail(email, true)).isEmpty();
        assertThat(new KeycloakBrowser(port, keycloak.getAuthServerUrl()).get(link).body()).doesNotContain("password-new");
        mockMvc.perform(post(ADMIN_API + "/{id}/resend", id).with(admin()).with(csrf())).andExpect(status().isConflict());

        // Danach ist eine neue Einladung möglich
        invite(email);
    }

    @Test
    void expiredInvitationsLeaveNoAccountButRedeemedOnesCount() throws Exception {
        String unused = email();
        String unusedId = invite(unused);
        String redeemed = email();
        String redeemedId = invite(redeemed);
        new KeycloakBrowser(port, keycloak.getAuthServerUrl()).completeActions(Mailpit.latestActionLinkTo(redeemed, 1), redeemed, PASSWORD, "Rita", "Rechtzeitig");

        clock.advance(Duration.ofDays(7).plusMinutes(1));
        // Vor dem täglichen Lauf zeigt die Liste schon „abgelaufen“
        expectStatus(unusedId, "EXPIRED");

        invitations.expireOverdue();
        expectStatus(unusedId, "EXPIRED");
        assertThat(keycloakUsers().searchByEmail(unused, true)).isEmpty();
        // Link eingelöst, aber noch nicht in Gymprint angemeldet: Konto bleibt, Einladung angenommen
        expectStatus(redeemedId, "ACCEPTED");
        assertThat(keycloakUsers().searchByEmail(redeemed, true)).hasSize(1);

        // Erneut senden legt den Benutzer neu an
        mockMvc
            .perform(post(ADMIN_API + "/{id}/resend", unusedId).with(admin()).with(csrf()))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.status").value("OPEN"));
        assertThat(keycloakUsers().searchByEmail(unused, true)).hasSize(1);
    }

    @Test
    void redeemedInvitationPastItsDeadlineKeepsTheAccountBeforeTheDailyRun() throws Exception {
        String email = email();
        String id = invite(email);
        new KeycloakBrowser(port, keycloak.getAuthServerUrl()).completeActions(Mailpit.latestActionLinkTo(email, 1), email, PASSWORD, "Rita", "Rechtzeitig");
        clock.advance(Duration.ofDays(7).plusMinutes(1));

        // Erneut einladen löscht das eingelöste Konto nicht, sondern meldet es
        mockMvc.perform(invitation(email)).andExpect(status().isConflict()).andExpect(jsonPath("$.errorKey").value("error.invitation.accountExists"));
        assertThat(keycloakUsers().searchByEmail(email, true)).singleElement().satisfies(user -> assertThat(user.isEmailVerified()).isTrue());
        expectStatus(id, "ACCEPTED");

        // Erneut senden schickt keinen neuen Link an ein fertiges Konto
        mockMvc
            .perform(post(ADMIN_API + "/{id}/resend", id).with(admin()).with(csrf()))
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.errorKey").value("error.invitation.closed"));
        assertThat(Mailpit.countTo(email)).isEqualTo(1);
    }

    @Test
    void redeemedInvitationPastItsDeadlineIsNotResentBeforeTheDailyRun() throws Exception {
        String email = email();
        String id = invite(email);
        new KeycloakBrowser(port, keycloak.getAuthServerUrl()).completeActions(Mailpit.latestActionLinkTo(email, 1), email, PASSWORD, "Rita", "Rechtzeitig");
        clock.advance(Duration.ofDays(7).plusMinutes(1));

        mockMvc
            .perform(post(ADMIN_API + "/{id}/resend", id).with(admin()).with(csrf()))
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.errorKey").value("error.invitation.closed"));
        expectStatus(id, "ACCEPTED");
        assertThat(Mailpit.countTo(email)).isEqualTo(1);
    }

    @Test
    void resendingAnExpiredInvitationWhileANewerOneIsOpenReportsThePendingInvitation() throws Exception {
        String email = email();
        String expiredId = invite(email);
        clock.advance(Duration.ofDays(7).plusMinutes(1));
        invitations.expireOverdue();
        invite(email);

        mockMvc
            .perform(post(ADMIN_API + "/{id}/resend", expiredId).with(admin()).with(csrf()))
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.errorKey").value("error.invitation.pending"));
        expectStatus(expiredId, "EXPIRED");
    }

    @Test
    void addressesWithAPlusAreFoundInKeycloak() throws Exception {
        String email = "eingeladen+" + UUID.randomUUID() + "@localhost.test";
        invite(email);
        assertThat(keycloakAdmin.findUserIdByEmail(email)).isPresent();
    }

    @Test
    void membersInviteOnlyWithinTheirQuotaAndSeeOnlyTheirOwn() throws Exception {
        TestUser member = newUser();
        mockMvc
            .perform(get("/api/invitations").with(member.login()))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.quota").value(0))
            .andExpect(jsonPath("$.invitations").isEmpty());
        mockMvc.perform(memberInvitation(member, email())).andExpect(status().isForbidden())
            .andExpect(jsonPath("$.errorKey").value("error.invitation.quotaExceeded"));

        mockMvc
            .perform(put(ADMIN_API + "/policy").with(admin()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"memberQuota\":1}"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.memberQuota").value(1));
        String created = mockMvc
            .perform(memberInvitation(member, email()))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.byAdmin").value(false))
            .andExpect(jsonPath("$.invitedByName").value("Test Person"))
            .andReturn()
            .getResponse()
            .getContentAsString();
        String id = JsonPath.read(created, "$.id");
        mockMvc.perform(memberInvitation(member, email())).andExpect(status().isForbidden());
        mockMvc
            .perform(get("/api/invitations").with(member.login()))
            .andExpect(jsonPath("$.used").value(1))
            .andExpect(jsonPath("$.invitations[0].id").value(id));

        expectNotFoundForOtherUser(post("/api/invitations/{id}/revoke", id));
        expectNotFoundForOtherUser(post("/api/invitations/{id}/resend", id));

        // Widerrufen gibt das Kontingent frei
        mockMvc.perform(post("/api/invitations/{id}/revoke", id).with(member.login()).with(csrf())).andExpect(status().isOk());
        mockMvc.perform(memberInvitation(member, email())).andExpect(status().isCreated());
    }

    @Test
    void onlyAdminsManageInvitations() throws Exception {
        mockMvc.perform(get(ADMIN_API).with(newUser().login())).andExpect(status().isForbidden());
        mockMvc
            .perform(post(ADMIN_API).with(newUser().login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"email\":\"" + email() + "\"}"))
            .andExpect(status().isForbidden());
        mockMvc
            .perform(post(ADMIN_API).with(admin()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"email\":\"keine-adresse\"}"))
            .andExpect(status().isBadRequest());
        mockMvc
            .perform(get("/api/admin/overview").with(admin()))
            .andExpect(jsonPath("$.areas[?(@.key == 'invitations')]").isNotEmpty());
    }

    // --- Hilfen ---

    private RequestPostProcessor admin() {
        return oidcLogin()
            .idToken(token -> token.subject(admin.subject()))
            .authorities(new SimpleGrantedAuthority(AuthoritiesConstants.USER), new SimpleGrantedAuthority(AuthoritiesConstants.ADMIN));
    }

    private static String email() {
        return "eingeladen-" + UUID.randomUUID() + "@localhost.test";
    }

    private MockHttpServletRequestBuilder invitation(String email) {
        return post(ADMIN_API).with(admin()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"email\":\"" + email + "\"}");
    }

    private MockHttpServletRequestBuilder memberInvitation(TestUser member, String email) {
        return post("/api/invitations").with(member.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"email\":\"" + email + "\"}");
    }

    private String invite(String email) throws Exception {
        String created = mockMvc
            .perform(invitation(email))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.status").value("OPEN"))
            .andExpect(jsonPath("$.email").value(email))
            .andExpect(jsonPath("$.byAdmin").value(true))
            .andReturn()
            .getResponse()
            .getContentAsString();
        return JsonPath.read(created, "$.id");
    }

    private void expectStatus(String id, String expected) throws Exception {
        String list = mockMvc.perform(get(ADMIN_API).with(admin())).andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        List<String> status = JsonPath.read(list, "$[?(@.id == '" + id + "')].status");
        assertThat(status).as("Status der Einladung").containsExactly(expected);
    }

    private UsersResource keycloakUsers() {
        return keycloak.getKeycloakAdminClient().realm(KeycloakTestcontainer.REALM).users();
    }
}
