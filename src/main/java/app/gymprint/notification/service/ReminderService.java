package app.gymprint.notification.service;

import app.gymprint.account.service.TimeZoneChangedEvent;
import app.gymprint.account.service.UserProfileService;
import app.gymprint.notification.repository.ReminderStore;
import app.gymprint.notification.repository.ReminderStore.Due;
import app.gymprint.plan.service.PlanReferences.PlanSummary;
import app.gymprint.settings.service.UserSettingsChangedEvent;
import app.gymprint.settings.service.UserSettingsService;
import app.gymprint.settings.service.UserSettingsService.NotificationSettings;
import app.gymprint.workout.service.PlanSuggestion;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.MessageSource;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionTemplate;

/**
 * Trainingserinnerungen (#92, FA-NOTI-01 bis -04, docs/02 §3.8, ADR 0065). Je Person mit eingeschalteter Erinnerung
 * steht der nächste Zeitpunkt in UTC vorberechnet in {@code reminder_schedule}; neu gerechnet bei jeder Änderung der
 * Einstellungen oder der Zeitzone und nach jedem Versand. Der Job ({@link ReminderJob}) liest jede Minute die fälligen
 * Personen, vermerkt je Person und Zeitpunkt genau einen {@code reminder_dispatch} (eindeutiger Schlüssel gegen
 * Doppelversand, auch bei zwei Instanzen) und sendet über den {@link PushDispatcher} an alle Geräte.
 *
 * <p>Nach einem Ausfall holt der Job bis {@link ReminderProperties#catchUp()} verspätet nach; ältere Erinnerungen
 * entfallen ({@code missed}). Protokolliert werden nur Zahlen, nie Plannamen oder Texte (TNFA-05). Metriken:
 * {@code gymprint.reminders} (Ergebnis je Erinnerung) und {@code gymprint.reminders.delay} (Verspätung gegenüber dem
 * geplanten Zeitpunkt).
 */
@Service
public class ReminderService {

    static final String PENDING = "pending";
    static final String SENT = "sent";
    static final String FAILED = "failed";
    static final String NO_DEVICES = "no-devices";
    static final String MISSED = "missed";

    /** Ziel beim Antippen: Dashboard mit dem Schnellstart (FA-NOTI-04). */
    static final String TARGET = "/?start=quick";

    /**
     * Beim Neuberechnen zählt eine Erinnerung der letzten zwei Minuten noch als offen, damit eine Änderung kurz vor dem
     * Lauf des Jobs (z. B. das Design umschalten um 18:00:00) die Erinnerung um 18:00 nicht überspringt. Doppelt kommt
     * sie trotzdem nicht: Der Schlüssel im Protokoll verhindert es.
     */
    private static final Duration RESCHEDULE_GRACE = Duration.ofMinutes(2);

    private static final Logger LOG = LoggerFactory.getLogger(ReminderService.class);

    private final ReminderStore store;
    private final UserSettingsService settings;
    private final UserProfileService profiles;
    private final PlanSuggestion suggestion;
    private final PushDispatcher dispatcher;
    private final MessageSource messages;
    private final ReminderProperties properties;
    private final Clock clock;
    private final MeterRegistry meters;
    private final TransactionTemplate transactions;

    ReminderService(
        ReminderStore store,
        UserSettingsService settings,
        UserProfileService profiles,
        PlanSuggestion suggestion,
        PushDispatcher dispatcher,
        MessageSource messages,
        ReminderProperties properties,
        Clock clock,
        MeterRegistry meters,
        PlatformTransactionManager transactionManager
    ) {
        this.store = store;
        this.settings = settings;
        this.profiles = profiles;
        this.suggestion = suggestion;
        this.dispatcher = dispatcher;
        this.messages = messages;
        this.properties = properties;
        this.clock = clock;
        this.meters = meters;
        this.transactions = new TransactionTemplate(transactionManager);
    }

    @EventListener
    void onSettingsChanged(UserSettingsChangedEvent event) {
        reschedule(event.ownerId(), clock.instant());
    }

    @EventListener
    void onTimeZoneChanged(TimeZoneChangedEvent event) {
        reschedule(event.ownerId(), clock.instant());
    }

    /** Rechnet den nächsten Zeitpunkt neu; ohne Erinnerung oder ohne Wochentag entfällt der Plan. */
    @Transactional
    public void reschedule(UUID ownerId, Instant now) {
        NotificationSettings current = settings.notifications(ownerId);
        Instant after = now.minus(RESCHEDULE_GRACE);
        Instant last = store.lastScheduled(ownerId);
        if (last != null && !last.isBefore(after)) {
            after = last;
        }
        Instant next = current.reminderEnabled() ? ReminderTimes.next(current.reminderTime(), current.reminderDays(), zone(ownerId), after) : null;
        if (next == null) {
            store.unschedule(ownerId);
        } else {
            store.schedule(ownerId, next, now);
        }
    }

    /** Nächster geplanter Zeitpunkt; {@code null} ohne Erinnerung. */
    public Instant next(UUID ownerId) {
        return store.next(ownerId);
    }

    /** Eine übernommene Erinnerung, die nach dem Commit versendet wird. */
    private record Claimed(UUID id, UUID ownerId, Instant scheduledAt) {}

