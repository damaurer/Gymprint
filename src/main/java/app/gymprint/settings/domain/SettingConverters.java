package app.gymprint.settings.domain;

import app.gymprint.exercise.domain.WireValue;
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

/** Speichert normierte Werte der Einstellungen als {@link WireValue#wire()}, genau so wie im Sync-Protokoll. */
public final class SettingConverters {

    private SettingConverters() {}

    @Converter
    public static class SettingSourceConverter implements AttributeConverter<SettingSource, String> {

        @Override
        public String convertToDatabaseColumn(SettingSource value) {
            return value == null ? null : value.wire();
        }

        @Override
        public SettingSource convertToEntityAttribute(String value) {
            return value == null ? null : WireValue.parse(SettingSource.class, value);
        }
    }
}
