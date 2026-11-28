package app.gymprint.ai.service;

import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.bind.DefaultValue;

/**
 * Automatische Programmvorschläge (#109, docs/02 §3.7.9, FR-31, ADR 0082): Takt und technische Werte. Zeitfenster,
 * Signale und ihre Schwellen pflegt die Administration (#110, FA-ADM-09, {@code ProgramRules}).
 *
 * @param cron Takt des Laufs (UTC); je Takt kommen die Personen dran, in deren Nacht ihr Platz im Zeitfenster liegt,
 *     dazu vorgemerkte Profil- und Gymänderungen. {@code -} schaltet ab
 * @param expiryCron Ablauf offener Vorschläge und Erinnerung zwei Tage vorher (UTC), {@code -} schaltet ab
 * @param batchSize Personen je Seite; ein Takt geht seitenweise alle Kandidaten durch
 * @param settle Ruhezeit nach einer Profil- oder Gymänderung, damit mehrere Änderungen einen Vorschlag ergeben
 * @param eventSpacing Abstand zwischen Vorschlägen aus Ereignissen (Entprellung, docs/02 §3.7.9)
 */
@ConfigurationProperties(prefix = "gymprint.program.automation")
public record ProgramAutomationProperties(
    @DefaultValue("0 */10 * * * *") String cron,
    @DefaultValue("0 15 * * * *") String expiryCron,
    @DefaultValue("200") int batchSize,
    @DefaultValue("PT1H") Duration settle,
    @DefaultValue("PT24H") Duration eventSpacing
) {
    public ProgramAutomationProperties {
        batchSize = Math.max(1, batchSize);
    }
}
