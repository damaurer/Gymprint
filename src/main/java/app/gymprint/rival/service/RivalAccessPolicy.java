package app.gymprint.rival.service;

import app.gymprint.rival.domain.RivalProfile;
import app.gymprint.rival.repository.RivalProfileRepository;
import app.gymprint.web.rest.errors.NotFoundException;
import java.util.UUID;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

/**
 * Zentrale Zugriffsregel des Kontrahenten-Modus (#115, docs/02 §3.2, §3.8a, E-58). Jede Aktion des Moduls prüft hier
 * Einwilligung in der aktuellen Fassung und fehlenden Ausschluss ({@link #requireConsent}), Mitteilungen zusätzlich den
 * eingeschalteten Modus ({@link #requireActive}, {@link #isActive}). Fremde Daten sind nur über eine bestätigte
 * Verbindung lesbar ({@link #canRead}); das ist die einzige Ausnahme vom Eigentümerprinzip (E-07 nach E-58).
 */
@Component
public class RivalAccessPolicy {

    private final RivalProfileRepository profiles;
    private final RivalProperties properties;

    RivalAccessPolicy(RivalProfileRepository profiles, RivalProperties properties) {
        this.profiles = profiles;
        this.properties = properties;
    }

    /** Aktuelle Fassung der Einwilligung. */
    public int consentVersion() {
        return properties.consentVersion();
    }

    @Transactional(readOnly = true)
    public RivalStatus status(UUID ownerId) {
        return profiles.findByIdAndOwnerId(ownerId, ownerId).map(this::status).orElse(RivalStatus.NONE);
    }

    RivalStatus status(RivalProfile profile) {
        if (profile.isExcluded()) {
            return RivalStatus.EXCLUDED;
        }
        if (profile.getConsentVersion() == null) {
            return RivalStatus.NONE;
        }
        if (profile.getConsentVersion() != properties.consentVersion()) {
            return RivalStatus.OUTDATED;
        }
        return profile.isActive() ? RivalStatus.ACTIVE : RivalStatus.PAUSED;
    }

    /** Gültige Einwilligung ohne Ausschluss; sonst 403 bzw. 409 (neue Fassung). */
    @Transactional(readOnly = true)
    public void requireConsent(UUID ownerId) {
        check(status(ownerId));
    }

    /** Wie {@link #requireConsent}, zusätzlich eingeschaltet; sonst 409 {@code rival-paused}. */
    @Transactional(readOnly = true)
    public void requireActive(UUID ownerId) {
        RivalStatus status = status(ownerId);
        check(status);
        if (status != RivalStatus.ACTIVE) {
            throw RivalErrors.paused();
        }
    }

    /**
     * Darf für diese Person etwas entstehen oder zugestellt werden? Maßgeblich ist der Zustand in diesem Augenblick
     * (docs/02 §3.8a „Modus aus oder ausgeschlossen“); ausgeschaltet heißt auch nichts nachgereicht.
     */
    @Transactional(readOnly = true)
    public boolean isActive(UUID ownerId) {
        return status(ownerId) == RivalStatus.ACTIVE;
    }

    /**
     * Darf {@code viewer} Daten von {@code target} im Modus sehen? Eigene immer; fremde nur über eine bestätigte
     * Verbindung (folgt mit dem Verbinden, #117) und nur mit gültiger Einwilligung des Betrachters.
     */
    @Transactional(readOnly = true)
    public boolean canRead(UUID viewer, UUID target) {
        if (!status(viewer).consented()) {
            return false;
        }
        // Verbindungen entstehen erst mit #117; bis dahin ist nur die eigene Person lesbar
        return viewer.equals(target);
    }

    /** Wie {@link #canRead}; nicht lesbar ergibt 404, ohne die Existenz zu verraten. */
    public void requireReadable(UUID viewer, UUID target) {
        if (!canRead(viewer, target)) {
            throw new NotFoundException();
        }
    }

    static void check(RivalStatus status) {
        switch (status) {
            case NONE -> throw RivalErrors.consentRequired();
            case OUTDATED -> throw RivalErrors.consentOutdated();
            case EXCLUDED -> throw RivalErrors.excluded();
            default -> {
                // gültig
            }
        }
    }
}
