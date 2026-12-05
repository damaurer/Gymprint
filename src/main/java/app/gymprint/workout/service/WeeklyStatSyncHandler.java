package app.gymprint.workout.service;

import app.gymprint.sync.service.ConflictRule;
import app.gymprint.sync.service.SyncErrors;
import app.gymprint.sync.service.SyncHandler;
import app.gymprint.sync.service.SyncOperation;
import app.gymprint.sync.service.SyncOutcome;
import app.gymprint.workout.domain.WeeklyStat;
import app.gymprint.workout.repository.WeeklyStatRepository;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import java.util.function.Consumer;
import org.springframework.stereotype.Component;

/**
 * Spiegel der Wochenwerte im Client (#77, ADR 0050, docs/02 §3.6 „Historie und Statistik“): Erstbefüllung und
 * Änderungsfolge liefern die Wochen der Person, damit Kennzahlen und Wochenreihen auch offline und auf neuen Geräten
 * ohne vollständige Historie stimmen. Geräte schreiben nie; jede Operation wird abgewiesen.
 */
@Component
public class WeeklyStatSyncHandler implements SyncHandler {

    public static final String ENTITY = "weekly-stat";

    private final WeeklyStatRepository stats;
    private final WeeklyStatsService service;

    WeeklyStatSyncHandler(WeeklyStatRepository stats, WeeklyStatsService service) {
        this.stats = stats;
        this.service = service;
    }

    @Override
    public String entity() {
        return ENTITY;
    }

    @Override
    public ConflictRule conflictRule() {
        return ConflictRule.SERVER_ONLY;
    }

    @Override
    public SyncOutcome apply(UUID ownerId, SyncOperation operation) {
        throw SyncErrors.operationNotAllowed();
    }

    @Override
    public Optional<Map<String, Object>> read(UUID ownerId, UUID id) {
        return stats.findByIdAndOwnerId(id, ownerId).map(this::state);
    }

    /** Eine Abfrage je Seite der Änderungsfolge (#257). */
    @Override
    public Map<UUID, Map<String, Object>> readAll(UUID ownerId, Collection<UUID> ids) {
        Map<UUID, Map<String, Object>> result = new LinkedHashMap<>();
        if (!ids.isEmpty()) {
            stats.findAllByOwnerIdAndIdIn(ownerId, ids).forEach(stat -> result.put(stat.getId(), state(stat)));
        }
        return result;
    }

    @Override
    public void snapshot(UUID ownerId, Consumer<Map<String, Object>> sink) {
        stats.findAllByOwnerIdOrderByWeekStartAsc(ownerId).forEach(stat -> sink.accept(state(stat)));
    }

    private Map<String, Object> state(WeeklyStat stat) {
        Map<String, Object> state = new LinkedHashMap<>();
        state.put("id", stat.getId());
        state.put("version", stat.getVersion());
        state.putAll(service.stateOf(stat));
        return state;
    }
}
