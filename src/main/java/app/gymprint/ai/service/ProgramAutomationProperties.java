package app.gymprint.ai.service;

import java.time.Duration;
import java.time.LocalTime;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.bind.DefaultValue;

/**
 * Automatische Programmvorschläge (#109, docs/02 §3.7.9, FR-31, ADR 0082). Die Pflege in der Administration folgt in
 * #110 (FA-ADM-09); bis dahin gelten diese Werte.
 *
 * @param cron Takt des Laufs (UTC); je Takt kommen die Personen dran, in deren Nacht ihr Platz im Zeitfenster liegt,
 *     dazu vorgemerkte Profil- und Gymänderungen. {@code -} schaltet ab
 * @param expiryCron Ablauf offener Vorschläge und Erinnerung zwei Tage vorher (UTC), {@code -} schaltet ab
 * @param nightStart Beginn des Zeitfensters in der Ortszeit der Person
 * @param nightEnd Ende des Zeitfensters (vor 7 Uhr, TNFA-11: fertig bis zum Morgen)
 * @param batchSize Personen je Seite; ein Takt geht seitenweise alle Kandidaten durch
 * @param settle Ruhezeit nach einer Profil- oder Gymänderung, damit mehrere Änderungen einen Vorschlag ergeben
 * @param eventSpacing Abstand zwischen Vorschlägen aus Ereignissen (Entprellung, docs/02 §3.7.9)
 * @param signals Schwellen der Signale
 */
@ConfigurationProperties(prefix = "gymprint.program.automation")
public record ProgramAutomationProperties(
    @DefaultValue("0 */10 * * * *") String cron,
    @DefaultValue("0 15 * * * *") String expiryCron,
    @DefaultValue("01:00") LocalTime nightStart,
    @DefaultValue("05:00") LocalTime nightEnd,
    @DefaultValue("200") int batchSize,
    @DefaultValue("PT1H") Duration settle,
    @DefaultValue("PT24H") Duration eventSpacing,
    @DefaultValue Signals signals
) {
    /**
     * Schwellen (FR-31). Stagnation nach FR-14 bei mindestens {@code stagnatingExercises} Übungen; Zielwerte deutlich
     * übertroffen, wenn bei mindestens {@code exceedingExercises} Übungen die letzten {@code exceedSessions} Einheiten je
     * {@code exceedReps} Wiederholungen über dem Ziel lagen; Trainingstreue unter {@code minAdherence} (ab
     * {@code adherenceWeeks} Wochen); Planerfüllung (erledigte geplante Übungen) unter {@code minFulfilment} über
     * mindestens drei Einheiten; eine Übung wenigstens {@code replacedTimes}-mal ersetzt; mindestens {@code moves}
     * Verschiebungen in 28 Tagen; Version älter als {@code unchangedWeeks} Wochen; Bewertung der letzten drei Einheiten im
     * Schnitt höchstens {@code maxRating}.
     */
    public record Signals(
        @DefaultValue("2") int stagnatingExercises,
        @DefaultValue("2") int exceedingExercises,
        @DefaultValue("2") int exceedSessions,
        @DefaultValue("3") int exceedReps,
        @DefaultValue("0.6") double minAdherence,
        @DefaultValue("2") int adherenceWeeks,
        @DefaultValue("0.7") double minFulfilment,
        @DefaultValue("3") int replacedTimes,
        @DefaultValue("3") int moves,
        @DefaultValue("8") int unchangedWeeks,
        @DefaultValue("2.0") double maxRating
    ) {}

    public ProgramAutomationProperties {
        batchSize = Math.max(1, batchSize);
        if (signals == null) {
            signals = new Signals(2, 2, 2, 3, 0.6, 2, 0.7, 3, 3, 8, 2.0);
        }
    }
}
