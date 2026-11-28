package app.gymprint.admin.service;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/**
 * Bereiche ohne eigenen Zähler: Betrieb (FA-ADM-04), Kennzahlen (FA-ADM-05, #103) und Einladungen (FA-AUTH-09, #46). Benutzer zählt
 * {@link UsersAdminArea}.
 */
@Configuration(proxyBeanMethods = false)
class CoreAdminAreas {

    static final String OPERATIONS = "operations";
    /** Einladungen (#46); offene Einladungen warten auf die eingeladene Person, nicht auf die Administration. */
    static final String INVITATIONS = "invitations";

    @Bean
    AdminArea operationsArea() {
        return () -> OPERATIONS;
    }

    /** Kennzahlen (#103, FA-ADM-05); ohne offene Punkte. */
    static final String KPIS = "kpis";

    @Bean
    AdminArea kpisArea() {
        return () -> KPIS;
    }

    @Bean
    AdminArea invitationsArea() {
        return () -> INVITATIONS;
    }
}
