package app.gymprint.workout.service;

import app.gymprint.repository.RestoreEventStore;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Nur im Profil {@code dev} (#125): spielt für eine Person eine Wiederherstellung nach. Einheiten der letzten
 * 24 Stunden verschwinden ohne Meldung an die Änderungsfolge (wie nach dem Zurückspielen einer älteren Sicherung),
 * und eine neue Wiederherstellung beginnt eine neue Sync-Epoche.
 */
@Service
@Profile("dev")
public class DevRestoreService {

    private final WorkoutSessionSyncHandler sessions;
    private final RestoreEventStore restores;
    private final Clock clock;

    public DevRestoreService(WorkoutSessionSyncHandler sessions, RestoreEventStore restores, Clock clock) {
        this.sessions = sessions;
        this.restores = restores;
        this.clock = clock;
    }

    /** Liefert die Zahl der vergessenen Einheiten. */
    @Transactional
    public int simulate(UUID ownerId) {
        Instant now = clock.instant();
        int forgotten = sessions.forgetEndedAfter(ownerId, now.minus(Duration.ofHours(24)));
        restores.record(now, "dev", true);
        return forgotten;
    }
}
