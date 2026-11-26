package app.gymprint.plan.domain;

import app.gymprint.exercise.domain.TrackingType;
import app.gymprint.exercise.domain.WireValue;
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

/** Speichert normierte Werte der Pläne als {@link WireValue#wire()}, genau so wie im Sync-Protokoll. */
public final class PlanConverters {

    private PlanConverters() {}

    abstract static class Base<E extends Enum<E> & WireValue> implements AttributeConverter<E, String> {

        private final Class<E> type;

        Base(Class<E> type) {
            this.type = type;
        }

        @Override
        public String convertToDatabaseColumn(E value) {
            return value == null ? null : value.wire();
        }

        @Override
        public E convertToEntityAttribute(String value) {
            return value == null ? null : WireValue.parse(type, value);
        }
    }

    @Converter
    public static class TagConverter extends Base<PlanTag> {

        public TagConverter() {
            super(PlanTag.class);
        }
    }

    @Converter
    public static class OriginConverter extends Base<PlanOrigin> {

        public OriginConverter() {
            super(PlanOrigin.class);
        }
    }

    @Converter
    public static class GroupTypeConverter extends Base<PlanGroupType> {

        public GroupTypeConverter() {
            super(PlanGroupType.class);
        }
    }

    @Converter
    public static class SideConverter extends Base<SetSide> {

        public SideConverter() {
            super(SetSide.class);
        }
    }

    @Converter
    public static class IntensityUnitConverter extends Base<IntensityUnit> {

        public IntensityUnitConverter() {
            super(IntensityUnit.class);
        }
    }

    @Converter
    public static class TrackingTypeConverter extends Base<TrackingType> {

        public TrackingTypeConverter() {
            super(TrackingType.class);
        }
    }
}
