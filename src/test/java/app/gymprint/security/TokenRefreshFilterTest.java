package app.gymprint.security;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import jakarta.servlet.FilterChain;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.oauth2.client.ClientAuthorizationException;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.authentication.OAuth2AuthenticationToken;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.user.DefaultOAuth2User;
import org.springframework.security.web.AuthenticationEntryPoint;

class TokenRefreshFilterTest {

    private final OAuth2AuthorizedClientManager clients = mock(OAuth2AuthorizedClientManager.class);
    private final AuthenticationEntryPoint unauthorized = (request, response, e) -> response.setStatus(401);
    private final TokenRefreshFilter filter = new TokenRefreshFilter(clients, unauthorized);
    private final FilterChain chain = mock(FilterChain.class);
    private final MockHttpSession session = new MockHttpSession();
    private final MockHttpServletRequest request = new MockHttpServletRequest("GET", "/api/account");
    private final MockHttpServletResponse response = new MockHttpServletResponse();

    @BeforeEach
    void signIn() {
        var user = new DefaultOAuth2User(List.of(new SimpleGrantedAuthority("ROLE_USER")), Map.of("sub", "s1"), "sub");
        SecurityContextHolder.getContext().setAuthentication(new OAuth2AuthenticationToken(user, user.getAuthorities(), "keycloak"));
        request.setSession(session);
    }

    @AfterEach
    void clear() {
        SecurityContextHolder.clearContext();
    }

    @Test
    void passesWhenTheTokenIsValidOrRefreshed() throws Exception {
        when(clients.authorize(any())).thenReturn(mock(OAuth2AuthorizedClient.class));
        filter.doFilter(request, response, chain);
        verify(chain).doFilter(request, response);
        assertThat(session.isInvalid()).isFalse();
    }

    @Test
    void signsOutWhenKeycloakRejectsTheRefreshToken() throws Exception {
        when(clients.authorize(any())).thenThrow(new ClientAuthorizationException(new OAuth2Error("invalid_grant"), "keycloak"));
        filter.doFilter(request, response, chain);
        assertThat(response.getStatus()).isEqualTo(401);
        assertThat(session.isInvalid()).isTrue();
        assertThat(SecurityContextHolder.getContext().getAuthentication()).isNull();
        verify(chain, org.mockito.Mockito.never()).doFilter(any(), any());
    }

    @Test
    void keepsTheSessionWhenKeycloakIsUnreachable() throws Exception {
        when(clients.authorize(any())).thenThrow(new ClientAuthorizationException(new OAuth2Error("invalid_token_response"), "keycloak"));
        filter.doFilter(request, response, chain);
        verify(chain).doFilter(request, response);
        assertThat(session.isInvalid()).isFalse();
    }

    @Test
    void ignoresRequestsOutsideTheApi() throws Exception {
        var page = new MockHttpServletRequest("GET", "/settings");
        filter.doFilter(page, response, chain);
        verify(chain).doFilter(page, response);
        verify(clients, org.mockito.Mockito.never()).authorize(any());
    }
}
