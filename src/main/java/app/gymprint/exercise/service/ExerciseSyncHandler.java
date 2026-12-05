package app.gymprint.exercise.service;

import app.gymprint.exercise.domain.Category;
import app.gymprint.exercise.domain.Difficulty;
import app.gymprint.exercise.domain.Equipment;
import app.gymprint.exercise.domain.Exercise;
import app.gymprint.exercise.domain.MovementPattern;
import app.gymprint.exercise.domain.MuscleGroup;
import app.gymprint.exercise.domain.TrackingType;
import app.gymprint.exercise.domain.WireValue;
import app.gymprint.exercise.repository.ExerciseRepository;
import app.gymprint.sync.service.ConflictRule;
import app.gymprint.sync.service.EntitySyncHandler;
import app.gymprint.sync.service.FieldClocks;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.sync.service.SyncOperation;
import app.gymprint.sync.service.SyncOutcome;
import app.gymprint.sync.service.SyncProperties;
import java.time.Clock;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.function.Consumer;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.stereotype.Component;

/**
 * Eigene Übungen in der Synchronisation (#56, ADR 0031): anlegen, ändern und löschen auch offline, „neuester gewinnt“
 * je Feld. Herkunft, Sichtbarkeit und Prüfstatus setzt nur der Server; sie stehen im Stand, aber nicht im Patch.
 *
 * <ul>
 *   <li>Fremde und unbekannte IDs ergeben 404, auch Übungen für alle: Die Synchronisation sieht nur eigene.
 *   <li>Eine vorgeschlagene Übung ist für die Person nicht mehr änderbar und nicht löschbar (409
 *       {@code error.exercise.proposed}), weil andere sie schon nutzen können.
 *   <li>Löschen nur, wenn kein Modul eine Verwendung meldet ({@link ExerciseUsage}, 409 {@code error.exercise.inUse}).
 * </ul>
 */
@Component
public class ExerciseSyncHandler extends EntitySyncHandler<Exercise> {

    public static final String ENTITY = "exercise";

    static final Set<String> FIELDS = Set.of(
        "nameDe",
        "nameEn",
        "descriptionDe",
        "descriptionEn",
        "aliases",
        "category",
        "movementPattern",
        "equipment",
        "muscleGroups",
        "difficulty",
        "defaultTrackingType",
        "trackingTypes",
        "unilateral"
    );

    static final int MAX_ALIASES = 10;
    static final int MAX_MUSCLE_GROUPS = 8;

    private final ExerciseRepository exercises;
    private final ObjectProvider<ExerciseUsage> usages;
    private final ObjectProvider<ExerciseDeletionListener> deletionListeners;

    public ExerciseSyncHandler(
        ExerciseRepository exercises,
        ObjectProvider<ExerciseUsage> usages,
        ObjectProvider<ExerciseDeletionListener> deletionListeners,
        SyncChangeRecorder changes,
        Clock clock,
        SyncProperties properties
    ) {
        super(changes, clock, properties);
        this.exercises = exercises;
        this.usages = usages;
        this.deletionListeners = deletionListeners;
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
        Optional<Exercise> existing = find(ownerId, operation.id());
        if (existing.isPresent() && !existing.get().isPrivate()) {
            throw ExerciseErrors.proposed();
        }
        return super.apply(ownerId, operation);
    }

    /**
     * Legt eine eigene Übung der Person aus einer Definition an (Felder wie im Patch, #62: Kopie aus einem geteilten
     * Plan). Ungültige Werte ergeben dieselben Fehler wie im Abgleich. Die Meldung an die Änderungsfolge übernimmt der
     * Aufrufer.
     */
    Exercise createOwn(UUID ownerId, UUID id, Map<String, Object> definition) {
        Exercise exercise = newEntity(ownerId, id);
        for (String field : FIELDS) {
            if (definition.containsKey(field)) {
                set(exercise, field, definition.get(field));
            }
        }
        return save(exercise);
    }

    /** Nur die Felder, die eine Person selbst setzt; für die Momentaufnahme eines geteilten Plans (#62). */
    static Map<String, Object> definitionOf(Exercise entity) {
        Map<String, Object> fields = new LinkedHashMap<>(fieldsOfExercise(entity));
        fields.keySet().retainAll(FIELDS);
        return fields;
    }

    /** Verwendungen der eigenen Übung; leer heißt löschbar. */
    List<ExerciseUsage.ExerciseUse> usesOf(UUID exerciseId, UUID ownerId) {
        return usages.orderedStream().flatMap(usage -> usage.uses(exerciseId, ownerId).stream()).toList();
    }

    @Override
    protected Set<String> fields() {
        return FIELDS;
    }

    @Override
    protected Optional<Exercise> find(UUID ownerId, UUID id) {
        return exercises.findByIdAndOwnerId(id, ownerId);
    }

    @Override
    protected boolean idTaken(UUID id) {
        return exercises.existsById(id);
    }

    @Override
    protected Exercise newEntity(UUID ownerId, UUID id) {
        return Exercise.member(id, ownerId);
    }

    @Override
    protected void set(Exercise entity, String field, Object value) {
        switch (field) {
            case "nameDe" -> entity.changeNameDe(name(value));
            case "nameEn" -> entity.changeNameEn(name(value));
            case "descriptionDe" -> entity.changeDescriptionDe(description(value));
            case "descriptionEn" -> entity.changeDescriptionEn(description(value));
            case "aliases" -> entity.changeAliases(aliases(value));
            case "category" -> entity.changeCategory(required(Category.class, value));
            case "movementPattern" -> entity.changeMovementPattern(required(MovementPattern.class, value));
            case "equipment" -> entity.changeEquipment(required(Equipment.class, value));
            case "muscleGroups" -> entity.changeMuscleGroups(values(MuscleGroup.class, value, MAX_MUSCLE_GROUPS));
            case "difficulty" -> entity.changeDifficulty(value == null ? null : required(Difficulty.class, value));
            case "defaultTrackingType" -> entity.changeDefaultTrackingType(required(TrackingType.class, value));
            case "trackingTypes" -> entity.changeTrackingTypes(values(TrackingType.class, value, TrackingType.values().length));
            case "unilateral" -> entity.changeUnilateral(bool(value));
            default -> throw new IllegalArgumentException(field);
        }
    }

