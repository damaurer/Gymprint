package app.gymprint.ai.service;

import app.gymprint.account.service.UserProfileService;
import app.gymprint.ai.repository.AiUsageStore;
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.UUID;
import org.springframework.stereotype.Component;

/**
 * Tageskontingent der Person (#98, docs/02 §3.7.7) für Anfragen außerhalb eines neuen Laufs (#102): eine Websuche im
 * Lauf und „Beschreibung generieren“ zählen je eine Anfrage, am Tag in der Zeitzone der Person wie die Läufe.
 */
@Component
public class CoachQuota {

    private final AiUsageStore usage;
    private final UserProfileService profiles;
    private final Clock clock;

    CoachQuota(AiUsageStore usage, UserProfileService profiles, Clock clock) {
        this.usage = usage;
        this.profiles = profiles;
        this.clock = clock;
    }

    /** Zählt eine Anfrage, wenn der Tag danach höchstens {@code quota} hat; sonst {@code false}. */
    public boolean reserve(UUID ownerId, int quota) {
        Instant now = clock.instant();
        return usage.reserve(ownerId, LocalDate.ofInstant(now, zone(ownerId)), quota, now);
    }

    /** Gibt eine gezählte Anfrage zurück, die nichts beim Anbieter verbraucht hat. */
    public void release(UUID ownerId) {
        Instant now = clock.instant();
        usage.release(ownerId, LocalDate.ofInstant(now, zone(ownerId)), now);
    }

    /** Tokens eines Aufrufs außerhalb eines Agentenlaufs (Programmvorschlag, #107) zum Tag der Person. */
    public void tokens(UUID ownerId, long promptTokens, long completionTokens) {
        Instant now = clock.instant();
        usage.addTokens(ownerId, LocalDate.ofInstant(now, zone(ownerId)), promptTokens, completionTokens, now);
    }

    /** Beginn des nächsten Tages in der Zeitzone der Person (für {@code resetAt} im Fehler 429). */
    public Instant resetAt(UUID ownerId) {
        ZoneId zone = zone(ownerId);
        return LocalDate.ofInstant(clock.instant(), zone).plusDays(1).atStartOfDay(zone).toInstant();
    }

    private ZoneId zone(UUID ownerId) {
        ZoneId zone = profiles.timeZone(ownerId);
        return zone == null ? ZoneOffset.UTC : zone;
    }
}
