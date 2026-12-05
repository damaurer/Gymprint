package app.gymprint.sync.service;

import app.gymprint.domain.AbstractEntity;
import app.gymprint.domain.Owned;
import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.NotFoundException;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.function.Consumer;

/**
 * Vorlage für Entitäten mit Eigentümer ({@link Owned}, #48, ADR 0023): Anlegen, Ändern und Löschen nach der gewählten
 * {@link ConflictRule}, Meldung an die Änderungsfolge und Abbildung auf Felder. Ein Fachmodul liefert nur Laden,
 * Speichern, Löschen und die Felder seiner Entität.
 *
 * <ul>
 *   <li>{@link ConflictRule#FIELD_LATEST_WINS}: Ein Feld wird übernommen, wenn sein Zeitpunkt jünger ist als der
 *       gespeicherte. Zeitpunkte aus der Zukunft gelten höchstens {@code maxClockSkew} nach der Serverzeit.
 *   <li>{@link ConflictRule#VERSION_CHECK}: Stimmt {@code baseVersion} nicht, entscheidet {@link #mergeOnConflict};
 *       ohne eigene Zusammenführung ist es ein Konflikt mit dem Serverstand.
 *   <li>{@link ConflictRule#APPEND_ONLY}: nur Anlegen.
 *   <li>{@link ConflictRule#COMMUNITY}: jede Änderung in Eingangsreihenfolge, ohne Prüfung.
 *   <li>{@link ConflictRule#COUNTER}: wie {@code COMMUNITY}, aber für eigene Daten; {@link #set} addiert die Differenz.
 * </ul>
 *
 * Ein {@code CREATE} auf ein schon vorhandenes eigenes Objekt (verlorene Quittung) wird wie ein {@code UPDATE}
 * behandelt; eine fremde ID ergibt 404, ohne ihre Existenz zu verraten.
 *
 * @param <E> Entität
 */
public abstract class EntitySyncHandler<E extends AbstractEntity & Owned> implements SyncHandler {

    private final SyncChangeRecorder changes;
    private final Clock clock;
    private final Duration maxClockSkew;

    protected EntitySyncHandler(SyncChangeRecorder changes, Clock clock, SyncProperties properties) {
        this.changes = changes;
        this.clock = clock;
        this.maxClockSkew = properties.maxClockSkew();
    }

    /** Synchronisierte Felder; andere Namen im {@code patch} werden abgelehnt. */
    protected abstract Set<String> fields();

    protected abstract Optional<E> find(UUID ownerId, UUID id);

    /**
     * Mehrere Objekte der Person für {@link #readAll} (#257); fremde und unbekannte IDs fehlen. Standard: einzeln über
     * {@link #find}; Handler mit vielen Änderungen je Seite laden gebündelt.
     */
    protected List<E> findAll(UUID ownerId, Collection<UUID> ids) {
        List<E> found = new ArrayList<>();
        ids.forEach(id -> find(ownerId, id).ifPresent(found::add));
        return found;
    }

    /** Ist die ID schon vergeben, auch bei einer anderen Person? Das Ergebnis dringt nie nach außen. */
    protected abstract boolean idTaken(UUID id);

    /** Neues, noch nicht gespeichertes Objekt; Pflichtfelder kommen danach über {@link #set}. */
    protected abstract E newEntity(UUID ownerId, UUID id);

    /** Setzt ein Feld; ungültige Werte ergeben eine {@link GymprintException} (z. B. Validierung). */
    protected abstract void set(E entity, String field, Object value);

    /** Alle Felder für Client und Erstbefüllung, ohne {@code id} und {@code version} (ergänzt die Vorlage). */
    protected abstract Map<String, Object> fieldsOf(E entity);

    /** Speichert sofort (saveAndFlush), damit die neue Version feststeht. */
    protected abstract E save(E entity);

    protected abstract void delete(E entity);

    /** Für {@link ConflictRule#FIELD_LATEST_WINS}: gespeicherte Zeitpunkte je Feld. */
    protected FieldClocks clocks(E entity) {
        return FieldClocks.empty();
    }

    protected void setClocks(E entity, FieldClocks clocks) {
        // nur bei FIELD_LATEST_WINS nötig
    }

    /** Alle Objekte der Person für die Erstbefüllung. */
    protected abstract void forEach(UUID ownerId, Consumer<E> action);

    /**
     * {@link ConflictRule#VERSION_CHECK}: Die Änderung beruht auf einem älteren Stand. Ein Handler, der getrennte Teile
     * zusammenführen kann, wendet sie hier an und liefert das Ergebnis; sonst Konflikt mit dem Serverstand.
     */
    protected Optional<SyncOutcome> mergeOnConflict(E current, SyncOperation operation) {
        return Optional.empty();
    }

    /**
     * {@link ConflictRule#FIELD_LATEST_WINS}: Ein jüngerer Wert ersetzt den gespeicherten. Ein Handler, der Teile eines
     * Felds zusammenführen kann (z. B. Sätze im Stand des aktiven Trainings, #72), übernimmt dabei Teile des bisherigen.
     */
    protected void setNewer(E entity, String field, Object value) {
        set(entity, field, value);
    }

    /**
     * {@link ConflictRule#FIELD_LATEST_WINS}: Ein älterer Wert ist verworfen, außer der Handler übernimmt Teile davon in
     * den gespeicherten (Zeitpunkt des Felds bleibt). Liefert {@code true}, wenn sich etwas geändert hat.
     */
    protected boolean mergeOlder(E entity, String field, Object value) {
        return false;
    }

