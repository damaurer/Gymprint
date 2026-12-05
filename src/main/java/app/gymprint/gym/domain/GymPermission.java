package app.gymprint.gym.domain;

import java.util.Locale;

/**
 * Berechtigung beim Teilen eines Homegyms (#89, FA-GYM-18b): nur ansehen (Standard; „Defekt“ melden geht immer) oder
 * mitpflegen. In API und Datenbank klein.
 */
public enum GymPermission {
    VIEW,
    EDIT;

    public String wire() {
        return name().toLowerCase(Locale.ROOT);
    }

    /** Konstante zum Wert oder {@link IllegalArgumentException}. */
    public static GymPermission parse(String value) {
        for (GymPermission permission : values()) {
            if (permission.wire().equals(value)) {
                return permission;
            }
        }
        throw new IllegalArgumentException(String.valueOf(value));
    }

    @jakarta.persistence.Converter
    public static class PermissionConverter implements jakarta.persistence.AttributeConverter<GymPermission, String> {

        @Override
        public String convertToDatabaseColumn(GymPermission value) {
            return value == null ? null : value.wire();
        }

        @Override
        public GymPermission convertToEntityAttribute(String value) {
            return value == null ? null : GymPermission.valueOf(value.toUpperCase(Locale.ROOT));
        }
    }
}
