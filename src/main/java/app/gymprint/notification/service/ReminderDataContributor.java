package app.gymprint.notification.service;

import app.gymprint.account.data.ImportMode;
import app.gymprint.account.data.ImportResult;
import app.gymprint.account.data.UserDataContributor;
import app.gymprint.account.data.UserDataOrder;
import app.gymprint.account.data.UserDataReader;
import app.gymprint.account.data.UserDataWriter;
import app.gymprint.notification.repository.ReminderStore;
import java.time.Clock;
import java.time.Instant;
import java.util.Set;
import java.util.UUID;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.stereotype.Component;

/**
 * Datenvertrag der Trainingserinnerungen (#92): Der Export nennt den nächsten Zeitpunkt und das Versandprotokoll. Der
 * Import übernimmt nichts aus der Datei; nach dem Import der Einstellungen (sie kommen vorher, {@link UserDataOrder})
 * entsteht der nächste Zeitpunkt neu.
 */
@Component
class ReminderDataContributor implements UserDataContributor {

    static final String SECTION = "reminders";

    private final ReminderStore store;
    /** Verzögert: Die Einstellungen hängen über ihre Kennzahlen selbst an der Registry. */
    private final ObjectProvider<ReminderService> reminders;
    private final Clock clock;

    ReminderDataContributor(ReminderStore store, ObjectProvider<ReminderService> reminders, Clock clock) {
        this.store = store;
        this.reminders = reminders;
        this.clock = clock;
    }

    record ScheduleRecord(Instant nextReminderAt) {}

    record DispatchRecord(Instant scheduledAt, String outcome, Instant finishedAt) {}

    @Override
    public int getOrder() {
        return UserDataOrder.REMINDERS;
    }

    @Override
    public String section() {
        return SECTION;
    }

    @Override
    public Set<Class<?>> entities() {
        return Set.of();
    }

    @Override
    public void export(UUID ownerId, UserDataWriter writer) {
        Instant next = store.next(ownerId);
        if (next != null) {
            writer.write("schedule", new ScheduleRecord(next));
        }
        store.dispatches(ownerId).forEach(dispatch -> writer.write("dispatch", new DispatchRecord(dispatch.scheduledAt(), dispatch.outcome(), dispatch.finishedAt())));
    }

    @Override
    public ImportResult importData(UUID ownerId, UserDataReader reader, ImportMode mode) {
        if (mode == ImportMode.APPLY) {
            reminders.getObject().reschedule(ownerId, clock.instant());
        }
        return new ImportResult(SECTION, 0, 0, 0);
    }

    @Override
    public void deleteAll(UUID ownerId) {
        store.deleteAll(ownerId);
    }

    @Override
    public long count(UUID ownerId) {
        return store.count(ownerId);
    }
}
