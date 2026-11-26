package app.gymprint.plan.service;

import app.gymprint.exercise.domain.TrackingType;
import app.gymprint.exercise.domain.WireValue;
import app.gymprint.plan.domain.IntensityUnit;
import app.gymprint.plan.domain.PlanExercise;
import app.gymprint.plan.domain.PlanGroupType;
import app.gymprint.plan.domain.PlanOrigin;
import app.gymprint.plan.domain.PlanTag;
import app.gymprint.plan.domain.SetSide;
import app.gymprint.plan.domain.SetTemplate;
import app.gymprint.plan.domain.WorkoutPlan;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.UUID;
import java.util.regex.Pattern;
import org.springframework.stereotype.Component;
import tools.jackson.core.JacksonException;
import tools.jackson.core.type.TypeReference;
import tools.jackson.databind.json.JsonMapper;

/**
 * Übersetzt Pläne zwischen Sync-Protokoll, kanonischer Form und Entität (#58, ADR 0033).
 *
 * <p>Kanonische Form: eine Map mit den Feldern aus {@link #FIELDS} in fester Reihenfolge; Texte gekürzt, Tags in der
 * Reihenfolge der Liste, Übungen als {@link PlanExerciseData}. Gleiche Inhalte ergeben gleiche Werte, egal ob sie aus
 * einem Patch, einer gespeicherten Fassung oder der Datenbank kommen. Prüft Aufbau und Wertebereiche, auch der Gruppen
 * ({@link PlanGroups}); ob eine Übung verwendet werden darf, prüft {@link PlanSyncHandler}.
 */
@Component
public class PlanCodec {

    public static final List<String> FIELDS = List.of("name", "description", "tags", "origin", "archived", "exercises");

    static final int MAX_PARAMS = 20;
    static final int MAX_PARAMS_JSON = 2000;
    static final int MAX_PARAM_TEXT = 200;

    private static final Set<String> EXERCISE_KEYS = Set.of("id", "exerciseId", "trackingType", "params", "groupId", "groupType", "groupParams", "sets");
    private static final Set<String> SET_KEYS = Set.of(
        "weightKg",
        "reps",
        "durationSeconds",
        "distanceMeters",
        "rounds",
        "intensityValue",
        "intensityUnit",
        "side",
        "restSeconds"
    );
    private static final Pattern PARAM_KEY = Pattern.compile("[a-zA-Z][a-zA-Z0-9]{0,39}");
    private static final TypeReference<Map<String, Object>> MAP = new TypeReference<>() {};

    private final JsonMapper json;

    public PlanCodec(JsonMapper json) {
        this.json = json;
    }

    // --- Protokoll → kanonisch ---

    /** Ein Feld aus Patch oder Fassung in kanonischer Form; ungültige Werte ergeben {@code error.validation}. */
    public Object parse(String field, Object value) {
        return switch (field) {
            case "name" -> name(value);
            case "description" -> description(value);
            case "tags" -> tags(value);
            case "origin" -> wire(PlanOrigin.class, value).wire();
            case "archived" -> bool(value);
            case "exercises" -> exercises(value);
            default -> throw PlanErrors.invalid();
        };
    }

    /** Nur die Felder des Patches, kanonisch. */
    public Map<String, Object> parsePatch(Map<String, Object> patch) {
        Map<String, Object> parsed = new LinkedHashMap<>();
        for (String field : FIELDS) {
            if (patch.containsKey(field)) {
                parsed.put(field, parse(field, patch.get(field)));
            }
        }
        return parsed;
    }

    /** Gespeicherte Fassung ({@link #toJson}) zurück in kanonische Form. */
    public Map<String, Object> parseState(String stateJson) {
        try {
            return parsePatch(json.readValue(stateJson, MAP));
        } catch (JacksonException e) {
            throw new IllegalStateException("revision unreadable", e);
        }
    }

    // --- Entität → kanonisch ---

    public Map<String, Object> state(WorkoutPlan plan) {
        Map<String, Object> state = new LinkedHashMap<>();
        state.put("name", plan.getName());
        state.put("description", plan.getDescription());
        state.put("tags", plan.getTags().stream().sorted().map(WireValue::wire).toList());
        state.put("origin", plan.getOrigin().wire());
        state.put("archived", plan.isArchived());
        state.put("exercises", plan.getExercises().stream().map(PlanCodec::data).toList());
        return state;
    }

