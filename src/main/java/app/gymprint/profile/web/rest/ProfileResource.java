package app.gymprint.profile.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.profile.service.HealthConsentService;
import app.gymprint.profile.service.HealthConsentService.ConsentDto;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * Fitnessprofil (#105). Profil, Messungen, Einschränkungen, Vorlieben, Notizen und der Widerruf laufen über
 * {@code /api/sync}; hier gibt es nur das Erteilen der Einwilligung in Gesundheitsangaben, das online gehen muss, damit
 * der Server die Fassung des gezeigten Texts prüft.
 */
@RestController
@RequestMapping("/api/profile")
public class ProfileResource {

    private final CurrentUserService currentUser;
    private final HealthConsentService consents;

    public ProfileResource(CurrentUserService currentUser, HealthConsentService consents) {
        this.currentUser = currentUser;
        this.consents = consents;
    }

    /** Fassung des Einwilligungstexts, den die Person bestätigt hat. */
    public record GrantRequest(@Min(1) @Max(1000) int version) {}

    /** Erteilt die Einwilligung (FA-FIT-09); eine veraltete Fassung ergibt 409 {@code health-consent-outdated}. */
    @PostMapping("/health-consent")
    public ConsentDto grant(@Valid @RequestBody GrantRequest request) {
        return consents.grant(currentUser.ownerId(), request.version());
    }
}
