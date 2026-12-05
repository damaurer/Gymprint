package app.gymprint.web.filter;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.springframework.mock.web.MockHttpServletRequest;

class SpaWebFilterTest {

    @ParameterizedTest
    @CsvSource(
        {
            "GET, /plans, true",
            "GET, /plans/42/exercise/7, true",
            "GET, /, false",
            "GET, /main-ABC.js, false",
            "GET, /api/account, false",
            "GET, /apiary, true",
            "GET, /management/health, false",
            "GET, /oauth2/authorization/keycloak, false",
            "GET, /login/oauth2/code/keycloak, false",
            "POST, /plans, false",
        }
    )
    void detectsAppRoutes(String method, String path, boolean expected) {
        assertThat(SpaWebFilter.isAppRoute(new MockHttpServletRequest(method, path))).isEqualTo(expected);
    }

    @ParameterizedTest
    @CsvSource({ "POST, /share-target, true", "GET, /share-target, false", "POST, /share-target/x, false" })
    void detectsTheShareTarget(String method, String path, boolean expected) {
        assertThat(SpaWebFilter.isShareTarget(new MockHttpServletRequest(method, path))).isEqualTo(expected);
    }
}
