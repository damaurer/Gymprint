package app.gymprint.settings.service;

import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.UUID;

/**
 * Abgeleitete IDs der Übungs- und Geräteeinstellungen (#71, ADR 0044): UUID Version 8 aus den ersten 16 Bytes von
 * SHA-256 über Person, Übung (und Gym). So legen zwei Geräte, die offline dieselbe Übung einstellen, denselben
 * Datensatz an, und „neuester gewinnt“ führt sie je Feld zusammen. Gleich mit {@code exerciseSettingId} und
 * {@code equipmentSettingId} im Client ({@code core/exercises/exercise-settings.ts}).
 */
public final class ExerciseSettingIds {

    private ExerciseSettingIds() {}

    public static UUID exerciseSetting(UUID ownerId, UUID exerciseId) {
        return derive("gymprint/exercise-setting/" + ownerId + "/" + exerciseId);
    }

    /** {@code gymId} leer heißt „ohne Gym“. */
    public static UUID equipmentSetting(UUID ownerId, UUID exerciseId, UUID gymId) {
        return derive("gymprint/equipment-setting/" + ownerId + "/" + exerciseId + "/" + (gymId == null ? "none" : gymId));
    }

    static UUID derive(String name) {
        byte[] hash;
        try {
            hash = MessageDigest.getInstance("SHA-256").digest(name.getBytes(StandardCharsets.UTF_8));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
        // Version 8 (frei definiert) und Variante nach RFC 9562
        hash[6] = (byte) ((hash[6] & 0x0f) | 0x80);
        hash[8] = (byte) ((hash[8] & 0x3f) | 0x80);
        ByteBuffer buffer = ByteBuffer.wrap(hash, 0, 16);
        return new UUID(buffer.getLong(), buffer.getLong());
    }
}
