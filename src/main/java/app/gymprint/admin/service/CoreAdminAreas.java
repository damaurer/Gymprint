package app.gymprint.admin.service;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/**
 * Bereiche ohne eigenen Zähler: Betrieb (FA-ADM-04), Benutzer als Absprung zu Keycloak (FA-ADM-06, #44) und
 * Einladungen (FA-AUTH-09, #46).
 */
@Configuration(proxyBeanMethods = false)
class CoreAdminAreas {

    static final String OPERATIONS = "operations";
    static final String USERS = "users";
    /** Einladungen (#46); offene Einladungen warten auf die eingeladene Person, nicht auf die Administration. */
    static final String INVITATIONS = "invitations";

    @Bean
    AdminArea operationsArea() {
        return () -> OPERATIONS;
    }

    @Bean
    AdminArea usersArea() {
        return () -> USERS;
    }

    @Bean
    AdminArea invitationsArea() {
        return () -> INVITATIONS;
    }
}
