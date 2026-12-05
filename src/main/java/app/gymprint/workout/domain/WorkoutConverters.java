package app.gymprint.workout.domain;

import app.gymprint.exercise.domain.WireValue;
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

/** Speichert normierte Werte des Trainings als {@link WireValue#wire()}, genau so wie im Sync-Protokoll. */
public final class WorkoutConverters {

    private WorkoutConverters() {}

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
    public static class SetTypeConverter extends Base<SetType> {

        public SetTypeConverter() {
            super(SetType.class);
        }
    }

    @Converter
    public static class InputMethodConverter extends Base<InputMethod> {

        public InputMethodConverter() {
            super(InputMethod.class);
        }
    }

    @Converter
    public static class GymSourceConverter extends Base<GymSource> {

        public GymSourceConverter() {
            super(GymSource.class);
        }
    }

    @Converter
    public static class SessionOriginConverter extends Base<SessionOrigin> {

        public SessionOriginConverter() {
            super(SessionOrigin.class);
        }
    }

    @Converter
    public static class ExerciseStatusConverter extends Base<ExerciseStatus> {

        public ExerciseStatusConverter() {
            super(ExerciseStatus.class);
        }
    }

    @Converter
    public static class SkipReasonConverter extends Base<SkipReason> {

        public SkipReasonConverter() {
            super(SkipReason.class);
        }
    }
}
