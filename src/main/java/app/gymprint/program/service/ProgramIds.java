package app.gymprint.program.service;

import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.LocalDate;
import java.util.UUID;

/**
 * Abgeleitete IDs im Programm (#106, wie ADR 0044): UUID Version 8 aus den ersten 16 Bytes von SHA-256. Zwei Geräte, die
 * offline denselben Tag in derselben Woche verschieben, legen so denselben Datensatz an. Gleich mit
 * {@code scheduleOverrideId} im Client ({@code core/program/program.ts}).
 */
public final class ProgramIds {

    private ProgramIds() {}

    public static UUID scheduleOverride(UUID ownerId, UUID programDayId, LocalDate weekStart) {
        return derive("gymprint/schedule-override/" + ownerId + "/" + programDayId + "/" + weekStart);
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
