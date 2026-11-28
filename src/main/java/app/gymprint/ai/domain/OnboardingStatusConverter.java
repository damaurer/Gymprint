package app.gymprint.ai.domain;

import app.gymprint.exercise.domain.WireValue;
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

/** Speichert {@link OnboardingStatus} als {@link WireValue#wire()}. */
@Converter
public class OnboardingStatusConverter implements AttributeConverter<OnboardingStatus, String> {

    @Override
    public String convertToDatabaseColumn(OnboardingStatus value) {
        return value == null ? null : value.wire();
    }

    @Override
    public OnboardingStatus convertToEntityAttribute(String value) {
        return value == null ? null : WireValue.parse(OnboardingStatus.class, value);
    }
}
