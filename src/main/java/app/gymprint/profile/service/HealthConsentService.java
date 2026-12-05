package app.gymprint.profile.service;

import app.gymprint.profile.domain.FitnessProfile;
import app.gymprint.profile.domain.HealthDataConsent;
import app.gymprint.profile.domain.ProfileSection;
import app.gymprint.profile.repository.FitnessProfileRepository;
import app.gymprint.profile.repository.HealthDataConsentRepository;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Einwilligung in Gesundheitsangaben erteilen und widerrufen (#105, FA-FIT-09, FA-FIT-10). Erteilen nur online über
 * {@code POST /api/profile/health-consent}, damit die Fassung geprüft wird; Widerrufen auch offline über die
 * Warteschlange ({@link HealthDataConsentSyncHandler}). Der Widerruf wirkt ab dem nächsten Lauf, schwärzt Zitate und
 * Momentaufnahmen ({@link HealthDataConsentRevoked}) und löscht auf Wunsch alle Gesundheitsangaben.
 */
@Service
public class HealthConsentService {

    private static final Logger LOG = LoggerFactory.getLogger(HealthConsentService.class);

    private final HealthDataConsentRepository consents;
    private final HealthConsents state;
    private final FitnessProfileRepository profiles;
    private final FitnessProfileSyncHandler profileHandler;
    private final BodyMeasurementSyncHandler measurementHandler;
    private final LimitationSyncHandler limitationHandler;
    private final ProvenanceService provenance;
    private final SyncChangeRecorder changes;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    HealthConsentService(
        HealthDataConsentRepository consents,
        HealthConsents state,
        FitnessProfileRepository profiles,
        FitnessProfileSyncHandler profileHandler,
        BodyMeasurementSyncHandler measurementHandler,
        LimitationSyncHandler limitationHandler,
        ProvenanceService provenance,
        SyncChangeRecorder changes,
        ApplicationEventPublisher events,
        Clock clock
    ) {
        this.consents = consents;
        this.state = state;
        this.profiles = profiles;
        this.profileHandler = profileHandler;
        this.measurementHandler = measurementHandler;
        this.limitationHandler = limitationHandler;
        this.provenance = provenance;
        this.changes = changes;
        this.events = events;
        this.clock = clock;
    }

    /** Stand für die Oberfläche. */
    public record ConsentDto(UUID id, int version, int currentVersion, Instant grantedAt, Instant revokedAt, boolean active) {
        static ConsentDto of(HealthDataConsent consent) {
            return new ConsentDto(consent.getId(), consent.getConsentVersion(), HealthDataConsent.CURRENT_VERSION, consent.getGrantedAt(), consent.getRevokedAt(), consent.isValid());
        }
    }

    /**
     * Erteilt die Einwilligung in der Fassung, die die Person gesehen hat. Eine ältere Fassung ergibt 409
     * {@code health-consent-outdated}; eine schon gültige Einwilligung bleibt unverändert.
     */
    @Transactional
    public ConsentDto grant(UUID ownerId, int version) {
        if (version != HealthDataConsent.CURRENT_VERSION) {
            throw ProfileErrors.healthConsentOutdated();
        }
        HealthDataConsent latest = state.latest(ownerId).orElse(null);
        if (latest != null && latest.isValid()) {
            return ConsentDto.of(latest);
        }
        HealthDataConsent consent = consents.saveAndFlush(new HealthDataConsent(UUID.randomUUID(), ownerId, version, clock.instant()));
        changes.record(ownerId, HealthDataConsentSyncHandler.ENTITY, consent.getId(), SyncChangeKind.CREATED, consent.getVersion());
        LOG.info("Einwilligung in Gesundheitsangaben erteilt (Fassung {})", version);
        return ConsentDto.of(consent);
    }

    /** Widerruft die Einwilligung (läuft in der Transaktion des Aufrufers). */
    HealthDataConsent revoke(HealthDataConsent consent, Instant at, boolean purge) {
        UUID ownerId = consent.getOwnerId();
        boolean wasRevoked = consent.getRevokedAt() != null;
        consent.revoke(at);
        HealthDataConsent saved = consents.saveAndFlush(consent);
        if (!wasRevoked) {
            changes.record(ownerId, HealthDataConsentSyncHandler.ENTITY, saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
            provenance.redactHealthQuotes(ownerId);
            events.publishEvent(new HealthDataConsentRevoked(ownerId, saved.getRevokedAt()));
            LOG.info("Einwilligung in Gesundheitsangaben widerrufen");
        }
        if (purge) {
            purge(ownerId);
        }
        return saved;
    }

    /** Löscht alle Gesundheitsangaben der Person: Messungen, Einschränkungen, Geburtsjahr und Größe. */
    void purge(UUID ownerId) {
        measurementHandler.removeAll(ownerId);
        limitationHandler.removeAll(ownerId);
        provenance.editedByPerson(ownerId, java.util.List.of(ProfileSection.BODY, ProfileSection.LIMITATIONS));
        FitnessProfile profile = profiles.findByIdAndOwnerId(ownerId, ownerId).orElse(null);
        if (profile != null) {
            profileHandler.clearHealth(profile, changes);
        }
    }
}
