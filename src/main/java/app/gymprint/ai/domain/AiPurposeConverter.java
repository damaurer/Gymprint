package app.gymprint.ai.domain;

import app.gymprint.exercise.domain.WireValue;
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

/** Speichert den Zweck als {@link WireValue#wire()} ({@code chat}, {@code voice}). */
@Converter
public class AiPurposeConverter implements AttributeConverter<AiPurpose, String> {

    @Override
    public String convertToDatabaseColumn(AiPurpose value) {
        return value == null ? null : value.wire();
    }

    @Override
    public AiPurpose convertToEntityAttribute(String value) {
        return value == null ? null : WireValue.parse(AiPurpose.class, value);
    }
}
