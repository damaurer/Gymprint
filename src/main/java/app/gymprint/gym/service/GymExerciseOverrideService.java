package app.gymprint.gym.service;

import app.gymprint.exercise.service.ExerciseLibraryService;
import app.gymprint.exercise.service.ExerciseService;
import app.gymprint.gym.domain.GymEquipment;
import app.gymprint.gym.domain.GymStatus;
import app.gymprint.gym.repository.ExecutabilityStore;
import app.gymprint.gym.repository.ExecutabilityStore.OverrideRow;
import app.gymprint.gym.repository.GymEquipmentRepository;
import app.gymprint.gym.repository.GymStore;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.web.rest.errors.NotFoundException;
import java.time.Clock;
import java.time.Instant;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.function.Consumer;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Anpassungen der Übungszuordnung je Gym (#85, FA-GYM-06, docs/02 §3.3 „GymExerciseOverride“, ADR 0058): eine Übung
 * im Gym ergänzen oder ausschließen, im ganzen Gym oder nur an einem Gerät. Eine Ergänzung mit Gerät folgt dessen
 * Status; Ausschlüsse gehen immer vor ({@link ExecutabilityRules}). {@code kind} leer hebt die Anpassung auf.
 *
 * <p>Gemeinsame Daten wie die Geräte: lesen über {@link GymAccessPolicy}, schreiben über {@link GymWriteGuard}, jede
 * Änderung in den Änderungsverlauf ({@link GymChangeService}) und in die Änderungsfolge des Bereichs {@code gym:<id>}
 * (Entität {@code gym-exercise-override}); danach ist das Gym zur Neuberechnung vorgemerkt. Die ID ist aus Gym, Übung
 * und Gerät abgeleitet ({@link ExerciseOverrideIds}).
 */
@Service
public class GymExerciseOverrideService {

    public static final String ENTITY = "gym-exercise-override";

    private static final Set<String> FIELDS = Set.of("id", "gymId", "exerciseId", "equipmentId", "kind");

    private final ExecutabilityStore store;
    private final GymEquipmentRepository equipment;
    private final GymStore gyms;
    private final GymAccessPolicy policy;
    private final GymWriteGuard guard;
    private final GymChangeService history;
    private final GymMirror mirror;
    private final GymExecutability executability;
    private final ExerciseService exercises;
    private final ExerciseLibraryService library;
    private final SyncChangeRecorder changes;
    private final Clock clock;

    public GymExerciseOverrideService(
        ExecutabilityStore store,
        GymEquipmentRepository equipment,
        GymStore gyms,
        GymAccessPolicy policy,
        GymWriteGuard guard,
        GymChangeService history,
        GymMirror mirror,
        GymExecutability executability,
        ExerciseService exercises,
        ExerciseLibraryService library,
        SyncChangeRecorder changes,
        Clock clock
    ) {
        this.store = store;
        this.equipment = equipment;
        this.gyms = gyms;
        this.policy = policy;
        this.guard = guard;
        this.history = history;
        this.mirror = mirror;
        this.executability = executability;
        this.exercises = exercises;
        this.library = library;
        this.changes = changes;
        this.clock = clock;
    }

    /** Anpassung nach außen; {@code kind} leer = aufgehoben. */
    public record OverrideDto(UUID id, long version, UUID gymId, UUID exerciseId, UUID equipmentId, String kind, Instant updatedAt) {
        static OverrideDto of(OverrideRow row) {
            return new OverrideDto(row.id(), row.version(), row.gymId(), row.exerciseId(), row.equipmentId(), row.kind(), row.updatedAt());
        }

        /** Stand für die Synchronisation (mit {@code id} und {@code version}). */
        public Map<String, Object> state() {
            Map<String, Object> state = new LinkedHashMap<>();
            state.put("id", id);
            state.put("version", version);
            state.put("gymId", gymId);
            state.put("exerciseId", exerciseId);
            state.put("equipmentId", equipmentId);
            state.put("kind", kind);
            state.put("updatedAt", updatedAt);
            return state;
        }
    }

    /** Wirksame Anpassungen eines lesbaren Gyms (nicht lesbar: 404). */
    @Transactional(readOnly = true)
    public List<OverrideDto> list(UUID viewer, UUID gymId) {
        gyms.find(policy.visibleTo(viewer), gymId).orElseThrow(NotFoundException::new);
        return store.overrides(List.of(gymId)).stream().map(OverrideDto::of).toList();
    }

    @Transactional(readOnly = true)
    public Optional<OverrideDto> readable(UUID viewer, UUID id) {
        return store.findOverride(id).filter(row -> gyms.find(policy.visibleTo(viewer), row.gymId()).isPresent()).map(OverrideDto::of);
    }

    /** Wirksame Anpassungen der gespiegelten Gyms (Erstbefüllung). */
    @Transactional(readOnly = true)
    public void snapshot(UUID viewer, Consumer<Map<String, Object>> sink) {
        Collection<UUID> gymIds = mirror.gymIds(viewer);
        store.overrides(gymIds).forEach(row -> sink.accept(OverrideDto.of(row).state()));
    }

    /**
     * Setzt oder hebt eine Anpassung auf (REST und Warteschlange). Body: {@code gymId}, {@code exerciseId}, optional
     * {@code equipmentId} (Gerät dieses Gyms) und {@code kind} ({@code added}, {@code excluded} oder leer). {@code
     * pathGymId} ist das Gym aus dem Pfad oder leer; {@code id} die ID der Operation oder leer.
     */
    @Transactional
    public OverrideDto apply(UUID viewer, UUID pathGymId, UUID id, Map<String, Object> body) {
        return apply(viewer, pathGymId, id, body, null);
    }

    /** Wie {@link #apply(UUID, UUID, UUID, Map)}; {@code reverts} ist der Eintrag im Verlauf, den sie zurücknimmt (#88). */
    @Transactional
    public OverrideDto apply(UUID viewer, UUID pathGymId, UUID id, Map<String, Object> body, UUID reverts) {
        for (String field : body.keySet()) {
            if (!FIELDS.contains(field)) {
                throw GymErrors.invalid();
            }
        }
        UUID gymId = body.containsKey("gymId") ? GymSyncHandler.uuid(body.get("gymId")) : pathGymId;
        UUID exerciseId = GymSyncHandler.uuid(body.get("exerciseId"));
        UUID equipmentId = GymSyncHandler.uuid(body.get("equipmentId"));
        String kind = kind(body.get("kind"));
        if (gymId == null || exerciseId == null || (pathGymId != null && !pathGymId.equals(gymId))) {
            throw GymErrors.invalid();
        }
        GymStore.GymRow gym = gyms.find(policy.visibleTo(viewer), gymId).orElseThrow(NotFoundException::new);
        if (!GymStatus.ACTIVE.wire().equals(gym.status())) {
            throw EquipmentErrors.gymNotActive();
        }
        GymAccessPolicy.requireMaintain(gym);
        if (equipmentId != null) {
            GymEquipment item = equipment.findById(equipmentId).orElseThrow(GymErrors::invalid);
            if (!item.getGymId().equals(gymId)) {
                throw GymErrors.invalid();
            }
        }
        UUID bodyId = GymSyncHandler.uuid(body.get("id"));
        UUID requested = ExerciseOverrideIds.of(gymId, exerciseId, equipmentId);
        if ((id != null && !id.equals(requested)) || (bodyId != null && !bodyId.equals(requested))) {
            throw GymErrors.invalid();
        }
        UUID target = exerciseId;
        if (ExecutabilityRules.ADDED.equals(kind)) {
            // Eigene Übung: für alle vorschlagen wie an einem Gerät (FA-EXER-10); zusammengeführte zählen beim Ziel
            ExerciseService.SharedUse shared = exercises.shareForEquipment(viewer, exerciseId).orElseThrow(EquipmentErrors::exerciseUnavailable);
            if (shared.rejected()) {
                throw EquipmentErrors.exerciseRejected();
            }
            target = shared.exerciseId();
        } else if (kind != null && library.listedFacts(List.of(exerciseId), false).isEmpty()) {
            throw EquipmentErrors.exerciseUnavailable();
        }
        UUID derived = ExerciseOverrideIds.of(gymId, target, equipmentId);
        Optional<OverrideRow> existing = store.findOverride(derived);
        if (existing.isPresent() && Objects.equals(existing.get().kind(), kind)) {
            return OverrideDto.of(existing.get());
        }
        if (existing.isEmpty() && kind == null) {
            // Nichts aufzuheben (z. B. offline gesetzt und wieder aufgehoben, bevor es übertragen war)
            return new OverrideDto(derived, 0, gymId, target, equipmentId, null, clock.instant());
        }
        guard.check(viewer);
        exerciseId = target;
        guard.count(viewer);
        Instant now = clock.instant();
        long version = store.saveOverride(derived, gymId, exerciseId, equipmentId, kind, viewer, now);
        String old = existing.map(OverrideRow::kind).orElse(null);
        Map<String, Object> oldValue = new LinkedHashMap<>();
        oldValue.put("exerciseId", exerciseId);
        oldValue.put("kind", old);
        Map<String, Object> newValue = new LinkedHashMap<>();
        newValue.put("exerciseId", exerciseId);
        newValue.put("kind", kind);
        history.record(
            viewer,
            new GymChangeService.Change(gymId, null, equipmentId, kind == null ? GymChangeService.EXERCISE_OVERRIDE_CLEARED : GymChangeService.EXERCISE_OVERRIDE_SET, oldValue, newValue, reverts)
        );
        changes.recordScoped(GymService.scope(gymId), ENTITY, derived, existing.isEmpty() ? SyncChangeKind.CREATED : SyncChangeKind.UPDATED, version);
        executability.markDue(List.of(gymId));
        return OverrideDto.of(store.findOverride(derived).orElseThrow());
    }

    private static String kind(Object value) {
        if (value == null) {
            return null;
        }
        if (ExecutabilityRules.ADDED.equals(value) || ExecutabilityRules.EXCLUDED.equals(value)) {
            return (String) value;
        }
        throw GymErrors.invalid();
    }
}
