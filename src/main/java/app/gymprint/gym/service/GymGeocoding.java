package app.gymprint.gym.service;

import app.gymprint.gym.domain.Gym;
import app.gymprint.gym.domain.GymStatus;
import app.gymprint.gym.repository.GymRepository;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import net.javacrumbs.shedlock.spring.annotation.SchedulerLock;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.DisposableBean;
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.data.domain.Limit;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;
import org.springframework.transaction.support.TransactionTemplate;

/**
 * Fehlende Koordinaten aus der Adresse nachtragen (#81, ADR 0054). Ein Gym, das ohne Koordinaten, aber mit Adresse
 * angelegt wird (typisch offline über die Warteschlange), bekommt sofort nach dem Commit einen Versuch; misslingt er
 * (Photon nicht erreichbar oder kein eindeutiger Treffer), versucht es der Hintergrundjob mit wachsendem Abstand
 * erneut, höchstens {@code backfill-max-attempts} Mal. Ist Photon nicht erreichbar, zählt das nicht als Versuch. Treffer werden als „aus Adresse ermittelt“ gekennzeichnet und
 * als Änderung im Bereich des Gyms gemeldet, damit die Geräte sie beim nächsten Abgleich bekommen.
 *
 * <p>Die Anfrage an Photon läuft außerhalb jeder Transaktion; danach wird das Gym neu gelesen und nur geändert, wenn
 * es noch keine Koordinaten hat und die Adresse gleich geblieben ist. Das ist eine Änderung des Systems, keine der
 * Person: Sie zählt nicht für das Tageslimit ({@link GymWriteGuard}). Protokolliert werden nur Zahlen.
 */
@Component
public class GymGeocoding implements DisposableBean {

    private static final Logger LOG = LoggerFactory.getLogger(GymGeocoding.class);

    private final GymRepository gyms;
    private final GeocodingService geocoding;
    private final GeoProperties properties;
    private final SyncChangeRecorder changes;
    private final Clock clock;
    private final TransactionTemplate transaction;
    private final ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor();

    public GymGeocoding(
        GymRepository gyms,
        GeocodingService geocoding,
        GeoProperties properties,
        SyncChangeRecorder changes,
        Clock clock,
        PlatformTransactionManager transactions
    ) {
        this.gyms = gyms;
        this.geocoding = geocoding;
        this.properties = properties;
        this.changes = changes;
        this.clock = clock;
        this.transaction = new TransactionTemplate(transactions);
    }

    /** Ergebnis eines Versuchs. */
    public enum Outcome {
        FOUND,
        FAILED,
        SKIPPED,
    }

    /** Nach dem Commit der laufenden Transaktion einen ersten Versuch für das Gym starten (im Hintergrund). */
    void requestAfterCommit(UUID gymId) {
        if (!geocoding.enabled() || !TransactionSynchronizationManager.isSynchronizationActive()) {
            return;
        }
        TransactionSynchronizationManager.registerSynchronization(
            new TransactionSynchronization() {
                @Override
                public void afterCommit() {
                    executor.execute(() -> attemptQuietly(gymId));
                }
            }
        );
    }

    @Scheduled(cron = "${gymprint.geo.backfill-cron}", zone = "UTC")
    @SchedulerLock(name = "gym-geocoding", lockAtMostFor = "PT30M", lockAtLeastFor = "PT10S")
    void backfillDue() {
        if (!geocoding.enabled()) {
            return;
        }
        int found = 0;
        List<UUID> due = gyms.findIdsDueForGeocoding(clock.instant(), Limit.of(properties.backfillBatchSize()));
        for (UUID id : due) {
            if (attemptQuietly(id) == Outcome.FOUND) {
                found++;
            }
        }
        if (!due.isEmpty()) {
            LOG.info("Koordinaten für {} von {} Gym(s) aus der Adresse ermittelt", found, due.size());
        }
    }

    /** Ein Versuch für ein Gym; unerwartete Fehler gelten als übersprungen, der Job versucht es beim nächsten Lauf. */
    Outcome attemptQuietly(UUID gymId) {
        try {
            return attempt(gymId);
        } catch (RuntimeException e) {
            LOG.warn("Nachtragen der Koordinaten übersprungen ({})", e.getClass().getSimpleName());
            return Outcome.SKIPPED;
        }
    }

