package app.gymprint.exercise.domain;

import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

/** Speichert normierte Werte als {@link WireValue#wire()}, also genau so wie in API und Datendatei. */
public final class WireValueConverters {

    private WireValueConverters() {}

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
    public static class CategoryConverter extends Base<Category> {

        public CategoryConverter() {
            super(Category.class);
        }
    }

    @Converter
    public static class MovementPatternConverter extends Base<MovementPattern> {

        public MovementPatternConverter() {
            super(MovementPattern.class);
        }
    }

    @Converter
    public static class EquipmentConverter extends Base<Equipment> {

        public EquipmentConverter() {
            super(Equipment.class);
        }
    }

    @Converter
    public static class MuscleGroupConverter extends Base<MuscleGroup> {

        public MuscleGroupConverter() {
            super(MuscleGroup.class);
        }
    }

    @Converter
    public static class DifficultyConverter extends Base<Difficulty> {

        public DifficultyConverter() {
            super(Difficulty.class);
        }
    }

    @Converter
    public static class TrackingTypeConverter extends Base<TrackingType> {

        public TrackingTypeConverter() {
            super(TrackingType.class);
        }
    }

    @Converter
    public static class OriginConverter extends Base<ExerciseOrigin> {

        public OriginConverter() {
            super(ExerciseOrigin.class);
        }
    }

    @Converter
    public static class VisibilityConverter extends Base<ExerciseVisibility> {

        public VisibilityConverter() {
            super(ExerciseVisibility.class);
        }
    }

    @Converter
    public static class ReviewStatusConverter extends Base<ReviewStatus> {

        public ReviewStatusConverter() {
            super(ReviewStatus.class);
        }
    }

    @Converter
    public static class DescriptionOriginConverter extends Base<DescriptionOrigin> {

        public DescriptionOriginConverter() {
            super(DescriptionOrigin.class);
        }
    }

    @Converter
    public static class DescriptionGapConverter extends Base<DescriptionGap> {

        public DescriptionGapConverter() {
            super(DescriptionGap.class);
        }
    }
}
