package app.gymprint.gym.service;

import app.gymprint.admin.service.AdminAuditService;
import app.gymprint.exercise.domain.Equipment;
import app.gymprint.gym.domain.EquipmentEnums;
import app.gymprint.gym.domain.EquipmentEnums.WeightKind;
import app.gymprint.gym.domain.EquipmentModel;
import app.gymprint.gym.domain.EquipmentType;
import app.gymprint.gym.repository.EquipmentModelRepository;
import app.gymprint.gym.repository.EquipmentStore;
import app.gymprint.gym.service.EquipmentDtos.EquipmentModelDto;
import app.gymprint.gym.service.EquipmentDtos.EquipmentTypeDto;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.web.rest.errors.NotFoundException;
import io.micrometer.core.instrument.MeterRegistry;
import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;
import java.util.function.Function;
import java.util.stream.Collectors;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Geräteprüfung und Gerätekatalog in der Administration (#90, FA-ADM-07, FA-GYM-32, ADR 0063). Neue Gerätedatensätze
 * der Mitglieder stehen ungeprüft in der Prüfliste, mit Vorschlag und Begründung (mögliche Dublette aus #83, abweichender
 * Gewichtsbereich). Freigeben, Korrigieren (auch Übungen entfernen, das dürfen nur Administratoren), Zusammenführen
 * (alle Gym-Geräte hängen auf den anderen Datensatz um, abweichende Werte bleiben) und Verwerfen (nur ohne Verwendung).
 * Jede Änderung wirkt in allen Gyms mit dem Datensatz ({@code gym-equipment} in der Änderungsfolge ihres Gyms,
 * Ausführbarkeit neu) und steht im Protokoll der Administration.
 *
 * <p>Gerätekatalog im MVP: die fünf Arten (Equipment-Klassen der Bibliothek für die Vorsortierung, Gewichtsart,
 * Standardbereich) und alle Datensätze durchsuchen und pflegen. Namen der Arten kommen aus den Übersetzungsdateien.
 */
@Service
public class EquipmentAdmin {

    public static final int MAX_REVIEW_ITEMS = 500;
    static final String TARGET = "equipment-model";
    static final String TARGET_TYPE = "equipment-type";

    /** Datensatz mit Stand für die Administration; wer ihn erfasst hat, steht nie darin. */
    public record AdminModelDto(EquipmentModelDto model, long version, Instant createdAt, String reviewStatus, UUID mergedIntoId, long equipmentCount) {}

    /** Ähnlicher Datensatz (Hinweis „ähnelt …“); {@code rangeDiffers}: Gewichtsbereich weicht ab. */
    public record SimilarModelDto(UUID id, String name, String typeId, String weightKind, BigDecimal weightMin, BigDecimal weightMax, boolean rangeDiffers) {}

    /** Gym, in dem das Gerät zuerst erfasst wurde (nur öffentliche Gyms). */
    public record FirstGymDto(UUID id, String name, String city) {}

    /** Eintrag „Neues Gerät · Studio Mitte · vor 3 Tagen“ der Prüfliste. */
    public record EquipmentReviewItemDto(String kind, AdminModelDto item, FirstGymDto gym, List<SimilarModelDto> similar) {}

    public record ModelPageDto(List<AdminModelDto> items, int page, int size) {}

    public record ModelMergeResultDto(AdminModelDto merged, AdminModelDto target, int reassigned) {}

    private final EquipmentModelRepository models;
    private final EquipmentStore store;
    private final EquipmentModelService modelService;
    private final GymChangeService history;
    private final GymExecutability executability;
    private final SyncChangeRecorder changes;
    private final AdminAuditService audit;
    private final NamedParameterJdbcTemplate jdbc;
    private final MeterRegistry meters;
    private final Clock clock;

    public EquipmentAdmin(
        EquipmentModelRepository models,
        EquipmentStore store,
        EquipmentModelService modelService,
        GymChangeService history,
        GymExecutability executability,
        SyncChangeRecorder changes,
        AdminAuditService audit,
        NamedParameterJdbcTemplate jdbc,
        MeterRegistry meters,
        Clock clock
    ) {
        this.models = models;
        this.store = store;
        this.modelService = modelService;
        this.history = history;
        this.executability = executability;
        this.changes = changes;
        this.audit = audit;
        this.jdbc = jdbc;
        this.meters = meters;
        this.clock = clock;
    }

    /** Offene Punkte der Prüfliste aus dem Gerätebestand. */
    @Transactional(readOnly = true)
    public long openReviewItems() {
        return store.countUnreviewedModels();
    }

    /** Ungeprüfte Datensätze, neueste zuerst, mit erstem Gym und ähnlichen Datensätzen. */
    @Transactional(readOnly = true)
    public List<EquipmentReviewItemDto> reviewList() {
        List<UUID> ids = store.unreviewedModels(MAX_REVIEW_ITEMS);
        Map<UUID, EquipmentModel> found = byId(ids);
        Map<UUID, EquipmentStore.FirstGym> gyms = store.firstPublicGyms(ids);
        Map<UUID, List<UUID>> suggested = new LinkedHashMap<>();
        for (EquipmentStore.CatalogReviewRow row : store.openCatalogReviews(ids)) {
            if (row.suggestedId() != null) {
                suggested.computeIfAbsent(row.modelId(), key -> new ArrayList<>()).add(row.suggestedId());
            }
        }
        Map<UUID, EquipmentModel> similarModels = byId(suggested.values().stream().flatMap(List::stream).distinct().toList());
        List<EquipmentReviewItemDto> items = new ArrayList<>();
        for (UUID id : ids) {
            EquipmentModel model = found.get(id);
            if (model == null) {
                continue;
            }
            EquipmentStore.FirstGym gym = gyms.get(id);
            List<SimilarModelDto> similar = suggested
                .getOrDefault(id, List.of())
                .stream()
                .map(similarModels::get)
                .filter(Objects::nonNull)
                .filter(EquipmentModel::isReviewable)
                .map(other -> similar(model, other))
                .toList();
            items.add(new EquipmentReviewItemDto("equipment", dto(model), gym == null ? null : new FirstGymDto(gym.gymId(), gym.name(), gym.city()), similar));
        }
        return items;
    }

    @Transactional(readOnly = true)
    public AdminModelDto get(UUID id) {
        return dto(models.findById(id).orElseThrow(NotFoundException::new));
    }

    /** Gerätekatalog: alle Datensätze durchsuchen, optional nach Art und Prüfstatus ({@code all} = alle). */
    @Transactional(readOnly = true)
    public ModelPageDto search(String query, String typeId, String reviewStatus, int page, int size) {
        if (typeId != null && EquipmentType.of(typeId).isEmpty()) {
            throw GymErrors.invalid();
        }
        String filter = reviewStatus == null || reviewStatus.isBlank() ? "all" : reviewStatus;
        if (!"all".equals(filter)) {
            try {
                EquipmentEnums.parse(EquipmentEnums.ReviewState.class, filter);
            } catch (IllegalArgumentException e) {
                throw GymErrors.invalid();
            }
        }
        int limit = Math.clamp(size, 1, EquipmentModelService.MAX_PAGE_SIZE);
        int offset = Math.max(0, page) * limit;
        List<EquipmentStore.ModelHit> hits = store.search(app.gymprint.gym.domain.GymSearchText.normalize(query), typeId, null, filter, offset, limit);
        Map<UUID, EquipmentModel> found = byId(hits.stream().map(EquipmentStore.ModelHit::id).toList());
        List<AdminModelDto> items = hits.stream().map(hit -> found.get(hit.id())).filter(Objects::nonNull).map(this::dto).toList();
        return new ModelPageDto(items, Math.max(0, page), limit);
    }

    /** Freigeben: Prüfstatus „geprüft“ in allen Gyms mit dem Datensatz. */
    @Transactional
    public AdminModelDto approve(UUID adminId, UUID id, long version) {
        EquipmentModel model = require(id, version);
        try {
            model.approve();
        } catch (IllegalStateException e) {
            throw GymErrors.modelNotReviewable();
        }
        EquipmentModel saved = models.saveAndFlush(model);
        store.closeCatalogReviews(id, "approved");
        touch(List.of(id));
        audit.record(adminId, "equipment-model.approve", TARGET, id, null);
        count("equipment-approve");
        return dto(saved);
    }

    /**
     * Korrigieren: Felder wie beim Ergänzen ({@code name}, {@code typeId}, Gewichte …, {@code exerciseIds} fügt hinzu),
     * dazu {@code removeExerciseIds} (nur hier); mit {@code approve} danach freigeben. Läuft als Moderation: ohne
     * Tageslimit, im Verlauf „von der Administration“.
     */
    @Transactional
    public AdminModelDto correct(UUID adminId, UUID id, long version, Map<String, Object> fields, List<UUID> removeExerciseIds, boolean approve) {
        EquipmentModel model = require(id, version);
        if (!model.isReviewable()) {
            throw GymErrors.modelNotReviewable();
        }
        List<UUID> removed = new ArrayList<>();
        for (UUID exerciseId : removeExerciseIds == null ? List.<UUID>of() : removeExerciseIds) {
            if (model.removeExercise(exerciseId)) {
                removed.add(exerciseId);
            }
        }
        if (!removed.isEmpty()) {
            models.saveAndFlush(model);
            GymModerationScope.run(adminId, () ->
                history.record(adminId, new GymChangeService.Change(null, id, null, GymChangeService.MODEL_EXERCISES_REMOVED, Map.of("exerciseIds", removed), null))
            );
            modelService.propagate(model);
        }
        if (fields != null && !fields.isEmpty()) {
            GymModerationScope.run(adminId, () -> modelService.patch(adminId, id, fields));
        }
        EquipmentModel current = models.findById(id).orElseThrow();
        if (approve) {
            current.approve();
            current = models.saveAndFlush(current);
            store.closeCatalogReviews(id, "approved");
            touch(List.of(id));
        }
        Set<String> changed = new java.util.TreeSet<>(fields == null ? Set.of() : fields.keySet());
        if (!removed.isEmpty()) {
            changed.add("removeExerciseIds");
        }
        audit.record(adminId, approve ? "equipment-model.correctAndApprove" : "equipment-model.change", TARGET, id, "fields=" + String.join(",", changed));
        count("equipment-correct");
        return dto(current);
    }

    /**
     * Zusammenführen: alle Gym-Geräte des Datensatzes zeigen danach auf {@code targetId}; ihre Gewichtswerte bleiben
     * (abweichende gelten als abweichend), Übungen des Datensatzes kommen zum Ziel hinzu, damit kein Gym eine Übung
     * verliert. Der Datensatz trägt danach „zusammengeführt“ und taucht in keiner Suche mehr auf.
     */
    @Transactional
    public ModelMergeResultDto merge(UUID adminId, UUID id, long version, UUID targetId) {
        if (Objects.equals(id, targetId)) {
            throw GymErrors.mergeTarget();
        }
        EquipmentModel model = require(id, version);
        EquipmentModel target = models.findById(targetId).orElseThrow(GymErrors::mergeTarget);
        if (!model.isReviewable() || !target.isReviewable()) {
            throw GymErrors.modelNotReviewable();
        }
        Instant now = clock.instant();
        boolean exercisesAdded = false;
        for (EquipmentModel.ModelExercise exercise : model.getExercises()) {
            if (!target.hasExercise(exercise.getExerciseId())) {
                target.addExercise(exercise.getExerciseId(), now, adminId);
                exercisesAdded = true;
            }
        }
        EquipmentModel savedTarget = exercisesAdded ? models.saveAndFlush(target) : target;
        List<EquipmentStore.TouchedEquipment> touched = store.repointModel(id, targetId, target.getWeightMin(), target.getWeightMax(), target.getWeightStep(), now);
        model.mergeInto(targetId);
        EquipmentModel saved = models.saveAndFlush(model);
        store.closeCatalogReviews(id, "dismissed");
        GymModerationScope.run(adminId, () -> {
            for (EquipmentStore.TouchedEquipment item : touched) {
                changes.recordScoped(GymService.scope(item.gymId()), GymEquipmentService.ENTITY, item.id(), SyncChangeKind.UPDATED, item.version());
                history.record(
                    adminId,
                    new GymChangeService.Change(item.gymId(), targetId, item.id(), GymChangeService.EQUIPMENT_MODEL_REPLACED, Map.of("modelId", id.toString()), Map.of("modelId", targetId.toString()))
                );
            }
            return null;
        });
        executability.markDue(touched.stream().map(EquipmentStore.TouchedEquipment::gymId).distinct().toList());
        if (exercisesAdded) {
            modelService.propagate(savedTarget);
        }
        audit.record(adminId, "equipment-model.merge", TARGET, id, "into=" + targetId + ";reassigned=" + touched.size());
        count("equipment-merge");
        return new ModelMergeResultDto(dto(saved), dto(models.findById(targetId).orElseThrow()), touched.size());
    }

    /** Verwerfen: nur ohne Gym-Gerät (sonst 409 {@code equipment-model-in-use}, dann zusammenführen). */
    @Transactional
    public AdminModelDto discard(UUID adminId, UUID id, long version) {
        EquipmentModel model = require(id, version);
        if (store.countEquipmentOfModel(id) > 0) {
            throw GymErrors.modelInUse();
        }
        try {
            model.discard();
        } catch (IllegalStateException e) {
            throw GymErrors.modelNotReviewable();
        }
        EquipmentModel saved = models.saveAndFlush(model);
        store.closeCatalogReviews(id, "dismissed");
        audit.record(adminId, "equipment-model.discard", TARGET, id, null);
        count("equipment-discard");
        return dto(saved);
    }

    // --- Arten ---

    @Transactional(readOnly = true)
    public List<EquipmentTypeDto> types() {
        return modelService.types();
    }

    /**
     * Ändert die pflegbaren Angaben einer Art: Equipment-Werte der Bibliothek (gültige Werte, mindestens einer),
     * Gewichtsart und Standardbereich (alle optional). Veralteter Stand: 409.
     */
    @Transactional
    public EquipmentTypeDto changeType(
        UUID adminId,
        String id,
        long version,
        List<String> libraryEquipment,
        String weightKind,
        BigDecimal weightMin,
        BigDecimal weightMax,
        BigDecimal weightStep
    ) {
        EquipmentType.of(id).orElseThrow(NotFoundException::new);
        if (libraryEquipment == null || libraryEquipment.isEmpty()) {
            throw GymErrors.invalid();
        }
        Set<String> valid = java.util.Arrays.stream(Equipment.values()).map(Equipment::wire).collect(Collectors.toSet());
        Set<String> clean = new LinkedHashSet<>();
        for (String value : libraryEquipment) {
            if (value == null || !valid.contains(value)) {
                throw GymErrors.invalid();
            }
            clean.add(value);
        }
        String kind = null;
        if (weightKind != null) {
            try {
                kind = EquipmentEnums.parse(WeightKind.class, weightKind).wire();
            } catch (IllegalArgumentException e) {
                throw GymErrors.invalid();
            }
        }
        for (BigDecimal value : new BigDecimal[] { weightMin, weightMax, weightStep }) {
            if (value != null && (value.signum() < 0 || value.compareTo(new BigDecimal("10000")) >= 0)) {
                throw GymErrors.invalid();
            }
        }
        if (weightMin != null && weightMax != null && weightMin.compareTo(weightMax) > 0) {
            throw GymErrors.invalid();
        }
        int updated = jdbc.update(
            """
            update equipment_type set library_equipment = :library, weight_kind = :kind, weight_min = :min, weight_max = :max,
              weight_step = :step, version = version + 1 where id = :id and version = :version""",
            new MapSqlParameterSource()
                .addValue("id", id)
                .addValue("version", version)
                .addValue("library", String.join(",", clean))
                .addValue("kind", kind)
                .addValue("min", weightMin, java.sql.Types.NUMERIC)
                .addValue("max", weightMax, java.sql.Types.NUMERIC)
                .addValue("step", weightStep, java.sql.Types.NUMERIC)
        );
        if (updated != 1) {
            throw new app.gymprint.web.rest.errors.GymprintException(
                org.springframework.http.HttpStatus.CONFLICT,
                app.gymprint.web.rest.errors.ProblemTypes.CONFLICT,
                "error.conflict"
            );
        }
        audit.record(adminId, "equipment-type.change", TARGET_TYPE, null, "type=" + id);
        count("equipment-type");
        return modelService.types().stream().filter(type -> type.id().equals(id)).findFirst().orElseThrow();
    }

    private EquipmentModel require(UUID id, long version) {
        EquipmentModel model = models.findById(id).orElseThrow(NotFoundException::new);
        if (model.getVersion() != version) {
            throw new app.gymprint.web.rest.errors.GymprintException(
                org.springframework.http.HttpStatus.CONFLICT,
                app.gymprint.web.rest.errors.ProblemTypes.CONFLICT,
                "error.conflict"
            );
        }
        return model;
    }

    private void touch(List<UUID> modelIds) {
        for (EquipmentStore.TouchedEquipment item : store.touch(modelIds, clock.instant())) {
            changes.recordScoped(GymService.scope(item.gymId()), GymEquipmentService.ENTITY, item.id(), SyncChangeKind.UPDATED, item.version());
        }
    }

    private Map<UUID, EquipmentModel> byId(List<UUID> ids) {
        if (ids.isEmpty()) {
            return Map.of();
        }
        return models.findAllByIdIn(ids).stream().collect(Collectors.toMap(EquipmentModel::getId, Function.identity()));
    }

    AdminModelDto dto(EquipmentModel model) {
        return new AdminModelDto(
            modelService.dto(model),
            model.getVersion(),
            model.getCreatedAt(),
            model.getReviewStatus().wire(),
            model.getMergedIntoId(),
            store.countEquipmentOfModel(model.getId())
        );
    }

    private static SimilarModelDto similar(EquipmentModel model, EquipmentModel other) {
        boolean differs = !same(model.getWeightMin(), other.getWeightMin()) || !same(model.getWeightMax(), other.getWeightMax());
        return new SimilarModelDto(
            other.getId(),
            other.getName(),
            other.getType().id(),
            other.getWeightKind() == null ? null : other.getWeightKind().wire(),
            other.getWeightMin(),
            other.getWeightMax(),
            differs
        );
    }

    private static boolean same(BigDecimal a, BigDecimal b) {
        return a == null ? b == null : b != null && a.compareTo(b) == 0;
    }

    private void count(String action) {
        meters.counter(GymModeration.METER, "action", action).increment();
    }
}
