package app.gymprint.test;

import app.gymprint.config.PostgresTestcontainer;
import jakarta.persistence.EntityManagerFactory;
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;
import org.springframework.beans.factory.annotation.Autowired;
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
 */
@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
@Import(PostgresTestcontainer.class)
public abstract class AbstractRepositoryIT {

    @Autowired
    protected TransactionTemplate tx;

    @Autowired
    private EntityManagerFactory entityManagerFactory;

    /** Hibernate-Statistik (im Profil test eingeschaltet), z. B. um die Zahl der SQL-Anweisungen zu prüfen. */
    protected Statistics statistics() {
        return entityManagerFactory.unwrap(SessionFactory.class).getStatistics();
    }
}
