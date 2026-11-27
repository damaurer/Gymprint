package app.gymprint.settings.service;

import app.gymprint.exercise.domain.WireValue;
import app.gymprint.sync.service.SyncOperation;
import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.UUID;
import java.util.regex.Pattern;
import org.springframework.http.HttpStatus;
import tools.jackson.core.JacksonException;
import tools.jackson.core.type.TypeReference;
import tools.jackson.databind.json.JsonMapper;

/** Prüfung und Abbildung der Werte von Übungs- und Geräteeinstellungen (#71); ungültige Werte ergeben 400. */
final class SettingValues {

    static final int MAX_PARAMS = 20;
    static final int MAX_PARAMS_JSON = 2000;
    static final int MAX_PARAM_TEXT = 200;
    static final int MAX_ENTRIES = 20;
    static final int MAX_ENTRY_TEXT = 40;

    private static final Pattern PARAM_KEY = Pattern.compile("[a-zA-Z][a-zA-Z0-9]{0,39}");
    private static final TypeReference<Map<String, Object>> MAP = new TypeReference<>() {};
    private static final TypeReference<List<Map<String, String>>> ENTRIES = new TypeReference<>() {};

    private SettingValues() {}

    static UUID uuid(Object value) {
        if (value instanceof UUID id) {
            return id;
        }
        if (value instanceof String text) {
            try {
                return UUID.fromString(text);
            } catch (IllegalArgumentException e) {
                throw invalid();
            }
        }
        throw invalid();
    }

    static Integer integer(Object value, int min, int max) {
        if (value == null) {
            return null;
        }
        if (value instanceof Number number) {
            double d = number.doubleValue();
            if (d == Math.rint(d) && d >= min && d <= max) {
                return (int) d;
            }
        }
        throw invalid();
    }

    static Instant instant(Object value) {
        if (value == null) {
            return null;
        }
        if (value instanceof String text) {
            try {
                return Instant.parse(text);
            } catch (DateTimeParseException e) {
                throw invalid();
            }
        }
        throw invalid();
    }

    static <E extends Enum<E> & WireValue> E wire(Class<E> type, Object value) {
        if (value == null) {
            return null;
        }
        if (value instanceof String text) {
            try {
                return WireValue.parse(type, text);
            } catch (IllegalArgumentException e) {
                throw invalid();
            }
        }
        throw invalid();
    }

    static String wireOrNull(WireValue value) {
        return value == null ? null : value.wire();
    }

    /** Flaches JSON-Objekt (Zahlen, Texte, Wahrheitswerte) mit sortierten Schlüsseln; leer ergibt {@code null}. */
    static String params(JsonMapper json, Object value) {
        if (value == null) {
            return null;
        }
        if (!(value instanceof Map<?, ?> map) || map.size() > MAX_PARAMS) {
            throw invalid();
        }
        Map<String, Object> sorted = new TreeMap<>();
        for (Map.Entry<?, ?> entry : map.entrySet()) {
            if (!(entry.getKey() instanceof String key) || !PARAM_KEY.matcher(key).matches()) {
                throw invalid();
            }
            Object item = entry.getValue();
            if (item == null) {
                continue;
            }
            if (item instanceof Number number) {
                double d = number.doubleValue();
                if (!Double.isFinite(d)) {
                    throw invalid();
                }
                sorted.put(key, d == Math.rint(d) && Math.abs(d) < 1e15 ? (Object) (long) d : (Object) d);
            } else if (item instanceof Boolean || (item instanceof String text && text.length() <= MAX_PARAM_TEXT)) {
                sorted.put(key, item);
            } else {
                throw invalid();
            }
        }
        if (sorted.isEmpty()) {
            return null;
        }
        String text = json.writeValueAsString(sorted);
        if (text.length() > MAX_PARAMS_JSON) {
            throw invalid();
        }
        return text;
    }

    static Map<String, Object> readParams(JsonMapper json, String text) {
        if (text == null) {
            return null;
        }
        try {
            return json.readValue(text, MAP);
        } catch (JacksonException e) {
            throw new IllegalStateException("params unreadable", e);
        }
    }

    /**
     * Liste aus Name und Wert (FA-SET-EX-02); Namen und Werte gekürzt, nicht leer, Namen eindeutig ohne Rücksicht auf
     * Groß- und Kleinschreibung. Leer ergibt {@code null}.
     */
    static String entries(JsonMapper json, Object value) {
        if (value == null) {
            return null;
        }
        if (!(value instanceof List<?> list) || list.size() > MAX_ENTRIES) {
            throw invalid();
        }
        List<Map<String, String>> result = new ArrayList<>();
        java.util.Set<String> names = new java.util.HashSet<>();
        for (Object item : list) {
            if (!(item instanceof Map<?, ?> map) || !java.util.Set.of("name", "value").containsAll(map.keySet())) {
                throw invalid();
            }
            String name = text(map.get("name"));
            String entryValue = text(map.get("value"));
            if (!names.add(name.toLowerCase(java.util.Locale.ROOT))) {
                throw invalid();
            }
            Map<String, String> entry = new LinkedHashMap<>();
            entry.put("name", name);
            entry.put("value", entryValue);
            result.add(entry);
        }
        return result.isEmpty() ? null : json.writeValueAsString(result);
    }

    static List<Map<String, String>> readEntries(JsonMapper json, String text) {
        if (text == null) {
            return List.of();
        }
        try {
            return json.readValue(text, ENTRIES);
        } catch (JacksonException e) {
            throw new IllegalStateException("entries unreadable", e);
        }
    }

    private static String text(Object value) {
        if (value instanceof String text && !text.isBlank() && text.strip().length() <= MAX_ENTRY_TEXT) {
            return text.strip();
        }
        throw invalid();
    }

    /**
     * Die Übung eines vorhandenen Datensatzes steht mit seiner ID fest: Ein mitgesendetes {@code exerciseId} muss
     * passen und fällt dann aus dem Patch, damit es nie als „älter verworfen“ zurückkommt.
     */
    static SyncOperation withoutExerciseId(SyncOperation operation, UUID existing) {
        Map<String, Object> patch = operation.patchOrEmpty();
        if (!patch.containsKey("exerciseId")) {
            return operation;
        }
        if (!existing.equals(uuid(patch.get("exerciseId")))) {
            throw invalid();
        }
        Map<String, Object> rest = new LinkedHashMap<>(patch);
        rest.remove("exerciseId");
        return new SyncOperation(
            operation.idempotencyKey(),
            operation.entity(),
            operation.id(),
            operation.baseVersion(),
            operation.op(),
            rest,
            operation.fieldClock(),
            operation.clientTs()
        );
    }

    static GymprintException invalid() {
        return new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.VALIDATION, "error.validation");
    }
}
