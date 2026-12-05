package app.gymprint.gym.service;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.Locale;
import org.springframework.stereotype.Component;

/**
 * Anonyme Zähler zur Bestimmung des aktuellen Gyms (#86, FR-21, ADR 0059): Der Client meldet nur, wie die Bestimmung
 * ausging, nie Standort, Gym oder Person. Zähler {@code gymprint.gym.detection} mit {@code outcome} und {@code via}.
 */
@Component
public class GymDetectionMetrics {

    /** Ausgang der Bestimmung. */
    public enum Outcome {
        /** Festes Gym oder Standort des Anbieters ohne Rückfrage gesetzt. */
        KNOWN,
        /** Ein anderes Gym eindeutig erkannt (Hinweis mit „Ändern“). */
        OTHER,
        /** Mehrere Gyms oder ungenaue Ortung: Auswahl angeboten. */
        CHOICE,
        /** Kein Gym in der Nähe: „Gym hier anlegen“ angeboten. */
        NONE,
        /** Kein Standort innerhalb der Wartezeit. */
        TIMEOUT,
        /** Browserfreigabe abgelehnt. */
        DENIED,
        /** Standort nicht verfügbar. */
        UNAVAILABLE,
    }

    /** Wo abgeglichen wurde: lokal gegen die gespiegelten Gyms oder über den Server (E-22). */
    public enum Via {
        LOCAL,
        SERVER,
        NONE,
    }

    private final MeterRegistry meters;

    GymDetectionMetrics(MeterRegistry meters) {
        this.meters = meters;
    }

    public void record(Outcome outcome, Via via) {
        Counter.builder("gymprint.gym.detection")
            .description("Ausgang der Bestimmung des aktuellen Gyms (ohne Personenbezug)")
            .tag("outcome", outcome.name().toLowerCase(Locale.ROOT))
            .tag("via", via.name().toLowerCase(Locale.ROOT))
            .register(meters)
            .increment();
    }
}
