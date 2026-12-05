package app.gymprint.gym.service;

import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.UUID;

/**
 * Abgeleitete IDs der Anpassungen je Gym (#85, ADR 0058): UUID Version 8 aus den ersten 16 Bytes von SHA-256 über Gym,
 * Übung und Gerät. So treffen zwei Geräte, die offline dieselbe Übung im selben Gym ergänzen oder ausschließen,
 * denselben Datensatz; die spätere Änderung gilt. Gleich mit {@code exerciseOverrideId} im Client
 * ({@code core/gyms/exercise-overrides.ts}) und mit dem Verfahren von {@code ExerciseSettingIds}.
 */
public final class ExerciseOverrideIds {

    private ExerciseOverrideIds() {}

    /** {@code equipmentId} leer heißt „im ganzen Gym“. */
    public static UUID of(UUID gymId, UUID exerciseId, UUID equipmentId) {
        String name = "gymprint/gym-exercise-override/" + gymId + "/" + exerciseId + "/" + (equipmentId == null ? "none" : equipmentId);
        byte[] hash;
        try {
            hash = MessageDigest.getInstance("SHA-256").digest(name.getBytes(StandardCharsets.UTF_8));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
        hash[6] = (byte) ((hash[6] & 0x0f) | 0x80);
        hash[8] = (byte) ((hash[8] & 0x3f) | 0x80);
        ByteBuffer buffer = ByteBuffer.wrap(hash, 0, 16);
        return new UUID(buffer.getLong(), buffer.getLong());
    }
}
