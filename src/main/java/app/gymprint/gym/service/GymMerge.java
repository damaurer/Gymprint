package app.gymprint.gym.service;

import app.gymprint.admin.service.AdminAuditService;
import app.gymprint.gym.domain.Gym;
import app.gymprint.gym.domain.GymKind;
import app.gymprint.gym.domain.GymStatus;
import app.gymprint.gym.repository.ExecutabilityStore;
import app.gymprint.gym.repository.GymMergeStore;
import app.gymprint.gym.repository.GymMergeStore.EquipmentRow;
import app.gymprint.gym.repository.GymRepository;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.web.rest.errors.NotFoundException;
import io.micrometer.core.instrument.MeterRegistry;
import java.time.Clock;
import java.time.Instant;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.UUID;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Zwei Gyms zusammenführen (#90, FA-ADM-08, docs/02 §3.7.11, ADR 0063), in einer Transaktion: Geräte (gleicher
 * Gerätedatensatz = ein Gerät, die höhere Anzahl gewinnt), Anpassungen je Gym, Verlauf, Meldungen und Prüfpunkte ziehen
 * ins Ziel; alle {@link GymMergeParticipant} hängen festes Gym, Favoriten, Einheiten, aktives Training und
 * Geräteeinstellungen um. Das alte Gym trägt danach {@code merged} mit Ziel und leitet um (Lesen über
 * {@code GymService.get}, Verweise über {@link GymReferences#target}). Das Ziel rechnet seine Ausführbarkeit neu
 * ({@code GymExecutabilityChanged} über {@link GymExecutability}). Scheitert ein Schritt, bleibt alles beim Alten.
 */
@Service
public class GymMerge {

    /** Ergebnis nur als Zahlen. */
    public record MergeResultDto(UUID sourceId, UUID targetId, int movedEquipment, int combinedEquipment, int movedOverrides, long reassigned) {}

    private final GymRepository gyms;
    private final GymMergeStore store;
    private final ExecutabilityStore executabilityStore;
    private final GymExecutability executability;
    private final GymChangeService history;
    private final GymModeration moderation;
    private final ObjectProvider<GymMergeParticipant> participants;
    private final SyncChangeRecorder changes;
    private final AdminAuditService audit;
    private final MeterRegistry meters;
    private final Clock clock;

    public GymMerge(
        GymRepository gyms,
        GymMergeStore store,
        ExecutabilityStore executabilityStore,
        GymExecutability executability,
        GymChangeService history,
        GymModeration moderation,
        ObjectProvider<GymMergeParticipant> participants,
        SyncChangeRecorder changes,
        AdminAuditService audit,
        MeterRegistry meters,
        Clock clock
    ) {
        this.gyms = gyms;
        this.store = store;
        this.executabilityStore = executabilityStore;
        this.executability = executability;
        this.history = history;
        this.moderation = moderation;
        this.participants = participants;
        this.changes = changes;
        this.audit = audit;
        this.meters = meters;
        this.clock = clock;
    }

    /**
     * Führt {@code sourceId} in {@code targetId} zusammen. Unbekannt oder Homegym: 404; gleiches Gym, schon
     * zusammengeführt oder gesperrtes Ziel: 409 {@code gym-merge-target}.
     */
    @Transactional
    public MergeResultDto merge(UUID adminId, UUID sourceId, UUID targetId) {
        if (Objects.equals(sourceId, targetId)) {
            throw GymErrors.mergeTarget();
        }
        Gym source = publicGym(sourceId);
        Gym target = publicGym(targetId);
        if (source.getStatus() == GymStatus.MERGED || target.getStatus() != GymStatus.ACTIVE) {
            throw GymErrors.mergeTarget();
        }
        return GymModerationScope.run(adminId, () -> mergeInScope(adminId, source, target));
    }

    private MergeResultDto mergeInScope(UUID adminId, Gym source, Gym target) {
        Instant now = clock.instant();
        UUID sourceId = source.getId();
        UUID targetId = target.getId();
        // Geräte: gleicher Datensatz im Ziel = ein Gerät, sonst zieht das Gerät um
        Map<UUID, EquipmentRow> targetByModel = new HashMap<>();
        for (EquipmentRow row : store.equipment(targetId)) {
            targetByModel.merge(row.modelId(), row, (kept, other) -> "removed".equals(kept.status()) ? other : kept);
        }
        Map<UUID, UUID> equipmentMap = new HashMap<>();
        int moved = 0;
        int combined = 0;
        for (EquipmentRow row : store.equipment(sourceId)) {
            EquipmentRow twin = targetByModel.get(row.modelId());
            if (twin == null) {
                long version = store.moveEquipment(row.id(), targetId, now);
                changes.recordScoped(GymService.scope(targetId), GymEquipmentService.ENTITY, row.id(), SyncChangeKind.CREATED, version);
                changes.recordScoped(GymService.scope(sourceId), GymEquipmentService.ENTITY, row.id(), SyncChangeKind.DELETED, version);
                equipmentMap.put(row.id(), row.id());
                moved++;
            } else {
                boolean available = !"removed".equals(row.status());
                long version = store.combineEquipment(twin.id(), available ? row.quantity() : 0, available, now);
                changes.recordScoped(GymService.scope(targetId), GymEquipmentService.ENTITY, twin.id(), SyncChangeKind.UPDATED, version);
                long retired = store.retireDuplicate(row.id(), twin.id(), now);
                changes.recordScoped(GymService.scope(sourceId), GymEquipmentService.ENTITY, row.id(), SyncChangeKind.DELETED, retired);
                equipmentMap.put(row.id(), twin.id());
                combined++;
            }
        }
        // Anpassungen je Gym: ID hängt am Gym, also neu anlegen; eine schon vorhandene im Ziel bleibt
        int overrides = 0;
        for (ExecutabilityStore.OverrideRow row : executabilityStore.overrides(List.of(sourceId))) {
            UUID equipmentId = row.equipmentId() == null ? null : equipmentMap.getOrDefault(row.equipmentId(), row.equipmentId());
            UUID newId = ExerciseOverrideIds.of(targetId, row.exerciseId(), equipmentId);
            if (executabilityStore.findOverride(newId).isEmpty()) {
                long version = executabilityStore.saveOverride(newId, targetId, row.exerciseId(), equipmentId, row.kind(), adminId, now);
                changes.recordScoped(GymService.scope(targetId), GymExerciseOverrideService.ENTITY, newId, SyncChangeKind.CREATED, version);
                overrides++;
            }
            executabilityStore.deleteOverride(row.id());
            changes.recordScoped(GymService.scope(sourceId), GymExerciseOverrideService.ENTITY, row.id(), SyncChangeKind.DELETED, row.version() + 1);
        }
        // Meldungen zum alten Gym (meist „Dublette“) sind damit erledigt; Verlauf und Prüfpunkte gehören zum Ziel
        moderation.closeReportsOfGym(sourceId, "merged");
        for (UUID changeId : store.moveHistory(sourceId, targetId)) {
            changes.recordScoped(GymService.scope(targetId), GymChangeService.ENTITY, changeId, SyncChangeKind.CREATED, 1);
        }
        store.dropExecutability(sourceId);
        long reassigned = participants.orderedStream().mapToLong(participant -> participant.reassignGym(sourceId, targetId)).sum();
        // Das alte Gym leitet um
        source.mergeInto(targetId);
        Gym savedSource = gyms.saveAndFlush(source);
        changes.recordScoped(GymService.scope(sourceId), GymService.ENTITY, sourceId, SyncChangeKind.UPDATED, savedSource.getVersion());
        Map<String, Object> intoTarget = new LinkedHashMap<>();
        intoTarget.put("mergedFrom", sourceId.toString());
        intoTarget.put("name", source.getName());
        history.record(adminId, new GymChangeService.Change(targetId, null, null, GymChangeService.GYM_MERGED, null, intoTarget));
        Map<String, Object> fromSource = new LinkedHashMap<>();
        fromSource.put("mergedInto", targetId.toString());
        fromSource.put("name", target.getName());
        history.record(adminId, new GymChangeService.Change(sourceId, null, null, GymChangeService.GYM_MERGED, null, fromSource));
        executability.markDue(List.of(targetId));
        audit.record(
            adminId,
            "gym.merge",
            GymModeration.TARGET_GYM,
            sourceId,
            "into=" + targetId + ";moved=" + moved + ";combined=" + combined + ";overrides=" + overrides + ";reassigned=" + reassigned
        );
        meters.counter(GymModeration.METER, "action", "merge").increment();
        return new MergeResultDto(sourceId, targetId, moved, combined, overrides, reassigned);
    }

    private Gym publicGym(UUID id) {
        Gym gym = gyms.findById(id).orElseThrow(NotFoundException::new);
        if (gym.getKind() != GymKind.PUBLIC) {
            throw new NotFoundException();
        }
        return gym;
    }
}