    @Override
    public SyncOutcome apply(UUID ownerId, SyncOperation operation) {
        return switch (operation.op()) {
            case CREATE -> create(ownerId, operation);
            case UPDATE -> update(find(ownerId, operation.id()).orElseThrow(NotFoundException::new), operation);
            case DELETE -> remove(find(ownerId, operation.id()).orElseThrow(NotFoundException::new));
            case COMMUNITY -> {
                if (conflictRule() != ConflictRule.COMMUNITY) {
                    throw SyncErrors.operationNotAllowed();
                }
                yield update(find(ownerId, operation.id()).orElseThrow(NotFoundException::new), operation);
            }
        };
    }

    /** Endgültig, damit {@link #readAll} denselben Stand liefert (#257). */
    @Override
    public final Optional<Map<String, Object>> read(UUID ownerId, UUID id) {
        return find(ownerId, id).map(this::state);
    }

    @Override
    public Map<UUID, Map<String, Object>> readAll(UUID ownerId, Collection<UUID> ids) {
        Map<UUID, Map<String, Object>> result = new java.util.LinkedHashMap<>();
        if (!ids.isEmpty()) {
            findAll(ownerId, ids).forEach(entity -> result.put(entity.getId(), state(entity)));
        }
        return result;
    }

    @Override
    public void snapshot(UUID ownerId, Consumer<Map<String, Object>> sink) {
        forEach(ownerId, entity -> sink.accept(state(entity)));
    }

    private SyncOutcome create(UUID ownerId, SyncOperation operation) {
        Optional<E> existing = find(ownerId, operation.id());
        if (existing.isPresent()) {
            // Quittung ging verloren: Das Objekt gibt es schon, die Felder werden wie bei einer Änderung abgeglichen
            if (conflictRule() == ConflictRule.APPEND_ONLY) {
                return SyncOutcome.applied(existing.get().getVersion(), state(existing.get()), List.of());
            }
            return update(existing.get(), operation);
        }
        if (idTaken(operation.id())) {
            throw new NotFoundException();
        }
        E entity = newEntity(ownerId, operation.id());
        FieldClocks clocks = FieldClocks.empty();
        for (Map.Entry<String, Object> field : checkedPatch(operation).entrySet()) {
            set(entity, field.getKey(), field.getValue());
            clocks = clocks.with(field.getKey(), clockOf(operation, field.getKey()));
        }
        setClocks(entity, clocks);
        E saved = save(entity);
        changes.record(ownerId, entity(), saved.getId(), SyncChangeKind.CREATED, saved.getVersion());
        return SyncOutcome.applied(saved.getVersion(), state(saved), List.of());
    }

    private SyncOutcome update(E entity, SyncOperation operation) {
        Map<String, Object> patch = checkedPatch(operation);
        List<String> discarded = new ArrayList<>();
        switch (conflictRule()) {
            case APPEND_ONLY -> throw SyncErrors.operationNotAllowed();
            case VERSION_CHECK -> {
                if (operation.baseVersion() == null || operation.baseVersion() != entity.getVersion()) {
                    return mergeOnConflict(entity, operation).orElseGet(() -> SyncOutcome.conflict(entity.getVersion(), state(entity)));
                }
                patch.forEach((field, value) -> set(entity, field, value));
            }
            case COMMUNITY, COUNTER -> patch.forEach((field, value) -> set(entity, field, value));
            case FIELD_LATEST_WINS -> {
                FieldClocks clocks = clocks(entity);
                for (Map.Entry<String, Object> field : patch.entrySet()) {
                    Instant incoming = clockOf(operation, field.getKey());
                    Instant stored = clocks.get(field.getKey());
                    if (stored == null || incoming.isAfter(stored)) {
                        setNewer(entity, field.getKey(), field.getValue());
                        clocks = clocks.with(field.getKey(), incoming);
                    } else if (!mergeOlder(entity, field.getKey(), field.getValue())) {
                        discarded.add(field.getKey());
                    }
                }
                setClocks(entity, clocks);
            }
        }
        if (discarded.size() == patch.size()) {
            // Nichts (Neues) übernommen: kein neuer Stand, keine Änderung in der Folge
            return SyncOutcome.applied(entity.getVersion(), state(entity), discarded);
        }
        E saved = save(entity);
        changes.record(saved.getOwnerId(), entity(), saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
        return SyncOutcome.applied(saved.getVersion(), state(saved), discarded);
    }

    private SyncOutcome remove(E entity) {
        if (conflictRule() == ConflictRule.APPEND_ONLY) {
            throw SyncErrors.operationNotAllowed();
        }
        delete(entity);
        changes.record(entity.getOwnerId(), entity(), entity.getId(), SyncChangeKind.DELETED, entity.getVersion() + 1);
        return SyncOutcome.deleted();
    }

    /** Zeitpunkt eines Felds, auf höchstens {@code maxClockSkew} in der Zukunft begrenzt. */
    private Instant clockOf(SyncOperation operation, String field) {
        Instant now = clock.instant();
        Instant claimed = operation.fieldClock() != null && operation.fieldClock().get(field) != null
            ? operation.fieldClock().get(field)
            : operation.clientTs() != null ? operation.clientTs() : now;
        Instant latest = now.plus(maxClockSkew);
        return claimed.isAfter(latest) ? latest : claimed;
    }

    private Map<String, Object> checkedPatch(SyncOperation operation) {
        for (String field : operation.patchOrEmpty().keySet()) {
            if (!fields().contains(field)) {
                throw SyncErrors.unknownField();
            }
        }
        return new java.util.LinkedHashMap<>(operation.patchOrEmpty());
    }

    private Map<String, Object> state(E entity) {
        Map<String, Object> state = new java.util.LinkedHashMap<>();
        state.put("id", entity.getId());
        state.put("version", entity.getVersion());
        state.putAll(fieldsOf(entity));
        return state;
    }
}
