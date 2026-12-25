package app.gymprint.config;

import static org.assertj.core.api.Assertions.assertThat;

import app.gymprint.web.rest.errors.ProblemResponseWriter;
import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.JWSHeader;
import com.nimbusds.jose.crypto.RSASSASigner;
import com.nimbusds.jose.jwk.gen.RSAKeyGenerator;
import com.nimbusds.jwt.JWTClaimsSet;
import com.nimbusds.jwt.SignedJWT;
import java.net.ServerSocket;
import java.time.Clock;
import java.time.Instant;
import java.util.Date;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.authentication.AuthenticationServiceException;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthenticationToken;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationProvider;
import tools.jackson.databind.json.JsonMapper;

/** Keycloak nicht erreichbar: 503 statt 401, damit die App angemeldet bleibt (#3442). */
class AppApiSecurityConfigurationTest {

    @Test
    void unreachableKeysAreAnOutageAndNotAnInvalidToken() throws Exception {
        int closedPort;
        try (ServerSocket socket = new ServerSocket(0)) {
            closedPort = socket.getLocalPort();
        }
        String issuer = "http://localhost:" + closedPort;
        JwtDecoder decoder = AppApiSecurityConfiguration.decoder(issuer, issuer + "/certs", "gymprint-api", Clock.systemUTC());
        var key = new RSAKeyGenerator(2048).keyID("k").generate();
        var jwt = new SignedJWT(
            new JWSHeader.Builder(JWSAlgorithm.RS256).keyID("k").build(),
            new JWTClaimsSet.Builder().issuer(issuer).audience("gymprint-api").subject("person").expirationTime(Date.from(Instant.now().plusSeconds(60))).build()
        );
        jwt.sign(new RSASSASigner(key));
        var provider = new JwtAuthenticationProvider(decoder);
        var filter = new AppApiSecurityConfiguration.KeycloakOutageFilter(new ProblemResponseWriter(JsonMapper.builder().build()));
        var response = new MockHttpServletResponse();

        filter.doFilter(new MockHttpServletRequest(), response, (request, ignored) -> provider.authenticate(new BearerTokenAuthenticationToken(jwt.serialize())));

        assertThat(response.getStatus()).isEqualTo(503);
        assertThat(response.getContentAsString()).contains("/problems/keycloak-unavailable");
    }

    @Test
    void otherFailuresPassThrough() {
        var filter = new AppApiSecurityConfiguration.KeycloakOutageFilter(new ProblemResponseWriter(JsonMapper.builder().build()));
        org.assertj.core.api.Assertions.assertThatThrownBy(() ->
            filter.doFilter(new MockHttpServletRequest(), new MockHttpServletResponse(), (request, response) -> {
                throw new IllegalStateException("anderer Fehler");
            })
        )
            .isInstanceOf(IllegalStateException.class)
            .isNotInstanceOf(AuthenticationServiceException.class);
    }
}
