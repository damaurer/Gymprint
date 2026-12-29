package app.gymprint.security;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.header;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withServerError;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withStatus;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.security.authentication.AuthenticationServiceException;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.server.resource.InvalidBearerTokenException;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

/** Profilabgleich je Token und Rückfrage bei Keycloak, wenn das Profil fehlt (#3442). */
class AppTokenAuthenticatorTest {

    private static final String USER_INFO = "https://login.example.org/userinfo";

    private final RestClient.Builder client = RestClient.builder();
    private final MockRestServiceServer keycloak = MockRestServiceServer.bindTo(client).build();
    private final List<String> synced = new ArrayList<>();
    private boolean exists = true;
    private final AppTokenAuthenticator authenticator = new AppTokenAuthenticator(subject -> exists, user -> synced.add(user.getSubject()), client.build(), USER_INFO);

    @Test
    void syncsTheProfileOncePerToken() {
        var first = authenticator.convert(token("a"));
        authenticator.convert(token("a"));
        authenticator.convert(token("b"));

        assertThat(synced).containsExactly("person", "person");
        assertThat(first.getName()).isEqualTo("person");
        assertThat(first.getAuthorities()).extracting(Object::toString).containsExactly("ROLE_USER");
        keycloak.verify();
    }

    @Test
    void asksKeycloakBeforeCreatingAProfile() {
        exists = false;
        keycloak.expect(requestTo(USER_INFO)).andExpect(header("Authorization", "Bearer token-a")).andRespond(withSuccess());
        authenticator.convert(token("a"));
        assertThat(synced).containsExactly("person");
        keycloak.verify();
    }

    @Test
    void endedAccountIsAnInvalidToken() {
        exists = false;
        keycloak.expect(requestTo(USER_INFO)).andRespond(withStatus(HttpStatus.UNAUTHORIZED));
        assertThatThrownBy(() -> authenticator.convert(token("a"))).isInstanceOf(InvalidBearerTokenException.class);
        assertThat(synced).isEmpty();
    }

    @Test
    void keycloakOutageIsNotAnInvalidToken() {
        exists = false;
        keycloak.expect(requestTo(USER_INFO)).andRespond(withServerError());
        assertThatThrownBy(() -> authenticator.convert(token("a"))).isInstanceOf(AuthenticationServiceException.class);
        assertThat(synced).isEmpty();
    }

    private static Jwt token(String id) {
        Instant now = Instant.now();
        return Jwt.withTokenValue("token-" + id).header("alg", "RS256").jti(id).subject("person").claim("roles", List.of("ROLE_USER", "offline_access")).issuedAt(now).expiresAt(now.plusSeconds(300)).build();
    }
}
