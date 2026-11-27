package app.gymprint.workout.service;

import app.gymprint.exercise.domain.TrackingType;
import app.gymprint.exercise.domain.WireValue;
import app.gymprint.plan.domain.IntensityUnit;
import app.gymprint.plan.domain.PlanGroupType;
import app.gymprint.plan.domain.SetSide;
import app.gymprint.sync.service.SyncProperties;
import app.gymprint.workout.domain.ExerciseStatus;
import app.gymprint.workout.domain.InputMethod;
import app.gymprint.workout.domain.LoggedSet;
import app.gymprint.workout.domain.SessionExercise;
import app.gymprint.workout.domain.SetType;
import app.gymprint.workout.domain.SkipReason;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.time.temporal.ChronoUnit;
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
 * Werte des Trainings zwischen Sync-Protokoll und Entitäten (#64): Prüfung von Aufbau und Wertebereichen, Zeitpunkte
 * vom Gerät höchstens {@code maxClockSkew} in der Zukunft (wie #48), Sätze aller Erfassungsarten. Ungültige Werte
 * ergeben {@code error.validation}, ohne den Inhalt zu nennen.
 */
@Component
public class WorkoutCodec {

    /** Felder eines Satzes im Protokoll; {@code id} und {@code sessionExerciseId} kommen hinzu. */
    public static final List<String> SET_FIELDS = List.of(
        "position",
        "setType",
        "weightKg",
        "reps",
        "durationSeconds",
        "distanceMeters",
        "rounds",
        "intensityValue",
        "intensityUnit",
        "side",
        "effort",
        "note",
        "inputMethod",
        "startedAt",
        "completedAt",
        "calories",
        "heartRate",
        "inclinePercent",
        "round",
        "partial"
    );

    static final Set<String> EXERCISE_KEYS = Set.of(
        "id",
        "exerciseId",
        "exerciseName",
        "trackingType",
        "params",
        "groupId",
        "groupType",
        "groupParams",
        "planExerciseId",
        "targets",
        "sets",
        "status",
        "skipReason",
        "skipNote",
        "replacedExerciseId",
        "replacedExerciseName"
    );

    /** Werte eines Zielsatzes aus dem Plan, die für die Planerfüllung zählen (#67). */
    static final Set<String> TARGET_KEYS = Set.of("weightKg", "reps", "durationSeconds", "distanceMeters", "rounds");

    private static final int MAX_PARAMS = 20;
    private static final int MAX_PARAMS_JSON = 2000;
    private static final int MAX_PARAM_TEXT = 200;
    private static final Pattern PARAM_KEY = Pattern.compile("[a-zA-Z][a-zA-Z0-9]{0,39}");
    private static final TypeReference<Map<String, Object>> MAP = new TypeReference<>() {};

    private final JsonMapper json;
    private final Clock clock;
    private final Duration maxClockSkew;

    public WorkoutCodec(JsonMapper json, Clock clock, SyncProperties properties) {
        this.json = json;
        this.clock = clock;
        this.maxClockSkew = properties.maxClockSkew();
    }

    // --- Sätze ---

    /** Setzt ein Feld eines Satzes; Paare (Intensität und Einheit) prüft {@link #checkSet}. */
    public void setField(LoggedSet set, String field, Object value) {
        switch (field) {
            case "position" -> set.changePosition(required(integer(value, 0, 1000)));
            case "setType" -> set.changeSetType(value == null ? SetType.NORMAL : wire(SetType.class, value));
            case "weightKg" -> set.changeWeightKg(decimal(value, new BigDecimal("1000")));
            case "reps" -> set.changeReps(integer(value, 0, 1000));
            case "durationSeconds" -> set.changeDurationSeconds(integer(value, 0, 86_400));
            case "distanceMeters" -> set.changeDistanceMeters(decimal(value, new BigDecimal("1000000")));
            case "rounds" -> set.changeRounds(integer(value, 0, 1000));
            case "intensityValue" -> set.changeIntensityValue(decimal(value, new BigDecimal("100000")));
            case "intensityUnit" -> set.changeIntensityUnit(value == null ? null : wire(IntensityUnit.class, value));
            case "side" -> set.changeSide(value == null ? null : wire(SetSide.class, value));
            case "effort" -> set.changeEffort(decimal(value, BigDecimal.TEN));
            case "note" -> set.changeNote(text(value, LoggedSet.MAX_NOTE));
            case "inputMethod" -> set.changeInputMethod(value == null ? InputMethod.TAP : wire(InputMethod.class, value));
            case "startedAt" -> set.changeStartedAt(instant(value));
            case "completedAt" -> set.changeCompletedAt(instant(value));
            case "calories" -> set.changeCalories(integer(value, 0, 20_000));
            case "heartRate" -> set.changeHeartRate(integer(value, 0, 300));
            case "inclinePercent" -> set.changeInclinePercent(decimal(value, new BigDecimal("40")));
            case "round" -> set.changeRound(integer(value, 1, 10_000));
            case "partial" -> set.changePartial(value != null && bool(value));
            default -> throw WorkoutErrors.invalid();
        }
    }

    /** Prüft einen Satz als Ganzes vor dem Speichern. */
    public static void checkSet(LoggedSet set) {
        if ((set.getIntensityValue() == null) != (set.getIntensityUnit() == null)) {
            throw WorkoutErrors.invalid();
        }
        if (set.getStartedAt() != null && set.getCompletedAt() != null && set.getCompletedAt().isBefore(set.getStartedAt())) {
            throw WorkoutErrors.invalid();
        }
    }

    /** Satz wie im Protokoll, ohne {@code version}. */
    public static Map<String, Object> setToWire(LoggedSet set) {
        Map<String, Object> fields = new LinkedHashMap<>();
        fields.put("id", set.getId());
        fields.put("sessionExerciseId", set.getExercise() == null ? null : set.getExercise().getId());
        fields.put("position", set.getPosition());
        fields.put("setType", set.getSetType().wire());
        fields.put("weightKg", set.getWeightKg());
        fields.put("reps", set.getReps());
        fields.put("durationSeconds", set.getDurationSeconds());
        fields.put("distanceMeters", set.getDistanceMeters());
        fields.put("rounds", set.getRounds());
        fields.put("intensityValue", set.getIntensityValue());
        fields.put("intensityUnit", wireOrNull(set.getIntensityUnit()));
        fields.put("side", wireOrNull(set.getSide()));
        fields.put("effort", set.getEffort());
        fields.put("note", set.getNote());
        fields.put("inputMethod", set.getInputMethod().wire());
        fields.put("startedAt", set.getStartedAt());
        fields.put("completedAt", set.getCompletedAt());
        fields.put("calories", set.getCalories());
        fields.put("heartRate", set.getHeartRate());
        fields.put("inclinePercent", set.getInclinePercent());
        fields.put("round", set.getRound());
        fields.put("partial", set.isPartial());
        return fields;
    }

    // --- Übungen einer Einheit ---

    /** Rohdaten einer Übung der Einheit; die Übungs-ID prüft der Aufrufer. */
    public record ExerciseInput(SessionExercise exercise, List<Map<?, ?>> sets) {}

    /** Liest die Übungen einer Einheit in Reihenfolge; Positionen ergeben sich aus der Liste. */
    public List<ExerciseInput> exercises(Object value, int maxExercises) {
        if (!(value instanceof List<?> list) || list.size() > maxExercises) {
            throw WorkoutErrors.invalid();
        }
        java.util.ArrayList<ExerciseInput> result = new java.util.ArrayList<>();
        Set<UUID> ids = new java.util.HashSet<>();
        for (int position = 0; position < list.size(); position++) {
            Map<?, ?> map = object(list.get(position), EXERCISE_KEYS);
            UUID id = uuid(map.get("id"), true);
            if (!ids.add(id)) {
                throw WorkoutErrors.invalid();
            }
            SessionExercise exercise = new SessionExercise(id);
            exercise.changePosition(position);
            exercise.changeExerciseId(uuid(map.get("exerciseId"), true));
            exercise.changeExerciseName(required(text(map.get("exerciseName"), SessionExercise.MAX_NAME)));
            exercise.changeTrackingType(wire(TrackingType.class, map.get("trackingType")));
            exercise.changeParams(map.get("params") == null ? null : params(map.get("params")));
            UUID groupId = uuid(map.get("groupId"), false);
            PlanGroupType groupType = map.get("groupType") == null ? null : wire(PlanGroupType.class, map.get("groupType"));
            if ((groupId == null) != (groupType == null)) {
                throw WorkoutErrors.invalid();
            }
            exercise.changeGroup(groupId, groupType);
            if (map.get("groupParams") != null && groupId == null) {
                throw WorkoutErrors.invalid();
            }
            exercise.changeGroupParams(groupParams(map.get("groupParams")));
            exercise.changePlanExerciseId(uuid(map.get("planExerciseId"), false));
            exercise.changeTargets(targets(map.get("targets")));
            status(exercise, map);
            Object sets = map.get("sets") == null ? List.of() : map.get("sets");
            if (!(sets instanceof List<?> setList) || setList.size() > SessionExercise.MAX_SETS) {
                throw WorkoutErrors.invalid();
            }
            List<Map<?, ?>> setMaps = new java.util.ArrayList<>();
            for (Object set : setList) {
                if (!(set instanceof Map<?, ?> setMap)) {
                    throw WorkoutErrors.invalid();
                }
                setMaps.add(setMap);
            }
            result.add(new ExerciseInput(exercise, setMaps));
        }
        return result;
    }

    /**
     * Status einer Übung (#72): Grund und Notiz nur beim Überspringen (Grund Pflicht), ersetzte Übung nur beim Ersetzen
     * (Name Pflicht, Verweis wahlweise).
     */
    private static void status(SessionExercise exercise, Map<?, ?> map) {
        ExerciseStatus status = map.get("status") == null ? null : wire(ExerciseStatus.class, map.get("status"));
        boolean skipped = status == ExerciseStatus.SKIPPED;
        boolean replaced = status == ExerciseStatus.REPLACED;
        if (!skipped && (map.get("skipReason") != null || map.get("skipNote") != null)) {
            throw WorkoutErrors.invalid();
        }
        if (!replaced && (map.get("replacedExerciseId") != null || map.get("replacedExerciseName") != null)) {
            throw WorkoutErrors.invalid();
        }
        exercise.changeStatus(
            status,
            skipped ? wire(SkipReason.class, required(map.get("skipReason"))) : null,
            skipped ? text(map.get("skipNote"), SessionExercise.MAX_SKIP_NOTE) : null,
            replaced ? uuid(map.get("replacedExerciseId"), false) : null,
            replaced ? required(text(map.get("replacedExerciseName"), SessionExercise.MAX_NAME)) : null
        );
    }

    /** Ein neuer Satz aus seinem Protokollobjekt ({@code id} und Felder aus {@link #SET_FIELDS}). */
    public LoggedSet newSet(UUID ownerId, Map<?, ?> map, int position) {
        for (Object key : map.keySet()) {
            if (!"id".equals(key) && !SET_FIELDS.contains(key)) {
                throw WorkoutErrors.invalid();
            }
        }
        LoggedSet set = new LoggedSet(uuid(map.get("id"), true), ownerId);
        set.changePosition(position);
        for (String field : SET_FIELDS) {
            if (map.containsKey(field) && !("position".equals(field) && map.get(field) == null)) {
                setField(set, field, map.get(field));
            }
        }
        checkSet(set);
        return set;
    }

    public static Map<String, Object> exerciseToWire(SessionExercise exercise, JsonMapper json) {
        Map<String, Object> fields = new LinkedHashMap<>();
        fields.put("id", exercise.getId());
        fields.put("exerciseId", exercise.getExerciseId());
        fields.put("exerciseName", exercise.getExerciseName());
        fields.put("trackingType", exercise.getTrackingType().wire());
        fields.put("params", exercise.getParams() == null ? null : readObject(json, exercise.getParams()));
        fields.put("groupId", exercise.getGroupId());
        fields.put("groupType", wireOrNull(exercise.getGroupType()));
        fields.put("groupParams", exercise.getGroupParams() == null ? null : readObject(json, exercise.getGroupParams()));
        fields.put("planExerciseId", exercise.getPlanExerciseId());
        fields.put("targets", jsonList(json, exercise.getTargets()));
        fields.put("sets", exercise.getSets().stream().map(WorkoutCodec::setToWire).toList());
        fields.put("status", wireOrNull(exercise.getStatus()));
        fields.put("skipReason", wireOrNull(exercise.getSkipReason()));
        fields.put("skipNote", exercise.getSkipNote());
        fields.put("replacedExerciseId", exercise.getReplacedExerciseId());
        fields.put("replacedExerciseName", exercise.getReplacedExerciseName());
        return fields;
    }

    /** Erlaubte Parameter einer Gruppe mit Grenzen wie {@code PlanGroups} (ADR 0035). */
    private static final Map<String, int[]> GROUP_PARAM_RANGES = Map.of(
        "rounds",
        new int[] { 1, 50 },
        "timeCapSeconds",
        new int[] { 60, 7200 },
        "minutes",
        new int[] { 1, 120 },
        "restAfterSeconds",
        new int[] { 0, 3600 }
    );

    /**
     * Parameter der Gruppe (#70) als JSON-Text in kanonischer Form: nur ganze Zahlen in den Grenzen der Planübung;
     * {@code null} ohne. Die Art passt der Plan an (Momentaufnahme), hier zählt nur die Form.
     */
    String groupParams(Object value) {
        if (value == null) {
            return null;
        }
        Map<?, ?> map = object(value, GROUP_PARAM_RANGES.keySet());
        Map<String, Object> result = new TreeMap<>();
        for (Map.Entry<?, ?> entry : map.entrySet()) {
            int[] range = GROUP_PARAM_RANGES.get((String) entry.getKey());
            putIfPresent(result, (String) entry.getKey(), integer(entry.getValue(), range[0], range[1]));
        }
        return result.isEmpty() ? null : json.writeValueAsString(result);
    }

    /** Zielsätze als JSON-Text mit festen Schlüsseln; {@code null} ohne Zielsätze. */
    String targets(Object value) {
        if (value == null) {
            return null;
        }
        if (!(value instanceof List<?> list) || list.size() > SessionExercise.MAX_SETS) {
            throw WorkoutErrors.invalid();
        }
        java.util.ArrayList<Map<String, Object>> result = new java.util.ArrayList<>();
        for (Object item : list) {
            Map<?, ?> map = object(item, TARGET_KEYS);
            Map<String, Object> target = new TreeMap<>();
            putIfPresent(target, "weightKg", decimal(map.get("weightKg"), new BigDecimal("1000")));
            putIfPresent(target, "reps", integer(map.get("reps"), 0, 1000));
            putIfPresent(target, "durationSeconds", integer(map.get("durationSeconds"), 0, 86_400));
            putIfPresent(target, "distanceMeters", decimal(map.get("distanceMeters"), new BigDecimal("1000000")));
            putIfPresent(target, "rounds", integer(map.get("rounds"), 0, 1000));
            result.add(target);
        }
        return result.isEmpty() ? null : json.writeValueAsString(result);
    }

    /** Gespeicherte JSON-Liste von Objekten (Zielsätze, Bestleistungen); leer ohne Text. */
    public static List<Map<String, Object>> jsonList(JsonMapper json, String text) {
        if (text == null) {
            return List.of();
        }
        try {
            return json.readValue(text, new TypeReference<List<Map<String, Object>>>() {});
        } catch (JacksonException e) {
            throw new IllegalStateException("JSON unreadable", e);
        }
    }

    private static void putIfPresent(Map<String, Object> map, String key, Object value) {
        if (value != null) {
            map.put(key, value);
        }
    }

    // --- Stand des aktiven Trainings ---

    /** Stand als JSON-Text; {@code exercises}, falls vorhanden, ist eine Liste von Objekten. */
    public String state(Object value) {
        if (!(value instanceof Map<?, ?> map)) {
            throw WorkoutErrors.invalid();
        }
        Object exercises = map.get("exercises");
        if (exercises != null && !(exercises instanceof List<?> list && list.stream().allMatch(Map.class::isInstance))) {
            throw WorkoutErrors.invalid();
        }
        String text = json.writeValueAsString(map);
        if (text.length() > app.gymprint.workout.domain.ActiveWorkout.MAX_STATE) {
            throw WorkoutErrors.invalid();
        }
        return text;
    }

    public Map<String, Object> readState(String text) {
        return readObject(json, text);
    }

    public String writeState(Map<String, Object> state) {
        return json.writeValueAsString(state);
    }

    // --- Einzelwerte ---

    /** Zeitpunkt vom Gerät auf Millisekunden, höchstens {@code maxClockSkew} nach der Serverzeit (#48). */
    public Instant instant(Object value) {
        if (value == null) {
            return null;
        }
        Instant parsed;
        if (value instanceof Instant instant) {
            parsed = instant;
        } else if (value instanceof String text) {
            try {
                parsed = Instant.parse(text);
            } catch (DateTimeParseException e) {
                throw WorkoutErrors.invalid();
            }
        } else {
            throw WorkoutErrors.invalid();
        }
        // Millisekunden wie im Client; die Datenbank rundete feinere Werte sonst anders als die Rechnung hier
        Instant latest = clock.instant().plus(maxClockSkew).truncatedTo(ChronoUnit.MILLIS);
        Instant millis = parsed.truncatedTo(ChronoUnit.MILLIS);
        return millis.isAfter(latest) ? latest : millis;
    }

    public static LocalDate date(Object value) {
        if (value == null) {
            return null;
        }
        if (value instanceof String text) {
            try {
                return LocalDate.parse(text);
            } catch (DateTimeParseException e) {
                throw WorkoutErrors.invalid();
            }
        }
        throw WorkoutErrors.invalid();
    }

    public static UUID uuid(Object value, boolean required) {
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
                throw WorkoutErrors.invalid();
            }
        }
        throw WorkoutErrors.invalid();
    }

    public static Integer integer(Object value, int min, int max) {
        if (value == null) {
            return null;
        }
        if (value instanceof Number number) {
            double d = number.doubleValue();
            if (d == Math.rint(d) && d >= min && d <= max) {
                return (int) d;
            }
        }
        throw WorkoutErrors.invalid();
    }

    /** Dezimalzahl mit einer Nachkommastelle (FR-06), 0 bis {@code max}. */
    public static BigDecimal decimal(Object value, BigDecimal max) {
        if (value == null) {
            return null;
        }
        if (value instanceof Number number && Double.isFinite(number.doubleValue())) {
            BigDecimal decimal = new BigDecimal(number.toString()).setScale(1, RoundingMode.HALF_UP);
            if (decimal.signum() >= 0 && decimal.compareTo(max) <= 0) {
                return decimal;
            }
        }
        throw WorkoutErrors.invalid();
    }

    /** Text gekürzt um Leerraum am Rand; leer wird {@code null}. */
    public static String text(Object value, int max) {
        if (value == null) {
            return null;
        }
        if (!(value instanceof String text)) {
            throw WorkoutErrors.invalid();
        }
        String trimmed = text.strip();
        if (trimmed.length() > max) {
            throw WorkoutErrors.invalid();
        }
        return trimmed.isEmpty() ? null : trimmed;
    }

    public static boolean bool(Object value) {
        if (value instanceof Boolean flag) {
            return flag;
        }
        throw WorkoutErrors.invalid();
    }

    public static <E extends Enum<E> & WireValue> E wire(Class<E> type, Object value) {
        if (value instanceof String text) {
            try {
                return WireValue.parse(type, text);
            } catch (IllegalArgumentException e) {
                throw WorkoutErrors.invalid();
            }
        }
        throw WorkoutErrors.invalid();
    }

    public static <T> T required(T value) {
        if (value == null) {
            throw WorkoutErrors.invalid();
        }
        return value;
    }

    static String wireOrNull(WireValue value) {
        return value == null ? null : value.wire();
    }

    /** Flaches JSON-Objekt (Zahlen, Texte, Wahrheitswerte) als Text mit sortierten Schlüsseln, wie in Plänen. */
    private String params(Object value) {
        if (!(value instanceof Map<?, ?> map) || map.size() > MAX_PARAMS) {
            throw WorkoutErrors.invalid();
        }
        Map<String, Object> sorted = new TreeMap<>();
        for (Map.Entry<?, ?> entry : map.entrySet()) {
            if (!(entry.getKey() instanceof String key) || !PARAM_KEY.matcher(key).matches()) {
                throw WorkoutErrors.invalid();
            }
            Object item = entry.getValue();
            if (item == null) {
                continue;
            }
            if (item instanceof Number number && Double.isFinite(number.doubleValue())) {
                double d = number.doubleValue();
                sorted.put(key, d == Math.rint(d) && Math.abs(d) < 1e15 ? (Object) (long) d : (Object) d);
            } else if (item instanceof Boolean || (item instanceof String text && text.length() <= MAX_PARAM_TEXT)) {
                sorted.put(key, item);
            } else {
                throw WorkoutErrors.invalid();
            }
        }
        if (sorted.isEmpty()) {
            return null;
        }
        String text = json.writeValueAsString(sorted);
        if (text.length() > MAX_PARAMS_JSON) {
            throw WorkoutErrors.invalid();
        }
        return text;
    }

    private static Map<?, ?> object(Object value, Set<String> keys) {
        if (!(value instanceof Map<?, ?> map) || !keys.containsAll(map.keySet())) {
            throw WorkoutErrors.invalid();
        }
        return map;
    }

    private static Map<String, Object> readObject(JsonMapper json, String text) {
        try {
            return json.readValue(text, MAP);
        } catch (JacksonException e) {
            throw new IllegalStateException("JSON unreadable", e);
        }
    }
}