    /**
     * Versendet alle bis {@code now} fälligen Erinnerungen. Jede Person kommt je Lauf höchstens einmal dran. Die
     * Zustellung läuft im Hintergrund; das Ergebnis ist die Zahl der übernommenen Erinnerungen, sobald alle Zustellungen
     * fertig sind.
     */
    public CompletableFuture<Integer> dispatchDue(Instant now) {
        Set<UUID> seen = new HashSet<>();
        List<Claimed> claimed = new ArrayList<>();
        int failures = 0;
        Due from = null;
        while (true) {
            List<Due> page = store.due(now, from, properties.batchSize());
            if (page.isEmpty()) {
                break;
            }
            from = page.getLast();
            for (Due due : page) {
                if (!seen.add(due.ownerId())) {
                    continue;
                }
                try {
                    // Erst nach dem Commit merken: Ein abgebrochener Commit hat nichts übernommen
                    transactions.execute(status -> claim(due, now)).ifPresent(claimed::add);
                } catch (RuntimeException e) {
                    // Eine Person (z. B. Konto gerade gelöscht) hält die anderen nicht auf; übernommene Erinnerungen
                    // sind schon festgeschrieben und müssen versendet werden
                    failures++;
                    LOG.warn("Erinnerung nicht übernommen: {}", e.getClass().getSimpleName());
                }
            }
        }
        if (failures > 0) {
            meters.counter("gymprint.reminders", "outcome", "claim-failed").increment(failures);
        }
        List<CompletableFuture<Void>> deliveries = claimed.stream().map(reminder -> send(reminder, now)).toList();
        if (!claimed.isEmpty()) {
            LOG.info("{} Erinnerungen übernommen", claimed.size());
        }
        return CompletableFuture.allOf(deliveries.toArray(CompletableFuture[]::new)).thenApply(done -> claimed.size());
    }

    private Optional<Claimed> claim(Due due, Instant now) {
        NotificationSettings current = settings.notifications(due.ownerId());
        if (!current.reminderEnabled()) {
            // Abgeschaltet, ohne dass der Plan entfernt wurde (z. B. alte Daten): kein Versand
            store.unschedule(due.ownerId());
            return Optional.empty();
        }
        Instant window = now.minus(properties.catchUp());
        boolean late = due.scheduledAt().isBefore(window);
        UUID id = UUID.randomUUID();
        boolean taken = store.claim(id, due.ownerId(), due.scheduledAt(), late ? MISSED : PENDING, now);
        Instant base = due.scheduledAt().isAfter(window) ? due.scheduledAt() : window;
        store.advance(due.ownerId(), due.scheduledAt(), ReminderTimes.next(current.reminderTime(), current.reminderDays(), zone(due.ownerId()), base), now);
        if (!taken) {
            return Optional.empty();
        }
        if (late) {
            meters.counter("gymprint.reminders", "outcome", MISSED).increment();
            return Optional.empty();
        }
        return Optional.of(new Claimed(id, due.ownerId(), due.scheduledAt()));
    }

    private CompletableFuture<Void> send(Claimed reminder, Instant now) {
        Timer.builder("gymprint.reminders.delay").register(meters).record(Duration.between(reminder.scheduledAt(), now).abs());
        CompletableFuture<Map<UUID, PushDispatcher.Outcome>> delivery;
        try {
            Optional<PlanSummary> plan = suggestion.suggested(reminder.ownerId());
            delivery = dispatcher.send(reminder.ownerId(), PushOccasion.REMINDER, locale -> message(locale, plan));
        } catch (RuntimeException e) {
            delivery = CompletableFuture.failedFuture(e);
        }
        return delivery.handle((outcomes, error) -> {
            String outcome;
            int devices = outcomes == null ? 0 : outcomes.size();
            int delivered = outcomes == null ? 0 : (int) outcomes.values().stream().filter(PushDispatcher.Outcome.DELIVERED::equals).count();
            if (error != null) {
                outcome = FAILED;
                LOG.warn("Erinnerung nicht versendet: {}", error.getClass().getSimpleName());
            } else if (devices == 0) {
                outcome = NO_DEVICES;
            } else {
                outcome = delivered > 0 ? SENT : FAILED;
            }
            meters.counter("gymprint.reminders", "outcome", outcome).increment();
            try {
                store.finish(reminder.id(), outcome, devices, delivered, clock.instant());
            } catch (RuntimeException e) {
                // Konto inzwischen gelöscht o. Ä.: nur das Protokoll fehlt
                LOG.warn("Ergebnis der Erinnerung nicht gespeichert: {}", e.getClass().getSimpleName());
            }
            return null;
        });
    }

    /** „Zeit fürs Training“ mit dem vorgeschlagenen Plan, in der Sprache der Person. */
    private PushMessage message(Locale locale, Optional<PlanSummary> plan) {
        String title = messages.getMessage("reminder.title", null, locale);
        String body = plan
            .map(summary -> messages.getMessage("reminder.body.plan", new Object[] { summary.name() }, locale))
            .orElseGet(() -> messages.getMessage("reminder.body", null, locale));
        return new PushMessage(title, body, TARGET, "gp-reminder", List.of());
    }

    private ZoneId zone(UUID ownerId) {
        ZoneId zone = profiles.timeZone(ownerId);
        return zone != null ? zone : properties.defaultZone();
    }

    /** Aufbewahrung des Protokolls. */
    public int purge(Instant now) {
        return store.purge(now.minus(properties.retention()));
    }
}
