package app.gymprint.sync.service;

import app.gymprint.sync.repository.SyncChangeStore;
import java.io.OutputStream;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.support.TransactionTemplate;
import tools.jackson.core.JsonGenerator;
import tools.jackson.databind.json.JsonMapper;

/**
 * Liefert Geräten den Stand der eigenen Daten (#48, docs/02 §3.6): {@link #changes} seit einer Folge-Nummer und
 * {@link #snapshot} für die Erstbefüllung. Beide lesen nur Daten der angemeldeten Person und der gemeinsamen Daten in
 * ihrem Spiegelungsumfang ({@link SyncScopeProvider}, #80, ADR 0053). Bereichsänderungen haben eine eigene
 * Folge-Nummer ({@code scopeSince}/{@code scopeNext}), weil sie unter einer anderen Sperre entstehen; eine gemeinsame
 * Nummer könnte Lücken haben.
 */
@Service
public class SyncFeedService {

    private final SyncChangeStore changes;
    private final SyncHandlerRegistry handlers;
    private final List<SyncScopeProvider> scopeProviders;
    private final SyncProperties properties;
    private final JsonMapper json;
    private final TransactionTemplate readOnly;
    private final TransactionTemplate consistentRead;

    public SyncFeedService(
        SyncChangeStore changes,
        SyncHandlerRegistry handlers,
        List<SyncScopeProvider> scopeProviders,
        SyncProperties properties,
        JsonMapper json,
        PlatformTransactionManager transactions
    ) {
        this.changes = changes;
        this.handlers = handlers;
        this.scopeProviders = List.copyOf(scopeProviders);
        this.properties = properties;
        this.json = json;
        this.readOnly = new TransactionTemplate(transactions);
        this.readOnly.setReadOnly(true);
        // Folge-Nummer und Daten aus demselben Schnappschuss der Datenbank
        this.consistentRead = new TransactionTemplate(transactions);
        this.consistentRead.setReadOnly(true);
        this.consistentRead.setIsolationLevel(TransactionDefinition.ISOLATION_REPEATABLE_READ);
    }

    /** Eine Änderung mit dem aktuellen Stand des Objekts ({@code data}); bei Löschen oder späterem Löschen leer. */
    public record ChangeDto(long seq, String entity, UUID id, SyncChangeKind kind, long version, Instant changedAt, Map<String, Object> data) {}

    /**
     * @param changes Änderungen der Person aufsteigend nach Folge-Nummer
     * @param next Folge-Nummer für den nächsten Aufruf ({@code since})
     * @param more {@code true}, wenn es weitere Änderungen gibt (der Person oder der Bereiche)
     * @param scopeChanges Änderungen gemeinsamer Daten im Spiegelungsumfang; nur mit {@code scopeSince}, sonst leer
     * @param scopeNext Folge-Nummer für den nächsten Aufruf ({@code scopeSince}); ohne {@code scopeSince} leer
     */
    public record ChangesDto(List<ChangeDto> changes, long next, boolean more, List<ChangeDto> scopeChanges, Long scopeNext) {}

    /** Änderungen der Person mit Folge-Nummer größer {@code since}, ohne gemeinsame Daten. */
    public ChangesDto changes(UUID ownerId, long since, Integer limit) {
        return changes(ownerId, since, null, limit);
    }

    /**
     * Änderungen mit Folge-Nummer größer {@code since} (Person) bzw. {@code scopeSince} (Bereiche im
     * Spiegelungsumfang); lückenlos, weil Nummern erst beim Commit unter einer Sperre vergeben werden. Ohne
     * {@code scopeSince} keine Bereichsänderungen (Geräte vor #82).
     */
    public ChangesDto changes(UUID ownerId, long since, Long scopeSince, Integer limit) {
        int pageSize = Math.min(limit == null ? properties.changesLimit() : limit, properties.maxChangesLimit());
        return readOnly.execute(status -> {
            List<SyncChangeStore.Row> rows = changes.findAfter(ownerId, since, pageSize + 1);
            List<SyncChangeStore.Row> page = rows.subList(0, Math.min(rows.size(), pageSize));
            long next = page.isEmpty() ? since : page.getLast().seq();
            boolean more = rows.size() > pageSize;
            if (scopeSince == null) {
                return new ChangesDto(dtos(ownerId, page), next, more, List.of(), null);
            }
            List<SyncChangeStore.Row> scoped = changes.findScopedAfter(scopes(ownerId), scopeSince, pageSize + 1);
            List<SyncChangeStore.Row> scopedPage = scoped.subList(0, Math.min(scoped.size(), pageSize));
            long scopeNext = scopedPage.isEmpty() ? scopeSince : scopedPage.getLast().seq();
            return new ChangesDto(dtos(ownerId, page), next, more || scoped.size() > pageSize, dtos(ownerId, scopedPage), scopeNext);
        });
    }

    private List<ChangeDto> dtos(UUID ownerId, List<SyncChangeStore.Row> rows) {
        return rows
            .stream()
            .map(row -> {
                SyncChangeKind kind = SyncChangeKind.valueOf(row.kind());
                Map<String, Object> data = kind == SyncChangeKind.DELETED
                    ? null
                    : handlers.find(row.entity()).flatMap(handler -> handler.read(ownerId, row.entityId())).orElse(null);
                return new ChangeDto(row.seq(), row.entity(), row.entityId(), kind, row.version(), row.changedAt(), data);
            })
            .toList();
    }

    private java.util.Set<String> scopes(UUID ownerId) {
        java.util.Set<String> scopes = new java.util.TreeSet<>();
        scopeProviders.forEach(provider -> scopes.addAll(provider.scopes(ownerId)));
        return scopes;
    }

    /**
     * Schreibt den vollständigen Stand als JSON: {@code {"seq": n, "scopeSeq": m, "entities": {"<entity>": [ … ]}}}.
     * Danach holt das Gerät nur noch {@link #changes} ab {@code seq} und {@code scopeSeq}. Gemeinsame Daten im
     * Spiegelungsumfang liefern ihre Handler mit. Objekt für Objekt gestreamt, ohne alles im Speicher zu halten.
     */
    public void snapshot(UUID ownerId, OutputStream out) {
        consistentRead.executeWithoutResult(status -> {
            try (JsonGenerator generator = json.createGenerator(out)) {
                generator.writeStartObject();
                generator.writeNumberProperty("seq", changes.latestSeq(ownerId));
                generator.writeNumberProperty("scopeSeq", changes.latestScopeSeq());
                generator.writeObjectPropertyStart("entities");
                for (SyncHandler handler : handlers.all()) {
                    generator.writeArrayPropertyStart(handler.entity());
                    handler.snapshot(ownerId, item -> generator.writePOJO(item));
                    generator.writeEndArray();
                }
                generator.writeEndObject();
                generator.writeEndObject();
            }
        });
    }
}
