package app.gymprint.profile.service;

import app.gymprint.profile.domain.HealthDataConsent;
import app.gymprint.profile.repository.HealthDataConsentRepository;
import app.gymprint.sync.service.ConflictRule;
import app.gymprint.sync.service.SyncErrors;
import app.gymprint.sync.service.SyncHandler;
import app.gymprint.sync.service.SyncOperation;
import app.gymprint.sync.service.SyncOperationType;
import app.gymprint.sync.service.SyncOutcome;
import app.gymprint.web.rest.errors.NotFoundException;
import java.time.Clock;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.function.Consumer;
import org.springframework.context.annotation.Lazy;
import org.springframework.stereotype.Component;

/**
 * Einwilligung in Gesundheitsangaben in der Synchronisation (#105): Geräte spiegeln den Verlauf; die einzige erlaubte
 * Operation ist der Widerruf ({@code UPDATE} mit {@code revoked: true}, optional {@code purge: true} für „auch
 * löschen“), damit er auch offline geht. Erteilen nur online über die REST-Schnittstelle. Der Zeitpunkt des Widerrufs
 * ist der des Geräts, höchstens die Serverzeit.
 */
@Component
public class HealthDataConsentSyncHandler implements SyncHandler {

    public static final String ENTITY = "health-data-consent";

    private static final Set<String> FIELDS = Set.of("revoked", "purge");

    private final HealthDataConsentRepository consents;
    private final HealthConsentService service;
    private final Clock clock;

    HealthDataConsentSyncHandler(HealthDataConsentRepository consents, @Lazy HealthConsentService service, Clock clock) {
        this.consents = consents;
        this.service = service;
        this.clock = clock;
    }

    @Override
    public String entity() {
        return ENTITY;
    }

    @Override
    public ConflictRule conflictRule() {
        return ConflictRule.FIELD_LATEST_WINS;
    }

    @Override
    public SyncOutcome apply(UUID ownerId, SyncOperation operation) {
        if (operation.op() != SyncOperationType.UPDATE) {
            throw SyncErrors.operationNotAllowed();
        }
        Map<String, Object> patch = operation.patchOrEmpty();
        if (!FIELDS.containsAll(patch.keySet())) {
            throw SyncErrors.unknownField();
        }
        if (!Boolean.TRUE.equals(patch.get("revoked")) || (patch.containsKey("purge") && !(patch.get("purge") instanceof Boolean))) {
            throw ProfileValues.invalid();
        }
        HealthDataConsent consent = consents.findByIdAndOwnerId(operation.id(), ownerId).orElseThrow(NotFoundException::new);
        Instant now = clock.instant();
        Instant at = operation.clientTs() == null || operation.clientTs().isAfter(now) || operation.clientTs().isBefore(consent.getGrantedAt()) ? now : operation.clientTs();
        HealthDataConsent saved = service.revoke(consent, at, Boolean.TRUE.equals(patch.get("purge")));
        return SyncOutcome.applied(saved.getVersion(), state(saved), java.util.List.of());
    }

    @Override
    public Optional<Map<String, Object>> read(UUID ownerId, UUID id) {
        return consents.findByIdAndOwnerId(id, ownerId).map(HealthDataConsentSyncHandler::state);
    }

    @Override
    public void snapshot(UUID ownerId, Consumer<Map<String, Object>> sink) {
        consents.findAllByOwnerIdOrderByGrantedAtAscIdAsc(ownerId).forEach(consent -> sink.accept(state(consent)));
    }

    static Map<String, Object> state(HealthDataConsent consent) {
        Map<String, Object> state = new LinkedHashMap<>();
        state.put("id", consent.getId());
        state.put("version", consent.getVersion());
        state.put("consentVersion", consent.getConsentVersion());
        state.put("grantedAt", consent.getGrantedAt().toString());
        state.put("revokedAt", consent.getRevokedAt() == null ? null : consent.getRevokedAt().toString());
        return state;
    }
}