    static PlanExerciseData data(PlanExercise exercise) {
        return new PlanExerciseData(
            exercise.getId(),
            exercise.getExerciseId(),
            wireOrNull(exercise.getTrackingType()),
            exercise.getParams(),
            exercise.getGroupId(),
            wireOrNull(exercise.getGroupType()),
            exercise.getGroupParams(),
            exercise.getSets().stream().map(PlanCodec::data).toList()
        );
    }

    private static SetTemplateData data(SetTemplate set) {
        return new SetTemplateData(
            set.getWeightKg(),
            set.getReps(),
            set.getDurationSeconds(),
            set.getDistanceMeters(),
            set.getRounds(),
            set.getIntensityValue(),
            wireOrNull(set.getIntensityUnit()),
            wireOrNull(set.getSide()),
            set.getRestSeconds()
        );
    }

    // --- kanonisch → Entität ---

    /** Übernimmt einen kanonischen Wert in die Entität. Die Prüfung der Übungs-IDs macht der Aufrufer vorher. */
    public void apply(WorkoutPlan plan, String field, Object value) {
        switch (field) {
            case "name" -> plan.changeName((String) value);
            case "description" -> plan.changeDescription((String) value);
            case "tags" -> plan.changeTags(((List<?>) value).stream().map(tag -> WireValue.parse(PlanTag.class, (String) tag)).toList());
            case "origin" -> plan.changeOrigin(WireValue.parse(PlanOrigin.class, (String) value));
            case "archived" -> plan.changeArchived((Boolean) value);
            case "exercises" -> applyExercises(plan, exerciseList(value));
            default -> throw new IllegalArgumentException(field);
        }
    }

    private static void applyExercises(WorkoutPlan plan, List<PlanExerciseData> exercises) {
        plan.arrangeExercises(exercises.stream().map(PlanExerciseData::id).toList());
        for (PlanExerciseData data : exercises) {
            PlanExercise exercise = plan.exercise(data.id());
            exercise.changeExerciseId(data.exerciseId());
            exercise.changeTrackingType(data.trackingType() == null ? null : WireValue.parse(TrackingType.class, data.trackingType()));
            exercise.changeParams(data.params());
            exercise.changeGroup(
                data.groupId(),
                data.groupType() == null ? null : WireValue.parse(PlanGroupType.class, data.groupType()),
                data.groupParams()
            );
            exercise.changeSets(
                data
                    .sets()
                    .stream()
                    .map(set ->
                        new SetTemplate(
                            set.weightKg(),
                            set.reps(),
                            set.durationSeconds(),
                            set.distanceMeters(),
                            set.rounds(),
                            set.intensityValue(),
                            set.intensityUnit() == null ? null : WireValue.parse(IntensityUnit.class, set.intensityUnit()),
                            set.side() == null ? null : WireValue.parse(SetSide.class, set.side()),
                            set.restSeconds()
                        )
                    )
                    .toList()
            );
        }
    }

    @SuppressWarnings("unchecked")
    static List<PlanExerciseData> exerciseList(Object value) {
        return (List<PlanExerciseData>) value;
    }

    // --- kanonisch → Protokoll ---

    /** Kanonische Felder für Client, Export und Fassungen; leere Angaben in Übungen und Sätzen entfallen. */
    public Map<String, Object> toWire(Map<String, Object> state) {
        Map<String, Object> wire = new LinkedHashMap<>();
        state.forEach((field, value) -> wire.put(field, "exercises".equals(field) ? exerciseList(value).stream().map(this::toWire).toList() : value));
        return wire;
    }

    private Map<String, Object> toWire(PlanExerciseData exercise) {
        Map<String, Object> wire = new LinkedHashMap<>();
        wire.put("id", exercise.id());
        wire.put("exerciseId", exercise.exerciseId());
        putIfPresent(wire, "trackingType", exercise.trackingType());
        putIfPresent(wire, "params", exercise.params() == null ? null : readParams(exercise.params()));
        putIfPresent(wire, "groupId", exercise.groupId());
        putIfPresent(wire, "groupType", exercise.groupType());
        putIfPresent(wire, "groupParams", exercise.groupParams() == null ? null : readParams(exercise.groupParams()));
        wire.put("sets", exercise.sets().stream().map(PlanCodec::toWire).toList());
        return wire;
    }

