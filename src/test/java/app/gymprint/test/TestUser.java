package app.gymprint.test;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.oidcLogin;

import java.util.UUID;
import org.springframework.test.web.servlet.request.RequestPostProcessor;

/**
 * Angemeldete Testperson mit Profil ({@link AbstractRepositoryIT#newUser()}): {@code ownerId} für Dienste und
 * Builder, {@link #login()} für MockMvc. Jede Person bekommt ein eigenes Keycloak-Subject.
 */
public record TestUser(String subject, UUID ownerId) {
    /** Anmeldung für MockMvc; {@code CurrentUserService} findet darüber das Profil. */
    public RequestPostProcessor login() {
        return oidcLogin().idToken(token -> token.subject(subject).claim("preferred_username", "test-" + subject));
    }
}
