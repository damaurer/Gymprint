package app.gymprint.nutrition.service;

import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.LocalDate;
import java.util.UUID;

/**
 * Abgeleitete IDs der Ernährungstage (#93, ADR 0066): UUID Version 8 aus den ersten 16 Bytes von SHA-256 über Person und
 * Datum, wie die Übungseinstellungen (ADR 0044). Zwei Geräte, die offline am selben Tag Wasser eintragen, legen so
 * denselben Tag an. Gleich mit {@code nutritionDayId} im Client ({@code core/nutrition/nutrition.ts}).
 */
public final class NutritionIds {

    private NutritionIds() {}

    public static UUID day(UUID ownerId, LocalDate date) {
        byte[] hash;
        try {
            hash = MessageDigest.getInstance("SHA-256").digest(("gymprint/nutrition-day/" + ownerId + "/" + date).getBytes(StandardCharsets.UTF_8));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
        hash[6] = (byte) ((hash[6] & 0x0f) | 0x80);
        hash[8] = (byte) ((hash[8] & 0x3f) | 0x80);
        ByteBuffer buffer = ByteBuffer.wrap(hash, 0, 16);
        return new UUID(buffer.getLong(), buffer.getLong());
    }
}
