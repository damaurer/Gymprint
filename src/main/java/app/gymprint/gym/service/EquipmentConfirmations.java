package app.gymprint.gym.service;

import app.gymprint.gym.domain.EquipmentEnums.EquipmentStatus;
import app.gymprint.gym.domain.EquipmentModel;
import app.gymprint.gym.domain.GymEquipment;
import app.gymprint.gym.domain.GymStatus;
import app.gymprint.gym.repository.EquipmentModelRepository;
import app.gymprint.gym.repository.EquipmentStatusReportRepository;
import app.gymprint.gym.repository.EquipmentStore;
import app.gymprint.gym.repository.GymEquipmentRepository;
import app.gymprint.gym.repository.GymStore;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.function.Function;
import java.util.stream.Collectors;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Stille Bestätigung aus dem Training (#87, FR-20, ADR 0060): Jede erfolgreich protokollierte Übung bestätigt das Gerät
 * im Gym der Einheit, über das sie ausführbar ist ({@code equipment_confirmation} „derived“, Zeitpunkt der Einheit).
 * Gibt es mehrere passende Geräte, nur das in den Geräteeinstellungen verknüpfte (zuletzt genutzte), sonst keins. Gibt
 * es genau eins, widerspricht die Übung zugleich offenen Meldungen anderer. Geräte mit eigener offener Meldung der
 * Person bleiben unberührt (sie hat es im selben Training vielleicht gerade als defekt gemeldet). Der Aufruf kommt aus
 * dem Modul {@code workout} beim Ereignis {@code SessionCompleted}; er zählt nicht für das Tageslimit und schreibt keinen
 * Änderungsverlauf, weil niemand etwas am Gerät geändert hat.
 */
@Service
public class EquipmentConfirmations {

    private final GymEquipmentRepository equipment;
    private final EquipmentModelRepository models;
    private final EquipmentStatusReportRepository reports;
    private final EquipmentStore store;
    private final GymStore gyms;
    private final GymAccessPolicy policy;
    private final EquipmentReports reporting;
    private final SyncChangeRecorder changes;

    public EquipmentConfirmations(
        GymEquipmentRepository equipment,
        EquipmentModelRepository models,
        EquipmentStatusReportRepository reports,
        EquipmentStore store,
        GymStore gyms,
        GymAccessPolicy policy,
        EquipmentReports reporting,
        SyncChangeRecorder changes
    ) {
        this.equipment = equipment;
        this.models = models;
        this.reports = reports;
        this.store = store;
        this.gyms = gyms;
        this.policy = policy;
        this.reporting = reporting;
        this.changes = changes;
    }

    /** Eine erfolgreich protokollierte Übung; {@code linkedEquipmentId} aus den Geräteeinstellungen oder leer. */
    public record UsedExercise(UUID exerciseId, UUID linkedEquipmentId) {}

    /** Bestätigt die beteiligten Geräte; liefert ihre Zahl. Ohne lesbares, aktives Gym geschieht nichts. */
    @Transactional
    public int confirmFromWorkout(UUID ownerId, UUID gymId, Instant performedAt, List<UsedExercise> used) {
        if (gymId == null || used.isEmpty()) {
            return 0;
        }
        Optional<GymStore.GymRow> gym = gyms.find(policy.visibleTo(ownerId), gymId);
        if (gym.isEmpty() || !GymStatus.ACTIVE.wire().equals(gym.get().status())) {
            return 0;
        }
        List<GymEquipment> available = equipment
            .findAllByGymIdOrderByIdAsc(gymId)
            .stream()
            .filter(item -> item.getStatus() == EquipmentStatus.AVAILABLE)
            .toList();
        if (available.isEmpty()) {
            return 0;
        }
        Map<UUID, EquipmentModel> byModel = models
            .findAllByIdIn(available.stream().map(GymEquipment::getModelId).distinct().toList())
            .stream()
            .collect(Collectors.toMap(EquipmentModel::getId, Function.identity()));
        Set<UUID> ownReports = store.openReports(ownerId, available.stream().map(GymEquipment::getId).toList()).keySet();
        // Gerät → einziges passendes Gerät für mindestens eine Übung (dann zählt es als Widerspruch)
        Map<GymEquipment, Boolean> chosen = new LinkedHashMap<>();
        for (UsedExercise exercise : used) {
            List<GymEquipment> candidates = available
                .stream()
                .filter(item -> byModel.get(item.getModelId()).getExercises().stream().anyMatch(e -> e.getExerciseId().equals(exercise.exerciseId())))
                .toList();
            GymEquipment pick = candidates.size() == 1
                ? candidates.getFirst()
                : candidates.stream().filter(item -> item.getId().equals(exercise.linkedEquipmentId())).findFirst().orElse(null);
            if (pick != null && !ownReports.contains(pick.getId())) {
                chosen.merge(pick, candidates.size() == 1, Boolean::logicalOr);
            }
        }
        chosen.forEach((item, only) -> {
            store.insertConfirmation(item.getId(), ownerId, "derived", performedAt);
            boolean newer = item.confirmedAt(performedAt);
            // Nur Meldungen, die vor dem Ende des Trainings lagen; eine spätere Meldung bleibt offen
            boolean disputed = only && !reports.findPending(item.getId()).isEmpty() && reporting.dispute(ownerId, item, performedAt).isPresent();
            if (newer && !disputed) {
                GymEquipment saved = equipment.saveAndFlush(item);
                changes.recordScoped(GymService.scope(gymId), GymEquipmentService.ENTITY, saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
            }
        });
        return chosen.size();
    }
}
