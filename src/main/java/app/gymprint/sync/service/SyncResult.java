package app.gymprint.sync.service;

import com.fasterxml.jackson.annotation.JsonInclude;
import java.net.URI;
import java.util.List;
import java.util.Map;
import java.util.UUID;

/**
 * Antwort auf eine Operation, je Idempotenzschlüssel (#48). Dieselbe Operation ein zweites Mal liefert genau dieses
 * Ergebnis erneut (gespeichert in {@code idempotency_key}), außer bei {@link SyncStatus#FAILED}.
 */
@JsonInclude(JsonInclude.Include.NON_EMPTY)
public record SyncResult(
    UUID idempotencyKey,
    SyncStatus status,
    String entity,
    UUID id,
    Long version,
    Map<String, Object> server,
    List<String> discardedFields,
    URI type,
    String errorKey
) {
    static SyncResult of(SyncOperation op, SyncOutcome outcome) {
        return new SyncResult(op.idempotencyKey(), outcome.status(), op.entity(), op.id(), outcome.version(), outcome.server(), outcome.discardedFields(), null, null);
    }

    static SyncResult problem(SyncOperation op, SyncStatus status, URI type, String errorKey) {
        return new SyncResult(op.idempotencyKey(), status, op.entity(), op.id(), null, null, List.of(), type, errorKey);
    }
}
