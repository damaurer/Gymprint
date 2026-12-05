package app.gymprint.nutrition.domain;

import app.gymprint.exercise.domain.WireValue;
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

/** Speichert die Mahlzeit als {@link WireValue#wire()}, genau so wie im Sync-Protokoll. */
@Converter
public class MealTypeConverter implements AttributeConverter<MealType, String> {

    @Override
    public String convertToDatabaseColumn(MealType value) {
        return value == null ? null : value.wire();
    }

    @Override
    public MealType convertToEntityAttribute(String value) {
        return value == null ? null : WireValue.parse(MealType.class, value);
    }
}
