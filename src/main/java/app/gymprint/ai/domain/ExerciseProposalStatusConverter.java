package app.gymprint.ai.domain;

import app.gymprint.exercise.domain.WireValue;
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

/** Speichert {@link ExerciseProposalStatus} als {@link WireValue#wire()}. */
@Converter
public class ExerciseProposalStatusConverter implements AttributeConverter<ExerciseProposalStatus, String> {

    @Override
    public String convertToDatabaseColumn(ExerciseProposalStatus value) {
        return value == null ? null : value.wire();
    }

    @Override
    public ExerciseProposalStatus convertToEntityAttribute(String value) {
        return value == null ? null : WireValue.parse(ExerciseProposalStatus.class, value);
    }
}
