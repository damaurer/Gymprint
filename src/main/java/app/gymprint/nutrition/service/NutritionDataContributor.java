package app.gymprint.nutrition.service;

import app.gymprint.account.data.ImportIds;
import app.gymprint.account.data.ImportMode;
import app.gymprint.account.data.ImportResult;
import app.gymprint.account.data.UserDataContributor;
import app.gymprint.account.data.UserDataOrder;
import app.gymprint.account.data.UserDataReader;
import app.gymprint.account.data.UserDataWriter;
import app.gymprint.nutrition.domain.FoodEntry;
import app.gymprint.nutrition.domain.GoalValues;
import app.gymprint.nutrition.domain.NutritionDay;
import app.gymprint.nutrition.domain.NutritionGoals;
import app.gymprint.nutrition.repository.FoodEntryRepository;
import app.gymprint.nutrition.repository.NutritionDayRepository;
import app.gymprint.nutrition.repository.NutritionGoalsRepository;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.web.rest.errors.GymprintException;
import java.time.LocalDate;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import org.springframework.stereotype.Component;

/**
 * Datenvertrag der Ernährung (#93): Tagesziele, Tage (Wasser und Momentaufnahme der Ziele) und Einträge, Feldnamen wie
 * im Sync-Protokoll. Der Import ergänzt nur: Ziele, wenn es keine gibt, Tage für Daten ohne Tag, Einträge mit unbekannter
 * ID (eine fremde ID wird ersetzt). Abweichende vorhandene Datensätze und ungültige Werte zählen als Konflikt.
 */
@Component
class NutritionDataContributor implements UserDataContributor {

    static final String SECTION = "nutrition";

    private final NutritionGoalsRepository goals;
    private final NutritionDayRepository days;
    private final FoodEntryRepository entries;
    private final FoodEntrySyncHandler entryHandler;
    private final SyncChangeRecorder changes;

    NutritionDataContributor(
        NutritionGoalsRepository goals,
        NutritionDayRepository days,
        FoodEntryRepository entries,
        FoodEntrySyncHandler entryHandler,
        SyncChangeRecorder changes
    ) {
        this.goals = goals;
        this.days = days;
        this.entries = entries;
        this.entryHandler = entryHandler;
        this.changes = changes;
    }

    record GoalsRecord(int kcal, int proteinG, int carbsG, int fatG, int waterMl) {
        static GoalsRecord of(GoalValues values) {
            return values == null ? null : new GoalsRecord(values.kcal(), values.proteinG(), values.carbsG(), values.fatG(), values.waterMl());
        }

        GoalValues values() {
            return new GoalValues(kcal, proteinG, carbsG, fatG, waterMl);
        }
    }

    record DayRecord(String date, int waterMl, GoalsRecord goals) {}

    record EntryRecord(
        UUID id,
        String date,
        String name,
        int kcal,
        Double proteinG,
        Double carbsG,
        Double fatG,
        String meal,
        String eatenAt,
        boolean favorite
    ) {
        static EntryRecord of(FoodEntry entry) {
            Map<String, Object> fields = FoodEntrySyncHandler.fieldsOfEntry(entry);
            return new EntryRecord(
                entry.getId(),
                (String) fields.get("date"),
                entry.getName(),
                entry.getKcal(),
                (Double) fields.get("proteinG"),
                (Double) fields.get("carbsG"),
                (Double) fields.get("fatG"),
                (String) fields.get("meal"),
                (String) fields.get("eatenAt"),
                entry.isFavorite()
            );
        }

        Map<String, Object> fields() {
            Map<String, Object> fields = new LinkedHashMap<>();
            fields.put("date", date);
            fields.put("name", name);
            fields.put("kcal", kcal);
            fields.put("proteinG", proteinG);
            fields.put("carbsG", carbsG);
            fields.put("fatG", fatG);
            fields.put("meal", meal);
            fields.put("eatenAt", eatenAt);
            fields.put("favorite", favorite);
            return fields;
        }

        boolean sameAs(EntryRecord other) {
            return new EntryRecord(null, date, name, kcal, proteinG, carbsG, fatG, meal, eatenAt, favorite).equals(
                new EntryRecord(null, other.date, other.name, other.kcal, other.proteinG, other.carbsG, other.fatG, other.meal, other.eatenAt, other.favorite)
            );
        }
    }

    @Override
    public int getOrder() {
        return UserDataOrder.NUTRITION;
    }

    @Override
    public String section() {
        return SECTION;
    }

    @Override
    public Set<Class<?>> entities() {
        return Set.of(NutritionGoals.class, NutritionDay.class, FoodEntry.class);
    }

    @Override
    public void export(UUID ownerId, UserDataWriter writer) {
        goals.findByIdAndOwnerId(ownerId, ownerId).ifPresent(stored -> writer.write("goals", GoalsRecord.of(stored.values())));
        days.findAllByOwnerIdOrderByDateAsc(ownerId).forEach(day -> writer.write("day", new DayRecord(day.getDate().toString(), day.getWaterMl(), GoalsRecord.of(day.goals()))));
        entries.findAllByOwnerIdOrderByDateAscIdAsc(ownerId).forEach(entry -> writer.write("entry", EntryRecord.of(entry)));
    }

