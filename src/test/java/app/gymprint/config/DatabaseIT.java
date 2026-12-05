package app.gymprint.config;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;

/** Schema aus Liquibase im Testcontainer: Erweiterungen vorhanden, Entwicklungsdaten nicht. */
@SpringBootTest
@ActiveProfiles("test")
@Import(PostgresTestcontainer.class)
class DatabaseIT {

    @Autowired
    private JdbcTemplate jdbc;

    @Test
    void searchExtensionsAreAvailable() {
        List<String> extensions = jdbc.queryForList("SELECT extname FROM pg_extension", String.class);
        assertThat(extensions).contains("pg_trgm", "unaccent");
        assertThat(jdbc.queryForObject("SELECT unaccent('Übung Bankdrücken')", String.class)).isEqualTo("Ubung Bankdrucken");
        assertThat(jdbc.queryForObject("SELECT similarity('Kniebeuge', 'Kniebeugen') > 0.5", Boolean.class)).isTrue();
    }

    @Test
    void devDataIsNotLoadedInTests() {
        Integer devChangeSets = jdbc.queryForObject(
            "SELECT count(*) FROM databasechangelog WHERE contexts LIKE '%dev%'",
            Integer.class
        );
        assertThat(devChangeSets).isZero();
    }
}
