package app.gymprint.profile.service;

import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.LocalDate;
import java.util.UUID;

/**
 * Abgeleitete IDs im Fitnessprofil (#105, wie ADR 0044): UUID Version 8 aus den ersten 16 Bytes von SHA-256. Zwei
 * Geräte, die offline am selben Tag ein Gewicht oder dieselbe Übung als Vorliebe eintragen, legen so denselben Datensatz
 * an. Gleich mit {@code bodyMeasurementId} und {@code exercisePreferenceId} im Client ({@code core/profile/profile.ts}).
 */
public final class ProfileIds {

    private ProfileIds() {}

    public static UUID bodyMeasurement(UUID ownerId, LocalDate date) {
        return derive("gymprint/body-measurement/" + ownerId + "/" + date);
    }

    public static UUID exercisePreference(UUID ownerId, UUID exerciseId) {
        return derive("gymprint/exercise-preference/" + ownerId + "/" + exerciseId);
    }

    private static UUID derive(String name) {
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
