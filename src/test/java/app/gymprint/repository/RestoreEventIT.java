package app.gymprint.repository;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;

/**
 * Wiederherstellung (#125, docs/03 B7): Eine Zeile in {@code restore_event} beginnt eine neue Sync-Epoche, die Geräte
 * in jeder Antwort der Änderungsfolge sehen, und sperrt Benachrichtigungen zu Anlässen davor. Der Zeitpunkt liegt weit
 * in der Vergangenheit, damit andere Tests der gemeinsamen Datenbank weiter benachrichtigen.
 */
class RestoreEventIT extends AbstractRepositoryIT {

    private static final Instant RESTORED = Instant.parse("2001-06-01T00:00:00Z");

    @Autowired
    private RestoreEventStore restores;

    @Autowired
    private JdbcTemplate jdbc;

    private UUID recorded;

    @AfterEach
    void forgetRestore() {
        if (recorded != null) {
            jdbc.update("delete from restore_event where id = ?", recorded);
        }
    }

    @Test
    void aRestoreStartsANewEpochAndBlocksOlderNotifications() throws Exception {
        TestUser user = newUser();
        String before = restores.epoch();

        recorded = restores.record(RESTORED, "test", true);

        assertThat(restores.epoch()).isEqualTo(recorded.toString()).isNotEqualTo(before);
        assertThat(restores.mayNotify(RESTORED.minusSeconds(1))).isFalse();
        assertThat(restores.mayNotify(RESTORED)).isTrue();
        assertThat(restores.mayNotify(Instant.now())).isTrue();
        mockMvc
            .perform(get("/api/sync/changes").param("since", "0").with(user.login()))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.epoch").value(recorded.toString()));
        assertThat(restores.openReconciliations()).extracting(RestoreEventStore.RestoreEvent::id).contains(recorded);
    }
}
