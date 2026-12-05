package app.gymprint.config;

import javax.sql.DataSource;
import net.javacrumbs.shedlock.core.LockProvider;
import net.javacrumbs.shedlock.provider.jdbctemplate.JdbcTemplateLockProvider;
import net.javacrumbs.shedlock.spring.annotation.EnableSchedulerLock;
import org.springframework.boot.autoconfigure.condition.ConditionalOnBooleanProperty;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.EnableScheduling;

/**
 * Geplante Aufgaben (#46, ADR 0021). Jede Aufgabe mit {@code @SchedulerLock} läuft auch bei mehreren Instanzen nur
 * einmal; die Sperre liegt in der Tabelle {@code shedlock} und nutzt die Uhr der Datenbank.
 *
 * <p>{@code gymprint.scheduling.enabled=false} schaltet alle geplanten Aufgaben ab, z. B. für den Start gegen eine
 * wiederhergestellte Datenbank in der Wiederherstellungsprobe (#125, {@code ops/backup/bin/gymprint-backup probe}):
 * kein Versand, keine Aufbewahrung, keine Neuberechnung.
 */
@Configuration(proxyBeanMethods = false)
@EnableSchedulerLock(defaultLockAtMostFor = "PT30M")
public class SchedulingConfiguration {

    @Bean
    LockProvider lockProvider(DataSource dataSource) {
        return new JdbcTemplateLockProvider(
            JdbcTemplateLockProvider.Configuration.builder().withJdbcTemplate(new JdbcTemplate(dataSource)).usingDbTime().build()
        );
    }

    @Configuration(proxyBeanMethods = false)
    @EnableScheduling
    @ConditionalOnBooleanProperty(name = "gymprint.scheduling.enabled", matchIfMissing = true)
    static class Enabled {}
}
