package app.gymprint.ai.domain;

import app.gymprint.exercise.domain.WireValue;
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

/** Speichert {@link ChatMessageStatus} als {@link WireValue#wire()}. */
@Converter
public class ChatMessageStatusConverter implements AttributeConverter<ChatMessageStatus, String> {

    @Override
    public String convertToDatabaseColumn(ChatMessageStatus value) {
        return value == null ? null : value.wire();
    }

    @Override
    public ChatMessageStatus convertToEntityAttribute(String value) {
        return value == null ? null : WireValue.parse(ChatMessageStatus.class, value);
    }
}
