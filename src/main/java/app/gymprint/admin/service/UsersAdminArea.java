package app.gymprint.admin.service;

import app.gymprint.account.service.AccountDeletionService;
import org.springframework.stereotype.Component;

/**
 * Bereich „Benutzer“ als Absprung zu Keycloak (FA-ADM-06, #44). Offene Punkte sind Kontolöschungen, bei denen Keycloak
 * nicht erreichbar war (#52): Gymprint holt sie selbst nach, die Administration soll aber davon wissen.
 */
@Component
class UsersAdminArea implements AdminArea {

    static final String KEY = "users";

    private final AccountDeletionService deletions;

    UsersAdminArea(AccountDeletionService deletions) {
        this.deletions = deletions;
    }

    @Override
    public String key() {
        return KEY;
    }

    @Override
    public long openItems() {
        return deletions.failedDeletions();
    }
}
