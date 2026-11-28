package app.gymprint.rival.service;

import app.gymprint.admin.service.AdminArea;
import app.gymprint.rival.repository.RivalReportStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/**
 * Bereiche der Administration aus dem Kontrahenten-Modus (#121): Reaktionsvorlagen (ohne offene Punkte) und
 * Kontrahenten-Meldungen (offene Meldungen zählen in der Prüfliste).
 */
@Configuration(proxyBeanMethods = false)
class RivalAdminAreas {

    static final String REACTIONS = "reactions";
    static final String REPORTS = "rivalReports";

    @Bean
    AdminArea rivalReactionsArea() {
        return () -> REACTIONS;
    }

    @Bean
    AdminArea rivalReportsArea(RivalReportStore reports) {
        return new AdminArea() {
            @Override
            public String key() {
                return REPORTS;
            }

            @Override
            public long openItems() {
                return reports.countOpen();
            }
        };
    }
}
