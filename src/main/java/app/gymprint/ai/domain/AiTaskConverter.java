package app.gymprint.ai.domain;

import app.gymprint.exercise.domain.WireValue;
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

/** Speichert {@link AiTask} als {@link WireValue#wire()}. */
@Converter
public class AiTaskConverter implements AttributeConverter<AiTask, String> {

    @Override
    public String convertToDatabaseColumn(AiTask value) {
        return value == null ? null : value.wire();
    }

    @Override
    public AiTask convertToEntityAttribute(String value) {
        return value == null ? null : WireValue.parse(AiTask.class, value);
    }
}
