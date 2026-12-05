package app.gymprint.notification.service;

import java.time.Duration;
import java.time.ZoneId;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.bind.DefaultValue;

/**
 * Trainingserinnerungen (#92, docs/03 „Erinnerungen“, ADR 0065).
 *
 * @param cron Lauf des Versand-Jobs (Standard jede Minute, UTC); {@code -} schaltet ihn ab (Tests)
 * @param purgeCron tägliches Aufräumen des Protokolls
 * @param catchUp so lange wird nach einem Ausfall verspätet nachgeholt; ältere Erinnerungen entfallen
 * @param retention Aufbewahrung des Versandprotokolls
 * @param batchSize fällige Personen je Abfrage
 * @param defaultZone Zeitzone, solange das Profil keine hat (jedes Gerät meldet sie beim ersten Start)
 */
@ConfigurationProperties(prefix = "gymprint.reminders")
public record ReminderProperties(
    @DefaultValue("0 * * * * *") String cron,
    @DefaultValue("0 40 3 * * *") String purgeCron,
    @DefaultValue("30m") Duration catchUp,
    @DefaultValue("30d") Duration retention,
    @DefaultValue("200") int batchSize,
    @DefaultValue("Europe/Berlin") ZoneId defaultZone
) {}
