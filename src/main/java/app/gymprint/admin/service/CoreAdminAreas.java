package app.gymprint.admin.service;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/** Bereiche, die es von Anfang an gibt (#44): Betrieb (FA-ADM-04) und Benutzer als Absprung zu Keycloak (FA-ADM-06). */
@Configuration(proxyBeanMethods = false)
class CoreAdminAreas {

    static final String OPERATIONS = "operations";
    static final String USERS = "users";

    @Bean
    AdminArea operationsArea() {
        return () -> OPERATIONS;
    }

    @Bean
    AdminArea usersArea() {
        return () -> USERS;
    }
}
