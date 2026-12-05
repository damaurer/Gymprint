package app.gymprint.test;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.account.service.ConsentService;
import app.gymprint.account.service.PrivacyNoticeService;
import app.gymprint.account.service.UserProfileService;
import app.gymprint.config.PhotonStubTestcontainer;
import app.gymprint.config.PostgresTestcontainer;
import jakarta.persistence.EntityManagerFactory;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.security.oauth2.core.oidc.OidcIdToken;
import org.springframework.security.oauth2.core.oidc.user.DefaultOidcUser;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.transaction.support.TransactionTemplate;

/**
 * Basis für Repository- und Dienst-Tests gegen PostgreSQL aus Testcontainers (ADR 0005). Gleiche Konfiguration wie
 * die übrigen Integrationstests, damit Spring den Kontext und damit den Container wiederverwendet.
 *
 * <p>Tests laufen ohne umschließende Transaktion: Jede Aktion committet über {@link #tx}, so wie im Betrieb. Daten
 * werden nicht zurückgerollt; Tests arbeiten deshalb mit eigenen UUIDs ({@link TestIds}) statt mit festen Werten.
 *
 * <p>Eigentümerprinzip (#43, Definition of Done in #2): {@link #newOwner()} legt ein Profil an (Fremdschlüssel
 * {@code owner_id}), {@link #expectNotFoundForOtherUser} prüft mit einer Zeile, dass eine zweite Person 404 erhält.
 */
@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
@Import({ PostgresTestcontainer.class, PhotonStubTestcontainer.class })
public abstract class AbstractRepositoryIT {

    @Autowired
    protected TransactionTemplate tx;

    @Autowired
    protected MockMvc mockMvc;

    @Autowired
    private EntityManagerFactory entityManagerFactory;

    @Autowired
    private UserProfileService profiles;

    @Autowired
    private PrivacyNoticeService privacyNotices;

    @Autowired
    private ConsentService consents;

    /** Hibernate-Statistik (im Profil test eingeschaltet), z. B. um die Zahl der SQL-Anweisungen zu prüfen. */
    protected Statistics statistics() {
        return entityManagerFactory.unwrap(SessionFactory.class).getStatistics();
    }

    /**
     * Neue Person mit Profil, die den aktuellen Datenschutzhinweisen zugestimmt hat (#45), wie nach der ersten
     * Anmeldung und Bestätigung. Ohne Zustimmung: {@link #newUserWithoutConsent()}.
     */
    protected TestUser newUser() {
        TestUser user = newUserWithoutConsent();
        Integer current = privacyNotices.currentVersion();
        if (current != null) {
            consents.accept(user.ownerId(), current);
        }
        return user;
    }

    /** Neue Person mit Profil, aber ohne Einwilligung; Fachendpunkte antworten ihr mit 403 {@code consent-required}. */
    protected TestUser newUserWithoutConsent() {
        String subject = UUID.randomUUID().toString();
        OidcIdToken token = OidcIdToken.withTokenValue("test-token")
            .subject(subject)
            .claim("name", "Test Person")
            .issuedAt(Instant.now())
            .expiresAt(Instant.now().plusSeconds(300))
            .build();
        return new TestUser(subject, profiles.profileIdFor(new DefaultOidcUser(List.of(), token)));
    }

    /** {@code ownerId} einer neuen Person mit Profil, z. B. für Builder und Dienste. */
    protected UUID newOwner() {
        return newUser().ownerId();
    }

    /**
     * Eine zweite Person erhält auf die Anfrage 404 als Problem Details, nicht 403 und nicht die Daten (docs/02 §3.2).
     * Pflicht für jede neue Ressource, z. B. {@code expectNotFoundForOtherUser(get("/api/plans/{id}", id))}.
     */
    protected void expectNotFoundForOtherUser(MockHttpServletRequestBuilder request) throws Exception {
        mockMvc
            .perform(request.with(newUser().login()).with(csrf()))
            .andExpect(status().isNotFound())
            .andExpect(jsonPath("$.errorKey").value("error.notFound"));
    }
}
