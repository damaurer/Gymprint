package app.gymprint.nutrition.service;

import app.gymprint.nutrition.domain.FoodEntry;
import app.gymprint.nutrition.domain.MealType;
import app.gymprint.nutrition.repository.FoodEntryRepository;
import app.gymprint.sync.service.ConflictRule;
import app.gymprint.sync.service.EntitySyncHandler;
import app.gymprint.sync.service.FieldClocks;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.sync.service.SyncErrors;
import app.gymprint.sync.service.SyncOperation;
import app.gymprint.sync.service.SyncOperationType;
import app.gymprint.sync.service.SyncOutcome;
import app.gymprint.sync.service.SyncProperties;
import java.math.BigDecimal;
import java.time.Clock;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.function.Consumer;
import org.springframework.stereotype.Component;

/**
 * Ernährungseinträge in der Synchronisation (#93, FA-NUTR-02): „neuester gewinnt“ je Feld, Löschen gewinnt. Das Datum
 * kommt vom Gerät (Kalendertag in der Zeitzone der Person, nie das UTC-Datum); der Eintrag hängt am Tag dieses Datums,
 * den der Server bei Bedarf anlegt ({@link NutritionDays#ensure}).
 */
@Component
public class FoodEntrySyncHandler extends EntitySyncHandler<FoodEntry> {

    public static final String ENTITY = "food-entry";

    static final Set<String> FIELDS = Set.of("date", "name", "kcal", "proteinG", "carbsG", "fatG", "meal", "eatenAt", "favorite");

    private final FoodEntryRepository entries;
    private final NutritionDays days;
    private final SyncChangeRecorder changes;

    FoodEntrySyncHandler(FoodEntryRepository entries, NutritionDays days, SyncChangeRecorder changes, Clock clock, SyncProperties properties) {
        super(changes, clock, properties);
        this.entries = entries;
        this.days = days;
        this.changes = changes;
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
        if (operation.op() == SyncOperationType.COMMUNITY) {
            throw SyncErrors.operationNotAllowed();
        }
        return super.apply(ownerId, operation);
    }

    @Override
    protected Set<String> fields() {
        return FIELDS;
    }

    @Override
    protected Optional<FoodEntry> find(UUID ownerId, UUID id) {
        return entries.findByIdAndOwnerId(id, ownerId);
    }

    @Override
    protected boolean idTaken(UUID id) {
        return entries.existsById(id);
    }

    @Override
    protected FoodEntry newEntity(UUID ownerId, UUID id) {
        return new FoodEntry(id, ownerId);
    }

    @Override
    protected void set(FoodEntry entity, String field, Object value) {
        switch (field) {
            case "date" -> entity.changeDate(NutritionValues.date(value));
            case "name" -> entity.changeName(NutritionValues.name(value));
            case "kcal" -> entity.changeKcal(NutritionValues.integer(value, 0, NutritionValues.MAX_KCAL));
            case "proteinG" -> entity.changeProteinG(NutritionValues.grams(value));
            case "carbsG" -> entity.changeCarbsG(NutritionValues.grams(value));
            case "fatG" -> entity.changeFatG(NutritionValues.grams(value));
            case "meal" -> entity.changeMeal(NutritionValues.wire(MealType.class, value));
            case "eatenAt" -> entity.changeEatenAt(NutritionValues.instant(value));
            case "favorite" -> entity.changeFavorite(NutritionValues.bool(value));
            default -> throw new IllegalArgumentException(field);
        }
    }

    @Override
    protected Map<String, Object> fieldsOf(FoodEntry entity) {
        return fieldsOfEntry(entity);
    }

    static Map<String, Object> fieldsOfEntry(FoodEntry entity) {
        Map<String, Object> fields = new LinkedHashMap<>();
        fields.put("date", entity.getDate().toString());
        fields.put("name", entity.getName());
        fields.put("kcal", entity.getKcal());
        fields.put("proteinG", number(entity.getProteinG()));
        fields.put("carbsG", number(entity.getCarbsG()));
        fields.put("fatG", number(entity.getFatG()));
        fields.put("meal", entity.getMeal().wire());
        fields.put("eatenAt", entity.getEatenAt() == null ? null : entity.getEatenAt().toString());
        fields.put("favorite", entity.isFavorite());
        return fields;
    }

    /** Als Zahl wie im Client (112.5), nicht als Text oder mit Exponent. */
    static Double number(BigDecimal grams) {
        return grams == null ? null : grams.doubleValue();
    }

    @Override
    protected FieldClocks clocks(FoodEntry entity) {
        return FieldClocks.parse(entity.getFieldClock());
    }

    @Override
    protected void setClocks(FoodEntry entity, FieldClocks clocks) {
        entity.changeFieldClock(clocks.format());
    }

    @Override
    protected FoodEntry save(FoodEntry entity) {
        if (entity.getDate() == null || entity.getName() == null || entity.getMeal() == null) {
            throw NutritionValues.invalid();
        }
        entity.changeNutritionDayId(days.ensure(entity.getOwnerId(), entity.getDate()).getId());
        return entries.saveAndFlush(entity);
    }

    /** Neuer Eintrag aus Feldern außerhalb der Warteschlange (Import); ungültige Werte ergeben eine Ausnahme. */
    FoodEntry build(UUID ownerId, UUID id, Map<String, Object> fields) {
        FoodEntry entry = newEntity(ownerId, id);
        fields.forEach((field, value) -> {
            if (value != null) {
                set(entry, field, value);
            }
        });
        if (entry.getDate() == null || entry.getName() == null || entry.getMeal() == null) {
            throw NutritionValues.invalid();
        }
        return entry;
    }

    /** Speichert einen gebauten Eintrag und meldet ihn der Änderungsfolge. */
    void createImported(FoodEntry entry) {
        FoodEntry saved = save(entry);
        changes.record(saved.getOwnerId(), ENTITY, saved.getId(), SyncChangeKind.CREATED, saved.getVersion());
    }

    @Override
    protected void delete(FoodEntry entity) {
        entries.deleteByIdAndOwnerId(entity.getId(), entity.getOwnerId());
    }

    @Override
    protected void forEach(UUID ownerId, Consumer<FoodEntry> action) {
        entries.findAllByOwnerIdOrderByDateAscIdAsc(ownerId).forEach(action);
    }
}
