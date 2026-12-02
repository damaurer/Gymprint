package app.gymprint.retention;

import java.time.Duration;
import java.time.Instant;

/**
 * Eine Aufbewahrungsfrist (#125, docs/03 B8): Daten älter als {@link #period()} werden gelöscht oder, wo nur ein Teil
 * verschwinden darf, geleert. Jede Regel steht in der Tabelle in docs/03 B8 ({@code RetentionPoliciesDocTest}) und hat
 * einen Integrationstest mit fester Uhr. Ausgeführt nur über {@link RetentionJob}.
 *
 * <p>Löschen in Stapeln von {@link RetentionBatches#SIZE} Zeilen je Transaktion über einen Index auf der Zeitspalte,
 * damit ein großer Rückstand keine langen Sperren hält ({@link RetentionBatches#repeat}).
 */
public interface RetentionPolicy {

    /** Name der Regel wie in docs/03 B8, z. B. {@code sync-changes}; Label der Metriken. */
    String name();

    /** Frist aus der Konfiguration; {@link Duration#ZERO}: gleich nach Ablauf (z. B. Kopplungstoken). */
    Duration period();

    /** Wie oft die Regel läuft; die meisten täglich in der Nacht. */
    default Cadence cadence() {
        return Cadence.DAILY;
    }

    /**
     * Entfernt, was vor {@code before} liegt ({@code before} = jetzt minus Frist), und liefert die Zahl der betroffenen
     * Zeilen. Wird außerhalb einer Transaktion aufgerufen; jeder Stapel committet für sich.
     *
     * @param now aktueller Zeitpunkt, für Regeln mit eigenen Teilfristen
     */
    long purge(Instant before, Instant now);

    /** Regel aus Name, Frist und Löschlauf, z. B. als {@code @Bean} eines Moduls. */
    static RetentionPolicy of(String name, Duration period, Cadence cadence, Purge purge) {
        return new RetentionPolicy() {
            @Override
            public String name() {
                return name;
            }

            @Override
            public Duration period() {
                return period;
            }

            @Override
            public Cadence cadence() {
                return cadence;
            }

            @Override
            public long purge(Instant before, Instant now) {
                return purge.purge(before, now);
            }

            @Override
            public String toString() {
                return "RetentionPolicy[" + name + ", " + period + ", " + cadence + "]";
            }
        };
    }

    /** Täglich laufende Regel. */
    static RetentionPolicy daily(String name, Duration period, Purge purge) {
        return of(name, period, Cadence.DAILY, purge);
    }

    /** Löschlauf einer Regel. */
    @FunctionalInterface
    interface Purge {
        long purge(Instant before, Instant now);
    }

    /** Lauf der Regel. */
    enum Cadence {
        /** Nächtlich ({@code gymprint.retention.daily-cron}). */
        DAILY,
        /** Stündlich ({@code gymprint.retention.hourly-cron}), z. B. Kopplungstoken nach Ablauf. */
        HOURLY,
    }
}
