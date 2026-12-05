package app.gymprint.gym.domain;

import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;
import java.util.Locale;

/** Speichert {@link GymKind}, {@link GymStatus} und {@link CoordinatesSource} klein, so wie in der API. */
public final class GymConverters {

    private GymConverters() {}

    @Converter
    public static class KindConverter implements AttributeConverter<GymKind, String> {

        @Override
        public String convertToDatabaseColumn(GymKind value) {
            return value == null ? null : value.wire();
        }

        @Override
        public GymKind convertToEntityAttribute(String value) {
            return value == null ? null : GymKind.valueOf(value.toUpperCase(Locale.ROOT));
        }
    }

    @Converter
    public static class StatusConverter implements AttributeConverter<GymStatus, String> {

        @Override
        public String convertToDatabaseColumn(GymStatus value) {
            return value == null ? null : value.wire();
        }

        @Override
        public GymStatus convertToEntityAttribute(String value) {
            return value == null ? null : GymStatus.valueOf(value.toUpperCase(Locale.ROOT));
        }
    }

    @Converter
    public static class CoordinatesSourceConverter implements AttributeConverter<CoordinatesSource, String> {

        @Override
        public String convertToDatabaseColumn(CoordinatesSource value) {
            return value == null ? null : value.wire();
        }

        @Override
        public CoordinatesSource convertToEntityAttribute(String value) {
            return value == null ? null : CoordinatesSource.valueOf(value.toUpperCase(Locale.ROOT));
        }
    }
}
