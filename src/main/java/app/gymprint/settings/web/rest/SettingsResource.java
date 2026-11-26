package app.gymprint.settings.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.settings.service.UserSettingsService;
import app.gymprint.settings.service.UserSettingsService.StatisticsDto;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * Lesende Endpunkte der Einstellungen (#51). Die Einstellungen selbst laufen über {@code /api/sync} (Entität
 * {@code settings}); hier gibt es nur, was der Client nicht selbst berechnen kann.
 */
@RestController
@RequestMapping("/api/settings")
public class SettingsResource {

    private final CurrentUserService currentUser;
    private final UserSettingsService settings;

    public SettingsResource(CurrentUserService currentUser, UserSettingsService settings) {
        this.currentUser = currentUser;
        this.settings = settings;
    }

    /** Einheiten, Pläne und eigene Übungen (FA-SET-08). */
    @GetMapping("/statistics")
    public StatisticsDto statistics() {
        return settings.statistics(currentUser.ownerId());
    }
}
