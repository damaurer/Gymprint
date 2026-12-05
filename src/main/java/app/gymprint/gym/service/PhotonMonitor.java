package app.gymprint.gym.service;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.concurrent.atomic.AtomicReference;
import org.springframework.boot.health.contributor.Health;
import org.springframework.boot.health.contributor.HealthIndicator;
import org.springframework.boot.health.contributor.Status;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

/**
 * Überwachung von Photon (#81, docs/03 B6): Gesundheitskomponente {@code photon} und Metriken für Erreichbarkeit,
 * Antwortzeit ({@code gymprint.geo.requests}, Art {@code status}) und Alter des Index. Die Alarme (nicht erreichbar,
 * Antwortzeit über 1 s, Index älter als 60 Tage) schließt #124 an.
 *
 * <p>Ein Ausfall von Photon darf Gymprint nicht abschalten: Die Komponente gehört nicht zur Readiness, und statt
 * {@code DOWN} meldet sie {@link #DEGRADED}. Diesen Zustand lässt die Gesamtbewertung von Spring Boot außen vor, der
 * Gesamtzustand bleibt also {@code UP}; die Betriebsansicht zeigt den Ausfall an der Komponente.
 */
@Component("photon")
public class PhotonMonitor implements HealthIndicator {

    /** Eingeschränkt: Gymprint läuft, die Geokodierung nicht. */
    public static final Status DEGRADED = new Status("DEGRADED", "Photon nicht erreichbar; Adressen nur von Hand");

    record Probe(boolean reachable, Instant importDate, String version, long millis, String reason) {}

    private final GeocodingService geocoding;
    private final Clock clock;
    private final AtomicReference<Probe> last = new AtomicReference<>();

    public PhotonMonitor(GeocodingService geocoding, Clock clock, MeterRegistry meters) {
        this.geocoding = geocoding;
        this.clock = clock;
        Gauge.builder("gymprint.geo.available", this, monitor -> {
                Probe probe = monitor.last.get();
                return probe != null && probe.reachable() ? 1 : 0;
            })
            .description("Photon erreichbar (1) oder nicht (0)")
            .register(meters);
        Gauge.builder("gymprint.geo.index.age", this, PhotonMonitor::indexAgeSeconds)
            .description("Alter des Photon-Index in Sekunden")
            .baseUnit("seconds")
            .register(meters);
    }

    /**
     * Fragt Photon regelmäßig ab, damit Metriken und Alarme auch ohne Aufruf der Gesundheit stimmen. Ohne
     * {@code @SchedulerLock}: Jede Instanz misst ihre eigene Verbindung.
     */
    @Scheduled(cron = "${gymprint.geo.status-cron}", zone = "UTC")
    void scheduledProbe() {
        if (geocoding.enabled()) {
            probe();
        }
    }

    @Override
    public Health health() {
        if (!geocoding.enabled()) {
            return Health.unknown().withDetail("configured", false).build();
        }
        Probe probe = probe();
        if (!probe.reachable()) {
            return Health.status(DEGRADED).withDetail("reason", probe.reason()).build();
        }
        Health.Builder health = Health.up().withDetail("responseMillis", probe.millis());
        if (probe.version() != null) {
            health.withDetail("version", probe.version());
        }
        if (probe.importDate() != null) {
            health.withDetail("importDate", probe.importDate().toString());
            health.withDetail("indexAgeDays", Duration.between(probe.importDate(), clock.instant()).toDays());
        }
        return health.build();
    }

    Probe probe() {
        long start = System.nanoTime();
        Probe probe;
        try {
            PhotonClient.Status status = geocoding.status();
            probe = new Probe(true, status.importDate(), status.version(), (System.nanoTime() - start) / 1_000_000, null);
        } catch (GeoUnavailableException e) {
            probe = new Probe(false, null, null, (System.nanoTime() - start) / 1_000_000, e.reason());
        }
        last.set(probe);
        return probe;
    }

    private double indexAgeSeconds() {
        Probe probe = last.get();
        if (probe == null || probe.importDate() == null) {
            return Double.NaN;
        }
        return Duration.between(probe.importDate(), clock.instant()).toSeconds();
    }
}
