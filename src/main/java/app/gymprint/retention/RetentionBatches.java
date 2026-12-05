package app.gymprint.retention;

import java.util.function.IntUnaryOperator;

/** Löschen in Stapeln (#125): je Stapel eine eigene Transaktion, bis ein Stapel nicht mehr voll ist. */
public final class RetentionBatches {

    /** Zeilen je Stapel und Transaktion. */
    public static final int SIZE = 1_000;

    private RetentionBatches() {}

    /**
     * Ruft {@code batch} mit der Stapelgröße auf, bis er weniger als einen vollen Stapel meldet. Der Stapel löscht z. B.
     * mit {@code delete from t where ctid = any(array(select ctid from t where created_at < ? limit ?))}.
     */
    public static long repeat(IntUnaryOperator batch) {
        long total = 0;
        int affected;
        do {
            affected = batch.applyAsInt(SIZE);
            total += affected;
        } while (affected >= SIZE);
        return total;
    }
}
