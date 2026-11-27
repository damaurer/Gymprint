package app.gymprint.nutrition.service;

import app.gymprint.nutrition.domain.GoalValues;
import app.gymprint.nutrition.domain.NutritionDay;
import app.gymprint.nutrition.repository.NutritionDayRepository;
import app.gymprint.sync.service.ConflictRule;
import app.gymprint.sync.service.EntitySyncHandler;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.sync.service.SyncErrors;
import app.gymprint.sync.service.SyncOperation;
import app.gymprint.sync.service.SyncOperationType;
import app.gymprint.sync.service.SyncOutcome;
import app.gymprint.sync.service.SyncProperties;
import app.gymprint.web.rest.errors.NotFoundException;
import java.time.Clock;
import java.time.LocalDate;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.function.Consumer;
import org.springframework.stereotype.Component;

/**
 * Ernährungstage in der Synchronisation (#93, ADR 0066): Wasser als Zähler ({@link ConflictRule#COUNTER}). Geräte
 * senden {@code waterDeltaMl} (z. B. +250 oder −250 für Rückgängig), der Server addiert; die Idempotenz der Warteschlange
 * zählt jede Operation genau einmal. So stehen nach zwei Geräten mit je +250 offline auf beiden 500 ml. Die ID muss die
 * aus Person und Datum abgeleitete sein ({@link NutritionIds}), sonst 404 wie bei einer fremden ID; das Datum ändert
 * sich nie. Die Momentaufnahme der Ziele ({@code goal*}) schreibt nur der Server. Löschen ist nicht vorgesehen.
 */
@Component
public class NutritionDaySyncHandler extends EntitySyncHandler<NutritionDay> {

    public static final String ENTITY = "nutrition-day";

    static final Set<String> FIELDS = Set.of("date", "waterDeltaMl");

    private final NutritionDayRepository days;
    private final NutritionDays nutritionDays;

    NutritionDaySyncHandler(NutritionDayRepository days, NutritionDays nutritionDays, SyncChangeRecorder changes, Clock clock, SyncProperties properties) {
        super(changes, clock, properties);
        this.days = days;
        this.nutritionDays = nutritionDays;
    }

    @Override
    public String entity() {
        return ENTITY;
    }

    @Override
    public ConflictRule conflictRule() {
        return ConflictRule.COUNTER;
    }

    @Override
    public SyncOutcome apply(UUID ownerId, SyncOperation operation) {
        if (operation.op() == SyncOperationType.DELETE || operation.op() == SyncOperationType.COMMUNITY) {
            throw SyncErrors.operationNotAllowed();
        }
        if (operation.op() == SyncOperationType.CREATE && find(ownerId, operation.id()).isEmpty()) {
            LocalDate date = NutritionValues.date(operation.patchOrEmpty().get("date"));
            if (!NutritionIds.day(ownerId, date).equals(operation.id())) {
                throw new NotFoundException();
            }
            // Ein Eintrag hat den Tag inzwischen angelegt: als Änderung weiter (EntitySyncHandler)
        }
        return super.apply(ownerId, operation);
    }

    @Override
    protected Set<String> fields() {
        return FIELDS;
    }

    @Override
    protected Optional<NutritionDay> find(UUID ownerId, UUID id) {
        return days.findByIdAndOwnerId(id, ownerId);
    }

    @Override
    protected boolean idTaken(UUID id) {
        return days.existsById(id);
    }

    @Override
    protected NutritionDay newEntity(UUID ownerId, UUID id) {
        return new NutritionDay(id, ownerId);
    }

    @Override
    protected void set(NutritionDay entity, String field, Object value) {
        switch (field) {
            case "date" -> {
                LocalDate date = NutritionValues.date(value);
                if (entity.getDate() != null && !entity.getDate().equals(date)) {
                    throw NutritionValues.invalid();
                }
                entity.changeDate(date);
            }
            case "waterDeltaMl" -> entity.addWater(NutritionValues.integer(value, -NutritionValues.MAX_WATER_DELTA, NutritionValues.MAX_WATER_DELTA));
            default -> throw new IllegalArgumentException(field);
        }
    }

    @Override
    protected Map<String, Object> fieldsOf(NutritionDay entity) {
        return fieldsOfDay(entity);
    }

    static Map<String, Object> fieldsOfDay(NutritionDay entity) {
        Map<String, Object> fields = new LinkedHashMap<>();
        fields.put("date", entity.getDate().toString());
        fields.put("waterMl", entity.getWaterMl());
        GoalValues goals = entity.goals();
        fields.put("goals", goals == null ? null : NutritionGoalsSyncHandler.fieldsOfGoals(goals));
        return fields;
    }

    @Override
    protected NutritionDay save(NutritionDay entity) {
        if (entity.getDate() == null) {
            throw NutritionValues.invalid();
        }
        if (entity.isNew()) {
            entity.snapshotGoals(nutritionDays.currentGoals(entity.getOwnerId()));
        }
        return days.saveAndFlush(entity);
    }

    @Override
    protected void delete(NutritionDay entity) {
        throw SyncErrors.operationNotAllowed();
    }

    @Override
    protected void forEach(UUID ownerId, Consumer<NutritionDay> action) {
        days.findAllByOwnerIdOrderByDateAsc(ownerId).forEach(action);
    }
}
