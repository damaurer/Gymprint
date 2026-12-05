package app.gymprint.sync.service;

import app.gymprint.retention.RetentionBatches;
import app.gymprint.retention.RetentionPolicy;
import app.gymprint.sync.repository.IdempotencyStore;
import app.gymprint.sync.repository.SyncChangeStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/**
 * Aufbewahrung der Synchronisation (#48, #125, docs/02 §3.3, docs/03 B8): Idempotenzschlüssel nach 30 Tagen, die
 * Änderungsfolge nach 90 Tagen. Wer danach einen älteren Stand anfragt, erhält 410 und lädt neu
 * ({@link SyncFeedService}).
 */
@Configuration(proxyBeanMethods = false)
class SyncRetention {

    @Bean
    RetentionPolicy idempotencyKeysRetention(IdempotencyStore idempotency, SyncProperties properties) {
        return RetentionPolicy.daily("idempotency-keys", properties.idempotencyRetention(), (before, now) ->
            RetentionBatches.repeat(limit -> idempotency.deleteOlderThan(before, limit))
        );
    }

    @Bean
    RetentionPolicy syncChangesRetention(SyncChangeStore changes, SyncProperties properties) {
        return RetentionPolicy.daily("sync-changes", properties.changeRetention(), (before, now) ->
            RetentionBatches.repeat(limit -> changes.deleteOlderThan(before, limit))
        );
    }
}
