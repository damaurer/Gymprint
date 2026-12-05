package app.gymprint.exercise.domain;

import java.util.Locale;

/**
 * Normierter Wert, wie er in Datenbank, API und Datendatei steht: der Name der Konstante klein, z. B.
 * {@code REPS_WEIGHT} → {@code reps_weight} (docs/01 §5). Die Anzeige übersetzt der Client.
 */
public interface WireValue {
    String name();

    default String wire() {
        return name().toLowerCase(Locale.ROOT);
    }

    /** Konstante zum Wert oder {@link IllegalArgumentException}. */
    static <E extends Enum<E> & WireValue> E parse(Class<E> type, String value) {
        if (value != null) {
            for (E constant : type.getEnumConstants()) {
                if (constant.wire().equals(value)) {
                    return constant;
                }
            }
        }
        throw new IllegalArgumentException("unknown " + type.getSimpleName() + ": " + value);
    }
}
