package app.gymprint.gym.service;

import app.gymprint.gym.service.EquipmentDtos.GymEquipmentDto;
import app.gymprint.gym.service.EquipmentInput.EquipmentChange;
import app.gymprint.sync.service.ConflictRule;
import app.gymprint.sync.service.SyncErrors;
import app.gymprint.sync.service.SyncHandler;
import app.gymprint.sync.service.SyncOperation;
import app.gymprint.sync.service.SyncOperationType;
import app.gymprint.sync.service.SyncOutcome;
import app.gymprint.sync.service.SyncProperties;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import java.util.function.Consumer;
import org.springframework.stereotype.Component;

/**
 * Gym-Geräte in der Synchronisation (#83, ADR 0056): gemeinsame Daten im Bereich {@code gym:<id>}, gespiegelt für die
 * Gyms aus {@link GymMirror}. Aus der Warteschlange kommen nur Gemeinschaftsoperationen ({@code op: community}) in
 * Eingangsreihenfolge; {@code patch} ist ein Eintrag der Sammelpflege mit {@code action} ({@code adopt} mit
 * {@code gymId} und {@code modelId}, {@code update}, {@code confirm}, {@code remove}, {@code report} mit
 * {@code status}), die ID der Operation ist die des Geräts. Der Stand ist je Person: Ihre offene Meldung steht in
 * {@code status} und {@code ownReport}. Meldungen zählen ab {@code clientTs} der Operation (begrenzt wie in #48).
 */
@Component
public class GymEquipmentSyncHandler implements SyncHandler {

    /** Ältester Meldezeitpunkt, den die Warteschlange übernimmt (#87). */
    static final Duration MAX_REPORT_AGE = Duration.ofDays(30);

    private final GymEquipmentService service;
    private final SyncProperties sync;
    private final Clock clock;

    public GymEquipmentSyncHandler(GymEquipmentService service, SyncProperties sync, Clock clock) {
        this.service = service;
        this.sync = sync;
        this.clock = clock;
    }

    @Override
    public String entity() {
        return GymEquipmentService.ENTITY;
    }

    @Override
    public ConflictRule conflictRule() {
        return ConflictRule.COMMUNITY;
    }

    @Override
    public SyncOutcome apply(UUID ownerId, SyncOperation operation) {
        if (operation.op() != SyncOperationType.COMMUNITY) {
            throw SyncErrors.operationNotAllowed();
        }
        EquipmentChange change = EquipmentInput.equipment(operation.patchOrEmpty(), operation.id(), null);
        // Offline gemeldet: die Meldung zählt ab dem Melden auf dem Gerät (#87)
        Instant now = clock.instant();
        change = change.forPath(operation.id(), change.action()).reportedAt(operation.clientTs(), now, sync.maxClockSkew(), now.minus(MAX_REPORT_AGE));
        GymEquipmentDto applied = service.apply(ownerId, null, change);
        return SyncOutcome.applied(applied.version(), applied.state(), List.of());
    }

    @Override
    public Optional<Map<String, Object>> read(UUID ownerId, UUID id) {
        return service.readable(ownerId, id).map(GymEquipmentDto::state);
    }

    @Override
    public void snapshot(UUID ownerId, Consumer<Map<String, Object>> sink) {
        service.snapshot(ownerId, sink);
    }
}
