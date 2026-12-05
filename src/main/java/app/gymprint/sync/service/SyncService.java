package app.gymprint.sync.service;

import app.gymprint.sync.repository.IdempotencyStore;
import app.gymprint.sync.repository.SyncChangeStore;
import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.NotFoundException;
import app.gymprint.web.rest.errors.ProblemTypes;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Clock;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.support.TransactionTemplate;
import tools.jackson.databind.json.JsonMapper;

/**
 * Nimmt die Offline-Warteschlange an (#48, docs/02 §3.6, ADR 0023).
 *
 * <ul>
 *   <li>Jede Operation läuft in Reihenfolge und in einer eigenen Transaktion. Ihr Ergebnis wird mit dem
 *       Idempotenzschlüssel gespeichert; dieselbe Operation ein zweites Mal liefert genau dieses Ergebnis.
 *   <li>Scheitert eine Operation (abgelehnt oder Fehler), werden spätere Operationen auf dasselbe Objekt nicht
 *       angewendet; alle anderen laufen weiter.
 *   <li>Ändern oder Löschen eines inzwischen gelöschten Objekts: „Löschen gewinnt“, die Operation kommt als
 *       {@link SyncStatus#DISCARDED} zurück. Fremde und unbekannte IDs sind gleichermaßen „nicht gefunden“.
 * </ul>
 *
 * In Logs und Metriken stehen nur Entitätsnamen, Zahlen und IDs, nie Inhalte (TNFA-05).
 */
@Service
public class SyncService {

    private static final Logger LOG = LoggerFactory.getLogger(SyncService.class);

    private final SyncHandlerRegistry handlers;
    private final IdempotencyStore idempotency;
    private final SyncChangeStore changes;
    private final TransactionTemplate perOperation;
    private final JsonMapper json;
    private final Clock clock;
    private final MeterRegistry meters;
    private final DistributionSummary batchSize;
    private final Timer duration;

    public SyncService(
        SyncHandlerRegistry handlers,
        IdempotencyStore idempotency,
        SyncChangeStore changes,
        PlatformTransactionManager transactions,
        JsonMapper json,
        Clock clock,
        MeterRegistry meters
    ) {
        this.handlers = handlers;
        this.idempotency = idempotency;
        this.changes = changes;
        this.perOperation = new TransactionTemplate(transactions);
        this.perOperation.setPropagationBehavior(TransactionDefinition.PROPAGATION_REQUIRES_NEW);
        this.json = json;
        this.clock = clock;
        this.meters = meters;
        this.batchSize = DistributionSummary.builder("gymprint.sync.push.batch.size").description("Operationen je Stapel").register(meters);
        this.duration = Timer.builder("gymprint.sync.push.duration").description("Dauer eines Stapels").register(meters);
    }

    /** Wendet den Stapel in Reihenfolge an; ein Ergebnis je Operation in derselben Reihenfolge. */
    public List<SyncResult> push(UUID ownerId, List<SyncOperation> operations) {
        batchSize.record(operations.size());
        return duration.record(() -> {
            List<SyncResult> results = new ArrayList<>(operations.size());
            Set<String> failedObjects = new HashSet<>();
            for (SyncOperation operation : operations) {
                String object = operation.entity() + "/" + operation.id();
                SyncResult result = failedObjects.contains(object)
                    ? SyncResult.problem(operation, SyncStatus.REJECTED, SyncErrors.DEPENDENCY_FAILED, "error.sync.dependencyFailed")
                    : applyOnce(ownerId, operation);
                if (result.status() == SyncStatus.REJECTED || result.status() == SyncStatus.FAILED) {
                    failedObjects.add(object);
                }
                count(operation.entity(), result.status());
                results.add(result);
            }
            return results;
        });
    }

    private SyncResult applyOnce(UUID ownerId, SyncOperation operation) {
        try {
            return perOperation.execute(status -> once(ownerId, operation, () -> apply(ownerId, operation)));
        } catch (GymprintException rejected) {
            // Alles aus dem Handler ist zurückgerollt; die Ablehnung wird in einer neuen Transaktion gespeichert
            return perOperation.execute(status -> once(ownerId, operation, () -> rejection(ownerId, operation, rejected)));
        } catch (RuntimeException failed) {
            // Nichts gespeichert: Die Transaktion ist zurückgerollt, der Client sendet die Operation erneut
            LOG.warn("Sync-Operation {} für {} fehlgeschlagen: {}", operation.idempotencyKey(), operation.entity(), failed.getClass().getSimpleName());
            return SyncResult.problem(operation, SyncStatus.FAILED, ProblemTypes.INTERNAL, "error.internal");
        }
    }

    /** Beansprucht den Schlüssel und speichert das Ergebnis; gibt es schon eins, kommt genau dieses zurück. */
    private SyncResult once(UUID ownerId, SyncOperation operation, java.util.function.Supplier<SyncResult> work) {
        if (!idempotency.claim(ownerId, operation.idempotencyKey(), clock.instant())) {
            return stored(ownerId, operation);
        }
        SyncResult result = work.get();
        idempotency.storeResult(ownerId, operation.idempotencyKey(), json.writeValueAsString(result));
        return result;
    }

    private SyncResult apply(UUID ownerId, SyncOperation operation) {
        SyncHandler handler = handlers.find(operation.entity()).orElseThrow(SyncErrors::unknownEntity);
        return SyncResult.of(operation, handler.apply(ownerId, operation));
    }

    private SyncResult rejection(UUID ownerId, SyncOperation operation, GymprintException rejected) {
        if (rejected instanceof NotFoundException notFound) {
            return notFound(ownerId, operation, notFound);
        }
        return SyncResult.problem(operation, SyncStatus.REJECTED, rejected.getType(), rejected.getErrorKey());
    }

    /** „Löschen gewinnt“: Ändern oder Löschen eines gelöschten eigenen Objekts ist verworfen bzw. schon erledigt. */
    private SyncResult notFound(UUID ownerId, SyncOperation operation, NotFoundException notFound) {
        boolean deleted = operation.op() != SyncOperationType.CREATE && changes.wasDeleted(ownerId, operation.entity(), operation.id());
        if (deleted && operation.op() == SyncOperationType.DELETE) {
            return SyncResult.of(operation, SyncOutcome.deleted());
        }
        if (deleted) {
            return SyncResult.problem(operation, SyncStatus.DISCARDED, SyncErrors.DELETED, "error.sync.deleted");
        }
        return SyncResult.problem(operation, SyncStatus.REJECTED, notFound.getType(), notFound.getErrorKey());
    }

    private SyncResult stored(UUID ownerId, SyncOperation operation) {
        return idempotency
            .findResult(ownerId, operation.idempotencyKey())
            .map(stored -> json.readValue(stored, SyncResult.class))
            .orElseThrow(() -> new IllegalStateException("Idempotenzschlüssel ohne Ergebnis"));
    }

    private void count(String entity, SyncStatus status) {
        // Nur bekannte Namen als Tag, damit fremde Eingaben keine beliebigen Zeitreihen erzeugen
        String tag = handlers.find(entity).isPresent() ? entity : "unknown";
        Counter.builder("gymprint.sync.operations").tag("entity", tag).tag("result", status.name().toLowerCase(java.util.Locale.ROOT)).register(meters).increment();
    }
}
