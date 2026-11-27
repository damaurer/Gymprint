package app.gymprint.ai.domain;

import app.gymprint.exercise.domain.WireValue;
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

/** Speichert {@link AgentRunStatus} als {@link WireValue#wire()}. */
@Converter
public class AgentRunStatusConverter implements AttributeConverter<AgentRunStatus, String> {

    @Override
    public String convertToDatabaseColumn(AgentRunStatus value) {
        return value == null ? null : value.wire();
    }

    @Override
    public AgentRunStatus convertToEntityAttribute(String value) {
        return value == null ? null : WireValue.parse(AgentRunStatus.class, value);
    }
}
