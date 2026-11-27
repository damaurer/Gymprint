package app.gymprint.nutrition.service;

import app.gymprint.exercise.domain.WireValue;
import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import org.springframework.http.HttpStatus;

/** Prüfung der Werte aus der Warteschlange (#93); ungültige Werte ergeben 400 {@code error.validation}. */
final class NutritionValues {

    static final int MAX_NAME = 80;
    static final int MAX_KCAL = 10_000;
    static final BigDecimal MAX_GRAMS = new BigDecimal("1000");
    static final int MAX_WATER_DELTA = 10_000;
    private static final LocalDate EARLIEST = LocalDate.of(2000, 1, 1);
    private static final LocalDate LATEST = LocalDate.of(2100, 12, 31);

    private NutritionValues() {}

    static GymprintException invalid() {
        return new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.VALIDATION, "error.validation");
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

    static int integer(Object value, int min, int max) {
        if (value instanceof Number number) {
            double d = number.doubleValue();
            if (d == Math.rint(d) && d >= min && d <= max) {
                return (int) d;
            }
        }
        throw invalid();
    }

    /** Gramm mit einer Nachkommastelle; leer heißt „nicht angegeben“. */
    static BigDecimal grams(Object value) {
        if (value == null) {
            return null;
        }
        if (value instanceof Number number) {
            BigDecimal grams = new BigDecimal(number.toString()).setScale(1, RoundingMode.HALF_UP);
            if (grams.signum() >= 0 && grams.compareTo(MAX_GRAMS) <= 0) {
                return grams;
            }
        }
        throw invalid();
    }

    static String name(Object value) {
        if (value instanceof String text) {
            String name = text.strip();
            if (!name.isEmpty() && name.length() <= MAX_NAME && name.chars().noneMatch(Character::isISOControl)) {
                return name;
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

    static boolean bool(Object value) {
        if (value instanceof Boolean flag) {
            return flag;
        }
        throw invalid();
    }

    static <E extends Enum<E> & WireValue> E wire(Class<E> type, Object value) {
        if (value instanceof String text) {
            try {
                return WireValue.parse(type, text);
            } catch (IllegalArgumentException e) {
                throw invalid();
            }
        }
        throw invalid();
    }
}
