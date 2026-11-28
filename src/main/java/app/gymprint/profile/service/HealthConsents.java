package app.gymprint.profile.service;

import app.gymprint.profile.domain.HealthDataConsent;
import app.gymprint.profile.repository.HealthDataConsentRepository;
import java.util.Optional;
import java.util.UUID;
import org.springframework.stereotype.Component;

/** Stand der Einwilligung in Gesundheitsangaben (#105): gültig ist nur die jüngste, in aktueller Fassung, ohne Widerruf. */
@Component
class HealthConsents {

    private final HealthDataConsentRepository consents;

    HealthConsents(HealthDataConsentRepository consents) {
        this.consents = consents;
    }

    Optional<HealthDataConsent> latest(UUID ownerId) {
        return consents.findFirstByOwnerIdOrderByGrantedAtDescIdDesc(ownerId);
    }

    boolean active(UUID ownerId) {
        return latest(ownerId).map(HealthDataConsent::isValid).orElse(false);
    }

    /** Ohne gültige Einwilligung 403 {@code health-consent-required}. */
    void require(UUID ownerId) {
        if (!active(ownerId)) {
            throw ProfileErrors.healthConsentRequired();
        }
    }
}
