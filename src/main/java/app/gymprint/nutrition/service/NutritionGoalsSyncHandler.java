package app.gymprint.nutrition.service;

import app.gymprint.nutrition.domain.GoalValues;
import app.gymprint.nutrition.domain.NutritionGoals;
import app.gymprint.nutrition.repository.NutritionGoalsRepository;
import app.gymprint.sync.service.ConflictRule;
import app.gymprint.sync.service.EntitySyncHandler;
import app.gymprint.sync.service.FieldClocks;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.sync.service.SyncErrors;
import app.gymprint.sync.service.SyncOperation;
import app.gymprint.sync.service.SyncOperationType;
import app.gymprint.sync.service.SyncOutcome;
import app.gymprint.sync.service.SyncProperties;
import app.gymprint.web.rest.errors.NotFoundException;
import java.time.Clock;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.function.Consumer;
import org.springframework.stereotype.Component;

/**
 * Tagesziele in der Synchronisation (#93, FA-NUTR-05): „neuester gewinnt“ je Feld, die ID ist die Profil-ID (sonst
 * 404). Ein Gerät ohne Serverstand legt sie mit {@code CREATE} an; fehlende Felder behalten die Startwerte. Neue Ziele
 * gelten ab heute ({@link NutritionDays#followGoals}). Löschen ist nicht vorgesehen.
 */
@Component
public class NutritionGoalsSyncHandler extends EntitySyncHandler<NutritionGoals> {

    public static final String ENTITY = "nutrition-goals";

    static final Set<String> FIELDS = Set.of("kcal", "proteinG", "carbsG", "fatG", "waterMl");

    private final NutritionGoalsRepository goals;
    private final NutritionDays days;

    NutritionGoalsSyncHandler(NutritionGoalsRepository goals, NutritionDays days, SyncChangeRecorder changes, Clock clock, SyncProperties properties) {
        super(changes, clock, properties);
        this.goals = goals;
        this.days = days;
    }

    @Override
    public String entity() {
        return ENTITY;
    }

    @Override
    public ConflictRule conflictRule() {
        return ConflictRule.FIELD_LATEST_WINS;
    }

    @Override
    public SyncOutcome apply(UUID ownerId, SyncOperation operation) {
        if (operation.op() == SyncOperationType.DELETE || operation.op() == SyncOperationType.COMMUNITY) {
            throw SyncErrors.operationNotAllowed();
        }
        if (!ownerId.equals(operation.id())) {
            throw new NotFoundException();
        }
        return super.apply(ownerId, operation);
    }

    @Override
    protected Set<String> fields() {
        return FIELDS;
    }

    @Override
    protected Optional<NutritionGoals> find(UUID ownerId, UUID id) {
        return goals.findByIdAndOwnerId(id, ownerId);
    }

    @Override
    protected boolean idTaken(UUID id) {
        return goals.existsById(id);
    }

    @Override
    protected NutritionGoals newEntity(UUID ownerId, UUID id) {
        return new NutritionGoals(ownerId);
    }

    @Override
    protected void set(NutritionGoals entity, String field, Object value) {
        switch (field) {
            case "kcal" -> entity.changeKcal(NutritionValues.integer(value, 500, NutritionValues.MAX_KCAL));
            case "proteinG" -> entity.changeProteinG(NutritionValues.integer(value, 0, 1000));
            case "carbsG" -> entity.changeCarbsG(NutritionValues.integer(value, 0, 1000));
            case "fatG" -> entity.changeFatG(NutritionValues.integer(value, 0, 1000));
            case "waterMl" -> entity.changeWaterMl(NutritionValues.integer(value, 0, 10_000));
            default -> throw new IllegalArgumentException(field);
        }
    }

    @Override
    protected Map<String, Object> fieldsOf(NutritionGoals entity) {
        return fieldsOfGoals(entity.values());
    }

    static Map<String, Object> fieldsOfGoals(GoalValues values) {
        Map<String, Object> fields = new LinkedHashMap<>();
        fields.put("kcal", values.kcal());
        fields.put("proteinG", values.proteinG());
        fields.put("carbsG", values.carbsG());
        fields.put("fatG", values.fatG());
        fields.put("waterMl", values.waterMl());
        return fields;
    }

    @Override
    protected FieldClocks clocks(NutritionGoals entity) {
        return FieldClocks.parse(entity.getFieldClock());
    }

    @Override
    protected void setClocks(NutritionGoals entity, FieldClocks clocks) {
        entity.changeFieldClock(clocks.format());
    }

    @Override
    protected NutritionGoals save(NutritionGoals entity) {
        NutritionGoals saved = goals.saveAndFlush(entity);
        days.followGoals(saved.getOwnerId(), saved.values());
        return saved;
    }

    @Override
    protected void delete(NutritionGoals entity) {
        throw SyncErrors.operationNotAllowed();
    }

    @Override
    protected void forEach(UUID ownerId, Consumer<NutritionGoals> action) {
        goals.findByIdAndOwnerId(ownerId, ownerId).ifPresent(action);
    }
}
