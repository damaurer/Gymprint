package app.gymprint.sync.service;

import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

/**
 * Einstellungen der Synchronisation unter {@code gymprint.sync} (#48, ADR 0023).
 *
 * @param maxClockSkew so weit darf die Uhr eines Geräts vorgehen, bevor ein Zeitpunkt begrenzt wird
 * @param changesLimit Vorgabe für {@code changes}, wenn der Client kein {@code limit} sendet
 * @param maxChangesLimit Obergrenze für {@code limit}
 * @param idempotencyRetention so lange bleibt ein Ergebnis zu einem Idempotenzschlüssel gespeichert
 * @param changeRetention so lange bleibt die Änderungsfolge; ältere Stände erhalten 410 und laden neu (#125)
 */
@ConfigurationProperties("gymprint.sync")
public record SyncProperties(
    Duration maxClockSkew,
    int changesLimit,
    int maxChangesLimit,
    Duration idempotencyRetention,
    Duration changeRetention
) {}