    /** Ein Versuch für ein Gym, unabhängig davon, ob er schon fällig ist. */
    public Outcome attempt(UUID gymId) {
        Optional<Gym> loaded = transaction.execute(status -> gyms.findById(gymId));
        if (loaded == null || loaded.isEmpty()) {
            return Outcome.SKIPPED;
        }
        Gym before = loaded.get();
        if (!needsCoordinates(before)) {
            // Fällig, aber nichts zu tun (ohne Adresse oder zusammengeführt): aus der Warteliste nehmen, sonst
            // belegte es bei jedem Lauf wieder einen Platz im Stapel und verdrängte die übrigen
            if (before.getGeocodeDueAt() != null) {
                cancel(gymId);
            }
            return Outcome.SKIPPED;
        }
        Optional<GeoAddress> hit;
        try {
            hit = geocoding.geocode(before.getAddress(), before.getPostalCode(), before.getCity(), before.getCountry());
        } catch (GeoUnavailableException e) {
            // Photon nicht erreichbar: kein Versuch verbraucht, sonst blieben Gyms nach einem längeren Ausfall für
            // immer ohne Koordinaten; der Job fragt nach dem ersten Abstand wieder
            hit = null;
        }
        Optional<GeoAddress> result = hit;
        try {
            return write(gymId, before, result);
        } catch (OptimisticLockingFailureException e) {
            // Gleichzeitig geändert (z. B. zweiter Versuch oder neue Angaben): der neue Stand gilt
            return Outcome.SKIPPED;
        }
    }

    private void cancel(UUID gymId) {
        try {
            transaction.executeWithoutResult(status ->
                gyms
                    .findById(gymId)
                    .filter(gym -> !needsCoordinates(gym) && gym.getGeocodeDueAt() != null)
                    .ifPresent(gym -> {
                        gym.geocodingCancelled();
                        gyms.saveAndFlush(gym);
                    })
            );
        } catch (OptimisticLockingFailureException e) {
            // Gleichzeitig geändert: der neue Stand gilt
        }
    }

    /** {@code result} leer = kein passender Treffer, {@code null} = Photon nicht erreichbar. */
    private Outcome write(UUID gymId, Gym before, Optional<GeoAddress> result) {
        Outcome outcome = transaction.execute(status -> {
            Gym gym = gyms.findById(gymId).orElse(null);
            if (gym == null || !needsCoordinates(gym) || !sameAddress(before, gym)) {
                return Outcome.SKIPPED;
            }
            if (result != null && result.isPresent()) {
                gym.coordinatesFromAddress(result.get().latitude(), result.get().longitude());
                Gym saved = gyms.saveAndFlush(gym);
                changes.recordScoped(GymService.scope(saved.getId()), GymService.ENTITY, saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
                return Outcome.FOUND;
            }
            if (result == null) {
                gym.geocodingPostponed(clock.instant().plus(properties.backfillInitialDelay()));
            } else {
                gym.geocodingFailed(nextAttempt(gym.getGeocodeAttempts() + 1));
            }
            gyms.saveAndFlush(gym);
            return Outcome.FAILED;
        });
        return outcome == null ? Outcome.SKIPPED : outcome;
    }

    /** Zeitpunkt nach dem {@code attempts}-ten Fehlschlag; leer, wenn keiner mehr folgt. */
    Instant nextAttempt(int attempts) {
        if (attempts >= properties.backfillMaxAttempts()) {
            return null;
        }
        Duration delay = properties.backfillInitialDelay().multipliedBy(1L << Math.min(attempts - 1, 20));
        if (delay.compareTo(properties.backfillMaxDelay()) > 0) {
            delay = properties.backfillMaxDelay();
        }
        return clock.instant().plus(delay);
    }

    private static boolean needsCoordinates(Gym gym) {
        return gym.getLatitude() == null && gym.getStatus() != GymStatus.MERGED && gym.getAddress() != null;
    }

    private static boolean sameAddress(Gym a, Gym b) {
        return java.util.Objects.equals(a.getAddress(), b.getAddress()) &&
            java.util.Objects.equals(a.getPostalCode(), b.getPostalCode()) &&
            java.util.Objects.equals(a.getCity(), b.getCity()) &&
            java.util.Objects.equals(a.getCountry(), b.getCountry());
    }

    @Override
    public void destroy() {
        executor.shutdown();
    }
}
