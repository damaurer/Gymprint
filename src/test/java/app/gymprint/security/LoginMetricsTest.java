package app.gymprint.security;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

/** Fehlercodes der Anmeldung als Tag mit begrenzter Kardinalität (#124). */
class LoginMetricsTest {

    @Test
    void keepsOAuthErrorCodesAndFoldsEverythingElse() {
        assertThat(LoginMetrics.errorCode("invalid_grant")).isEqualTo("invalid_grant");
        assertThat(LoginMetrics.errorCode("access_denied")).isEqualTo("access_denied");
        assertThat(LoginMetrics.errorCode("[invalid_id_token] Signatur")).isEqualTo("other");
        assertThat(LoginMetrics.errorCode("max@example.org")).isEqualTo("other");
        assertThat(LoginMetrics.errorCode("a".repeat(41))).isEqualTo("other");
        assertThat(LoginMetrics.errorCode(null)).isEqualTo("other");
    }
}
