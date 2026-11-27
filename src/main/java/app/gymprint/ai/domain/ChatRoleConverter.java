package app.gymprint.ai.domain;

import app.gymprint.exercise.domain.WireValue;
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

/** Speichert {@link ChatRole} als {@link WireValue#wire()}. */
@Converter
public class ChatRoleConverter implements AttributeConverter<ChatRole, String> {

    @Override
    public String convertToDatabaseColumn(ChatRole value) {
        return value == null ? null : value.wire();
    }

    @Override
    public ChatRole convertToEntityAttribute(String value) {
        return value == null ? null : WireValue.parse(ChatRole.class, value);
    }
}