    private static Map<String, Object> toWire(SetTemplateData set) {
        Map<String, Object> wire = new LinkedHashMap<>();
        putIfPresent(wire, "weightKg", set.weightKg());
        putIfPresent(wire, "reps", set.reps());
        putIfPresent(wire, "durationSeconds", set.durationSeconds());
        putIfPresent(wire, "distanceMeters", set.distanceMeters());
        putIfPresent(wire, "rounds", set.rounds());
        putIfPresent(wire, "intensityValue", set.intensityValue());
        putIfPresent(wire, "intensityUnit", set.intensityUnit());
        putIfPresent(wire, "side", set.side());
        putIfPresent(wire, "restSeconds", set.restSeconds());
        return wire;
    }

    /** Fassung als JSON-Text; gleiche Inhalte ergeben denselben Text. */
    public String toJson(Map<String, Object> state) {
        return json.writeValueAsString(toWire(state));
    }

    /** SHA-256 der Fassung, für {@code content_hash}. */
    public static String hash(String stateJson) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(stateJson.getBytes(StandardCharsets.UTF_8)));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    // --- Prüfung einzelner Werte ---

    private static String name(Object value) {
        if (value instanceof String text && !text.isBlank() && text.strip().length() <= WorkoutPlan.MAX_NAME) {
            return text.strip();
        }
        throw PlanErrors.invalid();
    }

    private static String description(Object value) {
        if (value == null) {
            return null;
        }
        if (value instanceof String text && text.length() <= WorkoutPlan.MAX_DESCRIPTION) {
            return text.isBlank() ? null : text.strip();
        }
        throw PlanErrors.invalid();
    }

    private static List<String> tags(Object value) {
        if (value == null) {
            return List.of();
        }
        if (!(value instanceof List<?> list) || list.size() > PlanTag.values().length) {
            throw PlanErrors.invalid();
        }
        Set<PlanTag> tags = new HashSet<>();
        for (Object item : list) {
            if (!tags.add(wire(PlanTag.class, item))) {
                throw PlanErrors.invalid();
            }
        }
        return tags.stream().sorted(Comparator.naturalOrder()).map(WireValue::wire).toList();
    }

    private List<PlanExerciseData> exercises(Object value) {
        if (value == null) {
            return List.of();
        }
        if (!(value instanceof List<?> list) || list.size() > WorkoutPlan.MAX_EXERCISES) {
            throw PlanErrors.invalid();
        }
        List<PlanExerciseData> exercises = new ArrayList<>();
        Set<UUID> ids = new HashSet<>();
        for (Object item : list) {
            PlanExerciseData exercise = exercise(item);
            if (!ids.add(exercise.id())) {
                throw PlanErrors.invalid();
            }
            exercises.add(exercise);
        }
        if (!PlanGroups.consistent(exercises)) {
            throw PlanErrors.invalid();
        }
        return List.copyOf(exercises);
    }

    private PlanExerciseData exercise(Object value) {
        Map<?, ?> map = object(value, EXERCISE_KEYS);
        UUID groupId = uuid(map.get("groupId"), false);
        PlanGroupType type = map.get("groupType") == null ? null : wire(PlanGroupType.class, map.get("groupType"));
        if ((groupId == null) != (type == null) || (groupId == null && map.get("groupParams") != null)) {
            throw PlanErrors.invalid();
        }
        if (type != null) {
            PlanGroups.checkParams(type, map.get("groupParams"));
        }
        String groupType = type == null ? null : type.wire();
        String groupParams = type == null ? null : params(map.get("groupParams"));
        Object rawSets = map.get("sets");
        if (rawSets != null && !(rawSets instanceof List<?>)) {
            throw PlanErrors.invalid();
        }
        List<?> rawList = rawSets == null ? List.of() : (List<?>) rawSets;
        if (rawList.size() > WorkoutPlan.MAX_SETS) {
            throw PlanErrors.invalid();
        }
        return new PlanExerciseData(
            uuid(map.get("id"), true),
            uuid(map.get("exerciseId"), true),
            map.get("trackingType") == null ? null : wire(TrackingType.class, map.get("trackingType")).wire(),
            map.get("params") == null ? null : params(map.get("params")),
            groupId,
            groupType,
            groupParams,
            rawList.stream().map(PlanCodec::set).toList()
        );
    }

    private static SetTemplateData set(Object value) {
        Map<?, ?> map = object(value, SET_KEYS);
        BigDecimal intensity = decimal(map.get("intensityValue"), new BigDecimal("100000"));
        String unit = map.get("intensityUnit") == null ? null : wire(IntensityUnit.class, map.get("intensityUnit")).wire();
        if ((intensity == null) != (unit == null)) {
            throw PlanErrors.invalid();
        }
        return new SetTemplateData(
            decimal(map.get("weightKg"), new BigDecimal("1000")),
            integer(map.get("reps"), 0, 1000),
            integer(map.get("durationSeconds"), 0, 86_400),
            decimal(map.get("distanceMeters"), new BigDecimal("1000000")),
            integer(map.get("rounds"), 1, 1000),
            intensity,
            unit,
            map.get("side") == null ? null : wire(SetSide.class, map.get("side")).wire(),
            integer(map.get("restSeconds"), 0, 3600)
        );
    }

    /** Flaches JSON-Objekt (Zahlen, Texte, Wahrheitswerte) als Text mit sortierten Schlüsseln; leere Werte entfallen. */
    private String params(Object value) {
        if (!(value instanceof Map<?, ?> map) || map.size() > MAX_PARAMS) {
            throw PlanErrors.invalid();
        }
        Map<String, Object> sorted = new TreeMap<>();
        for (Map.Entry<?, ?> entry : map.entrySet()) {
            if (!(entry.getKey() instanceof String key) || !PARAM_KEY.matcher(key).matches()) {
                throw PlanErrors.invalid();
            }
            Object item = entry.getValue();
            if (item == null) {
                continue;
            }
            if (item instanceof Number number) {
                sorted.put(key, canonicalNumber(number));
            } else if (item instanceof Boolean || (item instanceof String text && text.length() <= MAX_PARAM_TEXT)) {
                sorted.put(key, item);
            } else {
                throw PlanErrors.invalid();
            }
        }
        if (sorted.isEmpty()) {
            return null;
        }
        String text = json.writeValueAsString(sorted);
        if (text.length() > MAX_PARAMS_JSON) {
            throw PlanErrors.invalid();
        }
        return text;
    }

    private Map<String, Object> readParams(String text) {
        try {
            return json.readValue(text, MAP);
        } catch (JacksonException e) {
            throw new IllegalStateException("params unreadable", e);
        }
    }

    private static Object canonicalNumber(Number number) {
        double value = number.doubleValue();
        if (!Double.isFinite(value)) {
            throw PlanErrors.invalid();
        }
        if (value == Math.rint(value) && Math.abs(value) < 1e15) {
            return (long) value;
        }
        return value;
    }

    private static Map<?, ?> object(Object value, Set<String> keys) {
        if (!(value instanceof Map<?, ?> map) || !keys.containsAll(map.keySet())) {
            throw PlanErrors.invalid();
        }
        return map;
    }

    private static UUID uuid(Object value, boolean required) {
        if (value == null && !required) {
            return null;
        }
        if (value instanceof UUID id) {
            return id;
        }
        if (value instanceof String text) {
            try {
                return UUID.fromString(text);
            } catch (IllegalArgumentException e) {
                throw PlanErrors.invalid();
            }
        }
        throw PlanErrors.invalid();
    }

    private static Integer integer(Object value, int min, int max) {
        if (value == null) {
            return null;
        }
        if (value instanceof Number number) {
            double d = number.doubleValue();
            if (d == Math.rint(d) && d >= min && d <= max) {
                return (int) d;
            }
        }
        throw PlanErrors.invalid();
    }

    /** Dezimalzahl mit einer Nachkommastelle (FR-06), 0 bis {@code max}. */
    private static BigDecimal decimal(Object value, BigDecimal max) {
        if (value == null) {
            return null;
        }
        if (value instanceof Number number && Double.isFinite(number.doubleValue())) {
            BigDecimal decimal = new BigDecimal(number.toString()).setScale(1, RoundingMode.HALF_UP);
            if (decimal.signum() >= 0 && decimal.compareTo(max) <= 0) {
                return decimal;
            }
        }
        throw PlanErrors.invalid();
    }

    private static boolean bool(Object value) {
        if (value instanceof Boolean flag) {
            return flag;
        }
        throw PlanErrors.invalid();
    }

    private static <E extends Enum<E> & WireValue> E wire(Class<E> type, Object value) {
        if (value instanceof String text) {
            try {
                return WireValue.parse(type, text);
            } catch (IllegalArgumentException e) {
                throw PlanErrors.invalid();
            }
        }
        throw PlanErrors.invalid();
    }

    private static String wireOrNull(WireValue value) {
        return value == null ? null : value.wire();
    }

    private static void putIfPresent(Map<String, Object> map, String key, Object value) {
        if (value != null) {
            map.put(key, value);
        }
    }
}
