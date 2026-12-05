package app.gymprint.notification.service;

import app.gymprint.notification.repository.ReminderStore;
import app.gymprint.retention.RetentionBatches;
import app.gymprint.retention.RetentionPolicy;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/** Aufbewahrung des Versandprotokolls der Erinnerungen (#92, #125, docs/03 B8) nach {@code gymprint.reminders.retention}. */
@Configuration(proxyBeanMethods = false)
class NotificationRetention {

    @Bean
    RetentionPolicy reminderDispatchesRetention(ReminderStore store, ReminderProperties properties) {
        return RetentionPolicy.daily("reminder-dispatches", properties.retention(), (before, now) ->
            RetentionBatches.repeat(limit -> store.purge(before, limit))
        );
    }
}