    @Override
    protected Map<String, Object> fieldsOf(Exercise entity) {
        return fieldsOfExercise(entity);
    }

    /** Felder wie im Sync-Protokoll, dazu die Angaben, die nur der Server setzt; auch für den Export. */
    static Map<String, Object> fieldsOfExercise(Exercise entity) {
        Map<String, Object> fields = new LinkedHashMap<>();
        fields.put("slug", entity.getSlug());
        fields.put("nameDe", entity.getNameDe());
        fields.put("nameEn", entity.getNameEn());
        fields.put("descriptionDe", entity.getDescriptionDe());
        fields.put("descriptionEn", entity.getDescriptionEn());
        fields.put("aliases", List.copyOf(entity.getAliases()));
        fields.put("category", wire(entity.getCategory()));
        fields.put("movementPattern", wire(entity.getMovementPattern()));
        fields.put("equipment", wire(entity.getEquipment()));
        fields.put("muscleGroups", entity.getMuscleGroups().stream().map(WireValue::wire).toList());
        fields.put("difficulty", wire(entity.getDifficulty()));
        fields.put("defaultTrackingType", wire(entity.getDefaultTrackingType()));
        fields.put("trackingTypes", entity.getTrackingTypes().stream().map(WireValue::wire).toList());
        fields.put("unilateral", entity.isUnilateral());
        fields.put("origin", entity.getOrigin().wire());
        fields.put("visibility", entity.getVisibility().wire());
        fields.put("reviewStatus", entity.getReviewStatus().wire());
        fields.put("active", entity.isActive());
        fields.put("mergedIntoId", entity.getMergedIntoId());
        fields.put("sourceLinks", List.copyOf(entity.getSourceLinks()));
        return fields;
    }

    @Override
    protected FieldClocks clocks(Exercise entity) {
        return FieldClocks.parse(entity.getFieldClock());
    }

    @Override
    protected void setClocks(Exercise entity, FieldClocks clocks) {
        entity.changeFieldClock(clocks.format());
    }

    @Override
    protected Exercise save(Exercise entity) {
        if (!entity.missingRequiredFields().isEmpty()) {
            throw ExerciseErrors.invalid();
        }
        return exercises.saveAndFlush(entity);
    }

    @Override
    protected void delete(Exercise entity) {
        if (!usesOf(entity.getId(), entity.getOwnerId()).isEmpty()) {
            throw ExerciseErrors.inUse();
        }
        // Persönliches zur Übung (z. B. Übungseinstellungen, #71) verschwindet mit ihr
        deletionListeners.orderedStream().forEach(listener -> listener.beforeDelete(entity.getOwnerId(), entity.getId()));
        exercises.delete(entity);
    }

    @Override
    protected void forEach(UUID ownerId, Consumer<Exercise> action) {
        exercises.findAllByOwnerIdOrderByIdAsc(ownerId).forEach(action);
    }

    private static String wire(WireValue value) {
        return value == null ? null : value.wire();
    }

    private static String name(Object value) {
        if (value instanceof String text && text.strip().length() <= Exercise.MAX_NAME) {
            return text.strip();
        }
        throw ExerciseErrors.invalid();
    }

    private static String description(Object value) {
        if (value == null) {
            return null;
        }
        if (value instanceof String text && text.length() <= Exercise.MAX_DESCRIPTION) {
            return text.isBlank() ? null : text.strip();
        }
        throw ExerciseErrors.invalid();
    }

    private static List<String> aliases(Object value) {
        if (value == null) {
            return List.of();
        }
        if (!(value instanceof List<?> list) || list.size() > MAX_ALIASES) {
            throw ExerciseErrors.invalid();
        }
        Set<String> aliases = new LinkedHashSet<>();
        for (Object item : list) {
            if (!(item instanceof String text) || text.isBlank() || text.strip().length() > Exercise.MAX_NAME) {
                throw ExerciseErrors.invalid();
            }
            aliases.add(text.strip());
        }
        return new ArrayList<>(aliases);
    }

    private static <E extends Enum<E> & WireValue> E required(Class<E> type, Object value) {
        if (value instanceof String text) {
            try {
                return WireValue.parse(type, text);
            } catch (IllegalArgumentException e) {
                throw ExerciseErrors.invalid();
            }
        }
        throw ExerciseErrors.invalid();
    }

    /** Liste ohne Wiederholungen in der gegebenen Reihenfolge; leer ist erlaubt, die Pflicht prüft das Speichern. */
    private static <E extends Enum<E> & WireValue> List<E> values(Class<E> type, Object value, int max) {
        if (!(value instanceof List<?> list) || list.size() > max) {
            throw ExerciseErrors.invalid();
        }
        Set<E> values = new LinkedHashSet<>();
        for (Object item : list) {
            if (!values.add(required(type, item))) {
                throw ExerciseErrors.invalid();
            }
        }
        return new ArrayList<>(values);
    }

    private static boolean bool(Object value) {
        if (value instanceof Boolean flag) {
            return flag;
        }
        throw ExerciseErrors.invalid();
    }
}
