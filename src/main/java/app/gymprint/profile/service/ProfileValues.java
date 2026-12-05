package app.gymprint.profile.service;

import app.gymprint.exercise.domain.WireValue;
import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.UUID;
import java.util.stream.Collectors;
import org.springframework.http.HttpStatus;

/** Prüfen und Abbilden der Profilwerte (#105); ungültige Werte ergeben {@code error.validation}. */
final class ProfileValues {

    static final int MAX_NOTE = 500;
    static final int MAX_LIMITATION_NOTE = 500;
    static final BigDecimal MIN_WEIGHT = new BigDecimal("20");
    static final BigDecimal MAX_WEIGHT = new BigDecimal("400");
    static final BigDecimal MAX_BODY_FAT = new BigDecimal("75");
    static final BigDecimal MAX_KNOWN_MAX = new BigDecimal("600");
    /** Grundübungen für bekannte Bestwerte (FA-FIT-06), Slug-IDs der Bibliothek; gleich mit {@code BASE_LIFTS} im Client. */
    static final List<String> BASE_LIFTS = List.of("ex-squat", "ex-bench-press", "ex-deadlift", "ex-barbell-shoulder-press");
    private static final LocalDate EARLIEST = LocalDate.of(2000, 1, 1);
    private static final LocalDate LATEST = LocalDate.of(2100, 12, 31);

    private ProfileValues() {}

    static GymprintException invalid() {
        return new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.VALIDATION, "error.validation");
    }

    /** Ganzzahl im Bereich; {@code null} bleibt „keine Angabe“. */
    static Integer optionalInteger(Object value, int min, int max) {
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

    /** Normierter Wert; {@code null} bleibt „keine Angabe“. */
    static <E extends Enum<E> & WireValue> String optionalWire(Class<E> type, Object value) {
        if (value == null) {
            return null;
        }
        return wire(type, value);
    }

    static <E extends Enum<E> & WireValue> String wire(Class<E> type, Object value) {
        if (value instanceof String text) {
            for (E constant : type.getEnumConstants()) {
                if (constant.wire().equals(text)) {
                    return text;
                }
            }
        }
        throw invalid();
    }

    /** Liste normierter Werte ohne Dubletten, als Text durch Komma getrennt (leer = {@code null}). */
    static <E extends Enum<E> & WireValue> String wireList(Class<E> type, Object value) {
        if (value == null) {
            return null;
        }
        if (!(value instanceof Collection<?> list) || list.size() > type.getEnumConstants().length) {
            throw invalid();
        }
        Set<String> values = new LinkedHashSet<>();
        for (Object item : list) {
            values.add(wire(type, item));
        }
        // Reihenfolge der Konstanten, damit gleiche Auswahl gleichen Text ergibt
        String joined = Arrays.stream(type.getEnumConstants()).map(WireValue::wire).filter(values::contains).collect(Collectors.joining(","));
        return joined.isEmpty() ? null : joined;
    }

    static List<String> split(String stored) {
        if (stored == null || stored.isBlank()) {
            return List.of();
        }
        return List.of(stored.split(","));
    }

    /** Freitext ohne Steuerzeichen außer Zeilenumbruch; leer = {@code null}. */
    static String optionalText(Object value, int max) {
        if (value == null) {
            return null;
        }
        if (value instanceof String text) {
            String stripped = text.strip();
            if (stripped.isEmpty()) {
                return null;
            }
            if (stripped.length() <= max && stripped.chars().noneMatch(c -> Character.isISOControl(c) && c != '\n')) {
                return stripped;
            }
        }
        throw invalid();
    }

    static String requiredText(Object value, int max) {
        String text = optionalText(value, max);
        if (text == null) {
            throw invalid();
        }
        return text;
    }

    static boolean bool(Object value) {
        if (value instanceof Boolean flag) {
            return flag;
        }
        throw invalid();
    }

    static LocalDate date(Object value) {
        if (value instanceof String text) {
            try {
                LocalDate date = LocalDate.parse(text);
                if (!date.isBefore(EARLIEST) && !date.isAfter(LATEST)) {
                    return date;
                }
            } catch (DateTimeParseException e) {
                throw invalid();
            }
        }
        throw invalid();
    }

    static UUID uuid(Object value) {
        if (value instanceof String text) {
            try {
                return UUID.fromString(text);
            } catch (IllegalArgumentException e) {
                throw invalid();
            }
        }
        throw invalid();
    }

    /** Dezimalzahl mit einer Nachkommastelle im Bereich; {@code null} bleibt „keine Angabe“. */
    static BigDecimal optionalDecimal(Object value, BigDecimal min, BigDecimal max) {
        if (value == null) {
            return null;
        }
        if (value instanceof Number number) {
            BigDecimal decimal = new BigDecimal(number.toString()).setScale(1, RoundingMode.HALF_UP);
            if (decimal.compareTo(min) >= 0 && decimal.compareTo(max) <= 0) {
                return decimal;
            }
        }
        throw invalid();
    }

    static Double number(BigDecimal value) {
        return value == null ? null : value.doubleValue();
    }

    /** Bekannte Bestwerte: Objekt Slug → kg, nur Grundübungen; gespeichert als {@code slug=kg} je Zeile. */
    static String knownMaxes(Object value) {
        if (value == null) {
            return null;
        }
        if (!(value instanceof Map<?, ?> map)) {
            throw invalid();
        }
        Map<String, BigDecimal> maxes = new TreeMap<>();
        for (Map.Entry<?, ?> entry : map.entrySet()) {
            if (!(entry.getKey() instanceof String slug) || !BASE_LIFTS.contains(slug)) {
                throw invalid();
            }
            BigDecimal kg = optionalDecimal(entry.getValue(), BigDecimal.ONE, MAX_KNOWN_MAX);
            if (kg != null) {
                maxes.put(slug, kg);
            }
        }
        return maxes.isEmpty() ? null : maxes.entrySet().stream().map(e -> e.getKey() + "=" + e.getValue().toPlainString()).collect(Collectors.joining("\n"));
    }

    static Map<String, Double> knownMaxes(String stored) {
        Map<String, Double> maxes = new LinkedHashMap<>();
        if (stored != null) {
            stored.lines().filter(line -> line.contains("=")).forEach(line -> maxes.put(line.substring(0, line.indexOf('=')), Double.valueOf(line.substring(line.indexOf('=') + 1))));
        }
        return maxes;
    }

    static List<Object> list(String stored) {
        return new ArrayList<>(split(stored));
    }
}
