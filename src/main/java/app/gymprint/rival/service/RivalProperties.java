package app.gymprint.rival.service;

import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.bind.DefaultValue;

/**
 * Kontrahenten-Modus (#115, #116, docs/02 §3.8a, ADR 0088, ADR 0089).
 *
 * @param consentVersion aktuelle Fassung der Einwilligung; die Texte dazu stehen im Client unter {@code rivals.consent.*}.
 *     Ändert sich der Umfang, steigt sie zusammen mit den Texten, und der Modus ruht bis zur neuen Zustimmung.
 * @param maxRivals Höchstzahl der Kontrahenten je Person (FA-RIVAL-19, E-66); eine Senkung trennt keine bestehenden
 *     Verbindungen, verhindert aber neue über der Grenze
 * @param pairing Grenzen der Kopplung per QR-Code und Zahlencode (E-68, E-70)
 * @param events Mitteilungen über Trainingsstart und Bestleistungen (#118, ADR 0091)
 * @param reactions Reaktionen auf Mitteilungen (#119, ADR 0092)
 * @param anomalies Schwellen der nächtlichen Erkennung auffälliger Muster (#121, ADR 0094)
 */
@ConfigurationProperties(prefix = "gymprint.rival")
public record RivalProperties(
    @DefaultValue("1") int consentVersion,
    @DefaultValue("100") int maxRivals,
    @DefaultValue Pairing pairing,
    @DefaultValue Events events,
    @DefaultValue Reactions reactions,
    @DefaultValue Anomalies anomalies
) {
    /**
     * @param connections so viele neue Verbindungen einer Person in {@code connectionWindow} ergeben eine Meldung
     * @param connectionWindow Zeitraum für die neuen Verbindungen (ganze Tage)
     * @param reactions so viele gesendete Reaktionen einer Person in 24 Stunden ergeben eine Meldung (Grenze je Stunde ist
     *     30, also mehrere Stunden nahe der Grenze)
     * @param cron Zeitplan des Laufs ({@code -} schaltet ab)
     */
    public record Anomalies(
        @DefaultValue("50") int connections,
        @DefaultValue("2d") Duration connectionWindow,
        @DefaultValue("100") int reactions,
        @DefaultValue("0 55 3 * * *") String cron
    ) {}

    /**
     * @param perHour höchstens so viele gesendete (neue oder geänderte) Reaktionen je Person und Stunde; Zurücknehmen
     *     zählt nicht (docs/02 §3.8a „Grenzen“)
     * @param notificationActions so viele Vorlagen erscheinen als Aktionen in der Benachrichtigung (Plattformgrenze),
     *     dazu „Mehr …“
     */
    public record Reactions(@DefaultValue("30") int perHour, @DefaultValue("2") int notificationActions) {}

    /**
     * @param collectWindow Bestleistungen desselben Trainings so lange sammeln, dann eine Mitteilung (FA-RIVAL-11)
     * @param maxRecordPushes höchstens so viele Bestleistungs-Pushes je Training und Empfänger, weitere nur im Verlauf
     * @param lateStart ein Start, der später ankommt, steht nur im Verlauf (FA-RIVAL-21)
     * @param lateRecord eine Bestleistung, deren Satz länger zurückliegt, steht nur im Verlauf
     * @param retention so lange bleiben Mitteilungen mit ihren Zustellungen (NFA-14, E-69)
     * @param deliveryRetention so lange bleibt das Zustellprotokoll einer Zustellung oder Reaktion (Zustand, Zeitpunkte
     *     des Sendens); danach steht sie nur noch als Verlauf (#122, ADR 0095)
     * @param stuckAfter eine Zustellung, die so lange beim Senden hängt (Prozess beendet), gilt als fehlgeschlagen
     * @param dispatchCron fällige Sammlungen veröffentlichen und offene Zustellungen senden ({@code -} schaltet ab)
     * @param cleanupCron alte Mitteilungen löschen ({@code -} schaltet ab)
     */
    public record Events(
        @DefaultValue("60s") Duration collectWindow,
        @DefaultValue("3") int maxRecordPushes,
        @DefaultValue("15m") Duration lateStart,
        @DefaultValue("24h") Duration lateRecord,
        @DefaultValue("90d") Duration retention,
        @DefaultValue("7d") Duration deliveryRetention,
        @DefaultValue("10m") Duration stuckAfter,
        @DefaultValue("*/5 * * * * *") String dispatchCron,
        @DefaultValue("0 40 3 * * *") String cleanupCron
    ) {}

    /**
     * @param tokenValidity Gültigkeit eines QR-Tokens: Wechsel alle 10 Sekunden plus 5 Sekunden Puffer
     * @param codeValidity Gültigkeit des Zahlencodes
     * @param confirmWindow Frist, in der beide nach dem Einlösen bestätigen
     * @param displayDuration Höchstdauer einer Anzeige des eigenen Codes, danach „Antippen zum Fortsetzen“
     * @param displaysPerHour Anzeigen des eigenen Codes je Stunde
     * @param codeFailures Fehlversuche beim Zahlencode je Person in {@code codeFailureWindow}
     * @param codeFailureWindow Zeitraum für die Fehlversuche
     * @param streamTimeout Höchstdauer des Ereignisstroms, danach verbindet der Client neu
     * @param heartbeat Abstand der Kommentare im Ereignisstrom, damit Proxys die Verbindung offen halten
     * @param cleanupCron Aufräumen abgelaufener und verbrauchter Einträge ({@code -} schaltet ab)
     */
    public record Pairing(
        @DefaultValue("15s") Duration tokenValidity,
        @DefaultValue("60s") Duration codeValidity,
        @DefaultValue("2m") Duration confirmWindow,
        @DefaultValue("5m") Duration displayDuration,
        @DefaultValue("10") int displaysPerHour,
        @DefaultValue("5") int codeFailures,
        @DefaultValue("10m") Duration codeFailureWindow,
        @DefaultValue("8m") Duration streamTimeout,
        @DefaultValue("15s") Duration heartbeat,
        @DefaultValue("0 5 * * * *") String cleanupCron
    ) {}
}
