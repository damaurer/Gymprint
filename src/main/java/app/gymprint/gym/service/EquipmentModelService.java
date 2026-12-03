package app.gymprint.gym.service;

import app.gymprint.exercise.service.ExerciseService;
import app.gymprint.gym.domain.EquipmentEnums;
import app.gymprint.gym.domain.EquipmentModel;
import app.gymprint.gym.domain.EquipmentType;
import app.gymprint.gym.domain.GymSearchText;
import app.gymprint.gym.repository.EquipmentModelRepository;
import app.gymprint.gym.repository.EquipmentStore;
import app.gymprint.gym.repository.GymStore;
import app.gymprint.gym.service.EquipmentDtos.EquipmentModelDto;
import app.gymprint.gym.service.EquipmentDtos.EquipmentModelPageDto;
import app.gymprint.gym.service.EquipmentDtos.EquipmentTypeDto;
import app.gymprint.gym.service.EquipmentDtos.ModelChangeDto;
import app.gymprint.gym.service.EquipmentInput.ModelFields;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.web.rest.errors.NotFoundException;
import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.UUID;
import java.util.function.Function;
import java.util.stream.Collectors;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Gerätedatensätze der Mitglieder (#83, FA-GYM-08, FA-GYM-31, FA-GYM-32, E-16, ADR 0056): erste Erfassung, Gerätesuche,
 * Ergänzen und Übungen hinzufügen. Gerätedatensätze sind für alle Angemeldeten lesbar. Jeder Schreibzugriff läuft über
 * {@link GymWriteGuard} und schreibt den Änderungsverlauf ({@link GymChangeService}); Änderungen gehen an alle Gym-Geräte
 * des Datensatzes weiter (nicht abweichende Gewichtswerte, FR-19) und von dort in die Änderungsfolge der Gyms.
 *
 * <p>Eigene Übungen, die einem Gerät zugeordnet werden, werden automatisch für alle vorgeschlagen (FA-EXER-10). In Logs
 * stehen höchstens IDs.
 */
@Service
public class EquipmentModelService {

    /** Name in der Warteschlange (Erfassen und Ergänzen offline). */
    public static final String ENTITY = "equipment-model";

    public static final int DEFAULT_PAGE_SIZE = 20;
    public static final int MAX_PAGE_SIZE = 50;

    /** Ab dieser Ähnlichkeit der Bezeichnung (bei gleicher Art und gleichem Herstellertext) ein Prüfpunkt „Dublette“. */
    static final double DUPLICATE_THRESHOLD = 0.6;
    static final int MAX_DUPLICATES = 3;

    private final EquipmentModelRepository models;
    private final EquipmentStore store;
    private final GymStore gyms;
    private final GymAccessPolicy policy;
    private final GymWriteGuard guard;
    private final GymChangeService history;
    private final ExerciseService exercises;
    private final SyncChangeRecorder changes;
    private final NamedParameterJdbcTemplate jdbc;
    private final GymExecutability executability;
    private final Clock clock;

    public EquipmentModelService(
        EquipmentModelRepository models,
        EquipmentStore store,
        GymStore gyms,
        GymAccessPolicy policy,
        GymWriteGuard guard,
        GymChangeService history,
        ExerciseService exercises,
        SyncChangeRecorder changes,
        NamedParameterJdbcTemplate jdbc,
        GymExecutability executability,
        Clock clock
    ) {
        this.models = models;
        this.store = store;
        this.gyms = gyms;
        this.policy = policy;
        this.guard = guard;
        this.history = history;
        this.exercises = exercises;
        this.changes = changes;
        this.jdbc = jdbc;
        this.executability = executability;
        this.clock = clock;
    }

    /**
     * Die feste Auswahlliste der Arten mit der Zuordnung zu den Equipment-Werten der Bibliothek, Gewichtsart und
     * Standardbereich (gepflegt in der Administration, #90). Fehlt eine Zeile, gelten die Vorgaben aus {@link EquipmentType}.
     */
    @Transactional(readOnly = true)
    public List<EquipmentTypeDto> types() {
        Map<String, EquipmentTypeDto> rows = new LinkedHashMap<>();
        jdbc
            .getJdbcTemplate()
            .query(
                "select id, name_de, name_en, library_equipment, weight_kind, weight_min, weight_max, weight_step, version from equipment_type order by position",
                rs -> {
                    String library = rs.getString("library_equipment");
                    rows.put(
                        rs.getString("id"),
                        new EquipmentTypeDto(
                            rs.getString("id"),
                            rs.getString("name_de"),
                            rs.getString("name_en"),
                            library == null || library.isBlank() ? List.of() : List.of(library.split(",")),
                            rs.getString("weight_kind"),
                            rs.getBigDecimal("weight_min"),
                            rs.getBigDecimal("weight_max"),
                            rs.getBigDecimal("weight_step"),
                            rs.getLong("version")
                        )
                    );
                }
            );
        List<EquipmentTypeDto> types = new ArrayList<>();
        for (EquipmentType type : EquipmentType.values()) {
            EquipmentTypeDto row = rows.get(type.id());
            types.add(row != null ? row : new EquipmentTypeDto(type.id(), type.id(), type.id(), type.libraryEquipment(), null, null, null, null, 0));
        }
        return types;
    }

    /**
     * Gerätesuche (FA-GYM-08): ähnliche Bezeichnung, Hersteller- oder Modelltext, gefiltert nach Art. Mit {@code gymId}
     * kommen Datensätze aus Gyms desselben Anbieters zuerst (nicht lesbares Gym: 404), dann die verbreitetsten.
     */
    @Transactional(readOnly = true)
    public EquipmentModelPageDto search(UUID viewer, String query, String typeId, UUID gymId, int page, int size) {
        if (typeId != null && EquipmentType.of(typeId).isEmpty()) {
            throw GymErrors.invalid();
        }
        UUID providerId = null;
        if (gymId != null) {
            providerId = gyms.find(policy.visibleTo(viewer), gymId).orElseThrow(NotFoundException::new).providerId();
        }
        List<EquipmentStore.ModelHit> hits = store.search(GymSearchText.normalize(query), typeId, providerId, gymId, page * size, size);
        Map<UUID, EquipmentModel> found = models
            .findAllByIdIn(hits.stream().map(EquipmentStore.ModelHit::id).toList())
            .stream()
            .collect(Collectors.toMap(EquipmentModel::getId, Function.identity()));
        List<EquipmentModelDto> items = hits
            .stream()
            .filter(hit -> found.containsKey(hit.id()))
            .map(hit -> EquipmentModelDto.of(found.get(hit.id()), hit.gymCount(), hit.sameProvider()))
            .toList();
        return new EquipmentModelPageDto(items, page, size);
    }

    @Transactional(readOnly = true)
    public EquipmentModelDto get(UUID id) {
        return dto(models.findById(id).orElseThrow(NotFoundException::new));
    }

    /** Datensatz als Entität für andere Dienste des Moduls; unbekannt: 404. */
    @Transactional(readOnly = true)
    EquipmentModel model(UUID id) {
        return models.findById(id).orElseThrow(NotFoundException::new);
    }

    /**
     * Erste Erfassung (FA-GYM-31): Bezeichnung und Art Pflicht, alles andere optional. Eigene Übungen werden für alle
     * vorgeschlagen; mögliche Dubletten unter den Datensätzen werden als Prüfpunkt vorgemerkt, verhindern das Anlegen
     * aber nicht (die Gerätesuche läuft vorher im Client).
     *
     * @param id vom Gerät vergeben (Warteschlange) oder leer
     */
    @Transactional
    public ModelChangeDto create(UUID viewer, UUID id, Map<String, Object> body) {
        ModelFields fields = EquipmentInput.model(body);
        if (fields.name().value() == null || fields.type().value() == null) {
            throw GymErrors.invalid();
        }
        guard.check(viewer);
        EquipmentModel model = new EquipmentModel(id == null ? UUID.randomUUID() : id, fields.name().value(), fields.type().value(), viewer);
        applyValues(model, fields);
        List<UUID> proposed = addExercises(viewer, model, fields.exerciseIds());
        guard.count(viewer);
        EquipmentModel saved = models.saveAndFlush(model);
        history.record(viewer, new GymChangeService.Change(null, saved.getId(), null, GymChangeService.MODEL_CREATED, null, snapshot(saved)));
        Instant now = clock.instant();
        for (UUID duplicate : store.duplicates(saved.getId(), saved.getSearchName(), saved.getType().id(), saved.getSearchManufacturer(), DUPLICATE_THRESHOLD, MAX_DUPLICATES)) {
            store.insertDuplicateReview(saved.getId(), duplicate, now);
        }
        return new ModelChangeDto(dto(saved), proposed);
    }

    /**
     * Ergänzen (FA-GYM-32): Angegebene Felder ändern den gemeinsamen Datensatz für alle, Übungen kommen hinzu (entfernen
     * nur Administratoren, #90). Nicht abweichende Gewichtswerte der Gym-Geräte übernehmen die Änderung. Ohne
     * tatsächliche Änderung zählt nichts.
     */
    @Transactional
    public ModelChangeDto patch(UUID viewer, UUID id, Map<String, Object> body) {
        ModelFields fields = EquipmentInput.model(body);
        EquipmentModel model = writable(id);
        if (model.getOrigin() == EquipmentEnums.Origin.TYPE && body.keySet().stream().anyMatch(key -> !"exerciseIds".equals(key))) {
            // Typmodelle (#135) folgen dem Gerätetyp; Mitglieder ergänzen nur Übungen
            throw GymErrors.invalid();
        }
        if ((fields.name().present() && fields.name().value() == null) || (fields.type().present() && fields.type().value() == null)) {
            throw GymErrors.invalid();
        }
        guard.check(viewer);
        Map<String, Object> before = snapshot(model);
        List<UUID> knownExercises = model.getExercises().stream().map(EquipmentModel.ModelExercise::getExerciseId).toList();
        fields.name().ifPresent().ifPresent(model::changeName);
        fields.type().ifPresent().ifPresent(model::changeType);
        applyValues(model, fields);
        List<UUID> proposed = addExercises(viewer, model, fields.exerciseIds());
        Map<String, Object> after = snapshot(model);
        if (before.equals(after)) {
            return new ModelChangeDto(dto(model), proposed);
        }
        guard.count(viewer);
        EquipmentModel saved = models.saveAndFlush(model);
        Map<String, Object> oldValue = new LinkedHashMap<>();
        Map<String, Object> newValue = new LinkedHashMap<>();
        before.forEach((key, value) -> {
            if (!"exerciseIds".equals(key) && !Objects.equals(value, after.get(key))) {
                oldValue.put(key, value);
                newValue.put(key, after.get(key));
            }
        });
        if (!newValue.isEmpty()) {
            history.record(viewer, new GymChangeService.Change(null, saved.getId(), null, GymChangeService.MODEL_CHANGED, oldValue, newValue));
        }
        List<UUID> added = saved.getExercises().stream().map(EquipmentModel.ModelExercise::getExerciseId).filter(e -> !knownExercises.contains(e)).toList();
        if (!added.isEmpty()) {
            history.record(viewer, new GymChangeService.Change(null, saved.getId(), null, GymChangeService.MODEL_EXERCISES_ADDED, null, Map.of("exerciseIds", added)));
        }
        propagate(saved);
        return new ModelChangeDto(dto(saved), proposed);
    }

    /**
     * Datensatz zum Ändern (#90): ein zusammengeführter leitet auf sein Ziel um (eine offline vorbereitete Ergänzung
     * landet dort, wo die Gym-Geräte jetzt hängen), ein verworfener ergibt 409 {@code equipment-model-not-reviewable}.
     */
    EquipmentModel writable(UUID id) {
        EquipmentModel model = model(id);
        for (int hop = 0; model.getMergedIntoId() != null && hop < 5; hop++) {
            model = model(model.getMergedIntoId());
        }
        if (!model.isReviewable()) {
            throw GymErrors.modelNotReviewable();
        }
        return model;
    }

    /** Aus der Warteschlange: unbekannte ID = erste Erfassung mit dieser ID, bekannte = Ergänzen. */
    @Transactional
    public ModelChangeDto apply(UUID viewer, UUID id, Map<String, Object> body) {
        return models.findById(id).isPresent() ? patch(viewer, id, body) : create(viewer, id, body);
    }

    /** Gibt den Datensatz an alle seine Gym-Geräte weiter und meldet sie in der Änderungsfolge ihres Gyms. */
    void propagate(EquipmentModel model) {
        List<EquipmentStore.TouchedEquipment> all = store.propagate(model.getId(), model.getWeightMin(), model.getWeightMax(), model.getWeightStep(), clock.instant());
        // Neue Übungen am Datensatz ändern die Ausführbarkeit in allen Gyms mit dem Gerät
        executability.markDue(all.stream().map(EquipmentStore.TouchedEquipment::gymId).distinct().toList());
        for (EquipmentStore.TouchedEquipment touched : all) {
            changes.recordScoped(GymService.scope(touched.gymId()), GymEquipmentService.ENTITY, touched.id(), SyncChangeKind.UPDATED, touched.version());
        }
    }

    EquipmentModelDto dto(EquipmentModel model) {
        return EquipmentModelDto.of(model, store.gymCounts(List.of(model.getId())).getOrDefault(model.getId(), 0), false);
    }

    private static void applyValues(EquipmentModel model, ModelFields fields) {
        if (fields.manufacturerText().present()) {
            model.changeManufacturerText(fields.manufacturerText().value());
        }
        if (fields.modelText().present()) {
            model.changeModelText(fields.modelText().value());
        }
        if (fields.weightKind().present()) {
            model.changeWeightKind(fields.weightKind().value());
        }
        BigDecimal min = fields.weightMin().present() ? fields.weightMin().value() : model.getWeightMin();
        BigDecimal max = fields.weightMax().present() ? fields.weightMax().value() : model.getWeightMax();
        BigDecimal step = fields.weightStep().present() ? fields.weightStep().value() : model.getWeightStep();
        if (min != null && max != null && min.compareTo(max) > 0) {
            throw GymErrors.invalid();
        }
        model.changeWeights(min, max, step);
        if (fields.adjustments().present()) {
            model.replaceAdjustments(fields.adjustments().value());
        }
    }

    /** Fügt Übungen hinzu; eigene werden für alle vorgeschlagen. Liefert die dabei vorgeschlagenen. */
    private List<UUID> addExercises(UUID viewer, EquipmentModel model, List<UUID> exerciseIds) {
        List<UUID> proposed = new ArrayList<>();
        Instant now = clock.instant();
        for (UUID exerciseId : exerciseIds) {
            ExerciseService.SharedUse use = exercises.shareForEquipment(viewer, exerciseId).orElseThrow(EquipmentErrors::exerciseUnavailable);
            if (use.rejected()) {
                throw EquipmentErrors.exerciseRejected();
            }
            if (use.proposed()) {
                proposed.add(use.exerciseId());
            }
            model.addExercise(use.exerciseId(), now, viewer);
        }
        if (model.getExercises().size() > EquipmentInput.MAX_EXERCISES * 2) {
            throw GymErrors.invalid();
        }
        return proposed;
    }

    /** Werte für Vergleich und Änderungsverlauf. */
    static Map<String, Object> snapshot(EquipmentModel model) {
        Map<String, Object> values = new LinkedHashMap<>();
        values.put("name", model.getName());
        values.put("typeId", model.getType().id());
        values.put("manufacturerText", model.getManufacturerText());
        values.put("modelText", model.getModelText());
        values.put("weightKind", model.getWeightKind() == null ? null : model.getWeightKind().wire());
        values.put("weightMin", plain(model.getWeightMin()));
        values.put("weightMax", plain(model.getWeightMax()));
        values.put("weightStep", plain(model.getWeightStep()));
        values.put("adjustments", model.getAdjustments().stream().map(a -> Map.of("name", a.name(), "steps", a.steps() == null ? "" : a.steps())).toList());
        values.put("exerciseIds", model.getExercises().stream().map(EquipmentModel.ModelExercise::getExerciseId).toList());
        return values;
    }

    /** Gewicht ohne Rolle der Nachkommastellen (1.5 = 1.50). */
    static String plain(BigDecimal value) {
        return value == null ? null : value.stripTrailingZeros().toPlainString();
    }
}
