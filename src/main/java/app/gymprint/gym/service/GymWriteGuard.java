package app.gymprint.gym.service;

import app.gymprint.gym.repository.GymContributionBanRepository;
import app.gymprint.gym.repository.GymContributionCounter;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.UUID;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

/**
 * Steht vor jedem Gym-Schreibzugriff (#80, ADR 0053), auch in allen späteren Aufgaben (Geräte, Meldungen, Rückgängig):
 * Ausschluss von der Gym-Pflege ergibt 403, mehr als {@code gymprint.gym.daily-change-limit} Änderungen an einem Tag
 * (UTC) ergeben 429 mit {@code Retry-After} bis Mitternacht UTC. Läuft in der Transaktion der Änderung: Scheitert sie,
 * zählt sie auch nicht.
 */
@Component
public class GymWriteGuard {

    private final GymContributionBanRepository bans;
    private final GymContributionCounter counter;
    private final GymProperties properties;
    private final Clock clock;

    public GymWriteGuard(GymContributionBanRepository bans, GymContributionCounter counter, GymProperties properties, Clock clock) {
        this.bans = bans;
        this.counter = counter;
        this.properties = properties;
        this.clock = clock;
    }

    /** Darf die Person Gyms ändern? Prüft Ausschluss und Tageslimit, ohne zu zählen. */
    @Transactional(propagation = Propagation.MANDATORY)
    public void check(UUID ownerId) {
        if (GymModerationScope.active()) {
            // Moderation (#90): ohne Tageslimit und Ausschluss
            return;
        }
        Instant now = clock.instant();
        if (bans.isBanned(ownerId, now)) {
            throw GymErrors.banned();
        }
        if (counter.current(ownerId, today(now)) >= properties.dailyChangeLimit()) {
            throw GymErrors.dailyLimit(secondsUntilTomorrow(now));
        }
    }

    /** Prüft wie {@link #check} und zählt die Änderung; unmittelbar vor dem Schreiben aufrufen. */
    @Transactional(propagation = Propagation.MANDATORY)
    public void count(UUID ownerId) {
        if (GymModerationScope.active()) {
            return;
        }
        check(ownerId);
        Instant now = clock.instant();
        // Zwei gleichzeitige Änderungen sehen beide den alten Stand; das Hochzählen in einer Anweisung entscheidet
        if (counter.increment(ownerId, today(now)) > properties.dailyChangeLimit()) {
            throw GymErrors.dailyLimit(secondsUntilTomorrow(now));
        }
    }

    private static LocalDate today(Instant now) {
        return LocalDate.ofInstant(now, ZoneOffset.UTC);
    }

    private static long secondsUntilTomorrow(Instant now) {
        Instant tomorrow = today(now).plusDays(1).atStartOfDay(ZoneOffset.UTC).toInstant();
        return Math.max(1, Duration.between(now, tomorrow).toSeconds());
    }
}
