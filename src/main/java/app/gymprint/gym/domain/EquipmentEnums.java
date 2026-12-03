package app.gymprint.gym.domain;

import jakarta.persistence.AttributeConverter;
import java.util.Locale;

/**
 * Normierte Werte der Geräte (#83, docs/02 §3.3), in API und Datenbank klein. Gewichtsart, Status und Herkunft der
 * Gerätedatensätze, Prüfstatus, wirksamer Status eines Gym-Geräts und Art einer Bestätigung.
 */
public final class EquipmentEnums {

    private EquipmentEnums() {}

    /** Gemeinsame Form der Werte: Name klein. */
    public interface Wire {
        String name();

        default String wire() {
            return name().toLowerCase(Locale.ROOT);
        }
    }

    /** Gewichtsart: Scheiben, Steckgewicht, Hantelsatz, Körpergewicht. */
    public enum WeightKind implements Wire {
        PLATES,
        STACK,
        SET,
        BODYWEIGHT,
    }

    /** Status eines Gerätedatensatzes; eingestellte Modelle bleiben wählbar (Ausbaustufe 2). */
    public enum ModelStatus implements Wire {
        CURRENT,
        DISCONTINUED,
    }

    /**
     * Herkunft eines Gerätedatensatzes; im MVP nur {@code member} (E-16, FA-HERST-06), {@code manufacturer} aus der
     * Herstellerabfrage (#133), {@code type} je Gerätetyp für Vorlagen (#135, {@code TypeModels}).
     */
    public enum Origin implements Wire {
        MEMBER,
        MANUFACTURER,
        TYPE,
    }

    /** Prüfstatus eines Gerätedatensatzes; „ungeprüft“ bis zur Freigabe in der Prüfliste (#90). */
    public enum ReviewState implements Wire {
        UNREVIEWED,
        REVIEWED,
        /** Von der Administration verworfen (#90), nur ohne Verwendung; nicht mehr in der Suche. */
        DISCARDED,
        /** In einen anderen Datensatz zusammengeführt (#90, {@code mergedIntoId}). */
        MERGED,
    }

    /** Wirksamer Status eines Geräts im Gym (FA-GYM-03). */
    public enum EquipmentStatus implements Wire {
        AVAILABLE,
        DEFECTIVE,
        REMOVED,
    }

    /** Konstante zum Wert oder {@link IllegalArgumentException}. */
    public static <E extends Enum<E> & Wire> E parse(Class<E> type, String value) {
        for (E constant : type.getEnumConstants()) {
            if (constant.wire().equals(value)) {
                return constant;
            }
        }
        throw new IllegalArgumentException("unknown value");
    }

    abstract static class WireConverter<E extends Enum<E> & Wire> implements AttributeConverter<E, String> {

        private final Class<E> type;

        WireConverter(Class<E> type) {
            this.type = type;
        }

        @Override
        public String convertToDatabaseColumn(E value) {
            return value == null ? null : value.wire();
        }

        @Override
        public E convertToEntityAttribute(String value) {
            return value == null ? null : parse(type, value);
        }
    }

    @jakarta.persistence.Converter
    public static class WeightKindConverter extends WireConverter<WeightKind> {

        public WeightKindConverter() {
            super(WeightKind.class);
        }
    }

    @jakarta.persistence.Converter
    public static class ModelStatusConverter extends WireConverter<ModelStatus> {

        public ModelStatusConverter() {
            super(ModelStatus.class);
        }
    }

    @jakarta.persistence.Converter
    public static class OriginConverter extends WireConverter<Origin> {

        public OriginConverter() {
            super(Origin.class);
        }
    }

    @jakarta.persistence.Converter
    public static class ReviewStateConverter extends WireConverter<ReviewState> {

        public ReviewStateConverter() {
            super(ReviewState.class);
        }
    }

    @jakarta.persistence.Converter
    public static class EquipmentStatusConverter extends WireConverter<EquipmentStatus> {

        public EquipmentStatusConverter() {
            super(EquipmentStatus.class);
        }
    }
}