    @Override
    public ImportResult importData(UUID ownerId, UserDataReader reader, ImportMode mode) {
        long created = 0;
        long existing = 0;
        long conflicts = 0;
        for (GoalsRecord record : reader.read("goals", GoalsRecord.class)) {
            Optional<NutritionGoals> current = goals.findByIdAndOwnerId(ownerId, ownerId);
            if (current.isPresent()) {
                if (current.get().values().equals(record.values())) {
                    existing++;
                } else {
                    conflicts++;
                }
                continue;
            }
            if (!valid(record)) {
                conflicts++;
                continue;
            }
            NutritionGoals stored = new NutritionGoals(ownerId);
            stored.changeKcal(record.kcal());
            stored.changeProteinG(record.proteinG());
            stored.changeCarbsG(record.carbsG());
            stored.changeFatG(record.fatG());
            stored.changeWaterMl(record.waterMl());
            NutritionGoals saved = goals.saveAndFlush(stored);
            changes.record(ownerId, NutritionGoalsSyncHandler.ENTITY, saved.getId(), SyncChangeKind.CREATED, saved.getVersion());
            created++;
        }
        ImportResult goalsResult = new ImportResult("goals", created, existing, conflicts);
        for (DayRecord record : reader.read("day", DayRecord.class)) {
            LocalDate date;
            try {
                date = NutritionValues.date(record.date());
            } catch (GymprintException e) {
                conflicts++;
                continue;
            }
            Optional<NutritionDay> current = days.findByOwnerIdAndDate(ownerId, date);
            if (current.isPresent()) {
                if (current.get().getWaterMl() == record.waterMl()) {
                    existing++;
                } else {
                    conflicts++;
                }
                continue;
            }
            if (record.waterMl() < 0 || record.waterMl() > NutritionDay.MAX_WATER_ML || (record.goals() != null && !valid(record.goals()))) {
                conflicts++;
                continue;
            }
            NutritionDay day = new NutritionDay(NutritionIds.day(ownerId, date), ownerId);
            day.changeDate(date);
            day.changeWaterMl(record.waterMl());
            day.snapshotGoals(record.goals() == null ? null : record.goals().values());
            NutritionDay saved = days.saveAndFlush(day);
            changes.record(ownerId, NutritionDaySyncHandler.ENTITY, saved.getId(), SyncChangeKind.CREATED, saved.getVersion());
            created++;
        }
        ImportResult dayResult = new ImportResult("day", created - goalsResult.created(), existing - goalsResult.existing(), conflicts - goalsResult.conflicts());
        for (EntryRecord record : reader.read("entry", EntryRecord.class)) {
            UUID id = record.id() == null ? UUID.randomUUID() : record.id();
            Optional<FoodEntry> current = entries.findByIdAndOwnerId(id, ownerId);
            if (current.isEmpty() && record.id() != null) {
                // Schon einmal importiert, als die ID anderweitig vergeben war (#94)
                current = entries.findByIdAndOwnerId(ImportIds.replacement(ownerId, id), ownerId);
            }
            if (current.isPresent()) {
                if (EntryRecord.of(current.get()).sameAs(record)) {
                    existing++;
                } else {
                    conflicts++;
                }
                continue;
            }
            if (entries.existsById(id)) {
                id = ImportIds.replacement(ownerId, id);
                if (entries.existsById(id)) {
                    conflicts++;
                    continue;
                }
            }
            try {
                FoodEntry entry = entryHandler.build(ownerId, id, record.fields());
                entryHandler.createImported(entry);
            } catch (GymprintException e) {
                conflicts++;
                continue;
            }
            created++;
        }
        ImportResult entryResult = new ImportResult("entry", created - dayResult.created() - goalsResult.created(), existing - dayResult.existing() - goalsResult.existing(), conflicts - dayResult.conflicts() - goalsResult.conflicts());
        return new ImportResult(SECTION, created, existing, conflicts, Map.of("goals", goalsResult, "day", dayResult, "entry", entryResult));
    }

    private static boolean valid(GoalsRecord record) {
        return record.kcal() >= 500 && record.kcal() <= NutritionValues.MAX_KCAL
            && grams(record.proteinG()) && grams(record.carbsG()) && grams(record.fatG())
            && record.waterMl() >= 0 && record.waterMl() <= 10_000;
    }

    private static boolean grams(int value) {
        return value >= 0 && value <= 1000;
    }

    @Override
    public void deleteAll(UUID ownerId) {
        entries.deleteAllByOwnerId(ownerId);
        days.deleteAllByOwnerId(ownerId);
        goals.deleteAllByOwnerId(ownerId);
    }

    @Override
    public long count(UUID ownerId) {
        return goals.countByOwnerId(ownerId) + days.countByOwnerId(ownerId) + entries.countByOwnerId(ownerId);
    }
}
