package app.gymprint.exercise.service;

import app.gymprint.account.data.ImportIds;
import app.gymprint.account.data.ImportMode;
import app.gymprint.account.data.ImportResult;
import app.gymprint.account.data.UserDataContributor;
import app.gymprint.account.data.UserDataOrder;
import app.gymprint.account.data.UserDataReader;
import app.gymprint.account.data.UserDataStatistic;
import app.gymprint.account.data.UserDataWriter;
import app.gymprint.exercise.domain.Exercise;
import app.gymprint.exercise.domain.ExerciseSearchText;
import app.gymprint.exercise.domain.ExerciseVisibility;
import app.gymprint.exercise.domain.WireValue;
import app.gymprint.exercise.repository.ExerciseRepository;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.web.rest.errors.GymprintException;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.stereotype.Component;

/**
 * Datenvertrag eigener Übungen (#56, ADR 0031): Export aller Übungen, die die Person angelegt hat, auch der
 * vorgeschlagenen; Import nur als eigene Übung (ein Vorschlag wird nicht wiederholt); bei der Kontolöschung werden
 * eigene Übungen gelöscht und Vorschläge anonymisiert (Klärung #23 Punkt 11), weil andere sie nutzen.
 */
@Component
class ExerciseDataContributor implements UserDataContributor {

    static final String SECTION = "exercises";
    static final String TYPE = "exercise";

    private final ExerciseRepository exercises;
    private final ExerciseSyncHandler handler;
    private final SyncChangeRecorder changes;
    private final ObjectProvider<ExerciseDeletionListener> deletionListeners;

    ExerciseDataContributor(
        ExerciseRepository exercises,
        ExerciseSyncHandler handler,
        SyncChangeRecorder changes,
        ObjectProvider<ExerciseDeletionListener> deletionListeners
    ) {
        this.exercises = exercises;
        this.handler = handler;
        this.changes = changes;
        this.deletionListeners = deletionListeners;
    }

    /** Format im Export; Feldnamen wie im Sync-Protokoll. */
    record ExerciseRecord(
        UUID id,
        String nameDe,
        String nameEn,
        String descriptionDe,
        String descriptionEn,
        List<String> aliases,
        String category,
        String movementPattern,
        String equipment,
        List<String> muscleGroups,
        String difficulty,
        String defaultTrackingType,
        List<String> trackingTypes,
        boolean unilateral,
        String visibility,
        String reviewStatus,
        List<String> sourceLinks
    ) {
        static ExerciseRecord of(Exercise entity) {
            return new ExerciseRecord(
                entity.getId(),
                entity.getNameDe(),
                entity.getNameEn(),
                entity.getDescriptionDe(),
                entity.getDescriptionEn(),
                List.copyOf(entity.getAliases()),
                entity.getCategory().wire(),
                entity.getMovementPattern().wire(),
                entity.getEquipment().wire(),
                entity.getMuscleGroups().stream().map(WireValue::wire).toList(),
                entity.getDifficulty() == null ? null : entity.getDifficulty().wire(),
                entity.getDefaultTrackingType().wire(),
                entity.getTrackingTypes().stream().map(WireValue::wire).toList(),
                entity.isUnilateral(),
                entity.getVisibility().wire(),
                entity.getReviewStatus().wire(),
                List.copyOf(entity.getSourceLinks())
            );
        }

        /** Nur die Angaben, die die Person selbst ändert; für den Vergleich beim Import. */
        Map<String, Object> editable() {
            Map<String, Object> fields = new LinkedHashMap<>();
            fields.put("nameDe", nameDe);
            fields.put("nameEn", nameEn);
            fields.put("descriptionDe", descriptionDe);
            fields.put("descriptionEn", descriptionEn);
            fields.put("aliases", aliases == null ? List.of() : aliases);
            fields.put("category", category);
            fields.put("movementPattern", movementPattern);
            fields.put("equipment", equipment);
            fields.put("muscleGroups", muscleGroups == null ? List.of() : muscleGroups);
            fields.put("difficulty", difficulty);
            fields.put("defaultTrackingType", defaultTrackingType);
            fields.put("trackingTypes", trackingTypes == null ? List.of() : trackingTypes);
            fields.put("unilateral", unilateral);
            return fields;
        }
    }

    @Override
    public int getOrder() {
        return UserDataOrder.EXERCISES;
    }

    @Override
    public String section() {
        return SECTION;
    }

    @Override
    public Set<Class<?>> entities() {
        return Set.of(Exercise.class);
    }

    @Override
    public void export(UUID ownerId, UserDataWriter writer) {
        exercises.findAllByOwnerIdOrderByIdAsc(ownerId).forEach(exercise -> writer.write(TYPE, ExerciseRecord.of(exercise)));
    }

    /**
     * Gleiche ID bei der Person: gleich oder Konflikt, nie überschrieben. Sonst wird eine eigene Übung mit gleichem
     * Namen wiederverwendet (Dublettenprüfung aus #56); erst dann neu angelegt, immer als eigene Übung (ein Vorschlag
     * für alle wird nicht wiederholt), mit abgeleiteter ID, wenn die ID anderweitig vergeben ist. Ersetzte
     * IDs gehen an {@link ImportIds}, damit Pläne und Einheiten auf die richtige Übung zeigen
     * (#94). Ungültige Angaben zählen als Konflikt.
     */
    @Override
    public ImportResult importData(UUID ownerId, UserDataReader reader, ImportMode mode) {
        long created = 0;
        long existing = 0;
        long conflicts = 0;
        Map<String, UUID> ownByName = new HashMap<>();
        for (Exercise own : exercises.findAllByOwnerIdOrderByIdAsc(ownerId)) {
            UUID target = own.getMergedIntoId() != null ? own.getMergedIntoId() : own.getId();
            ownByName.putIfAbsent(nameKey(own.getNameDe()), target);
            ownByName.putIfAbsent(nameKey(own.getNameEn()), target);
        }
        ownByName.remove("");
        for (ExerciseRecord record : reader.read(TYPE, ExerciseRecord.class)) {
            Optional<Exercise> current = record.id() == null ? Optional.empty() : exercises.findByIdAndOwnerId(record.id(), ownerId);
            if (current.isPresent()) {
                if (ExerciseRecord.of(current.get()).editable().equals(record.editable())) {
                    existing++;
                } else {
                    conflicts++;
                }
                continue;
            }
            Optional<UUID> usable = Optional.ofNullable(ownByName.get(nameKey(record.nameDe()))).or(() -> Optional.ofNullable(ownByName.get(nameKey(record.nameEn()))));
            if (usable.isPresent()) {
                reader.ids().map(record.id(), usable.get());
                existing++;
                continue;
            }
            UUID id = record.id() == null ? UUID.randomUUID() : record.id();
            if (exercises.existsById(id)) {
                id = ImportIds.replacement(ownerId, id);
            }
            if (exercises.existsById(id)) {
                id = UUID.randomUUID();
            }
            Exercise entity = Exercise.member(id, ownerId);
            try {
                // Gleiche Prüfung wie bei der Synchronisation, damit keine ungültigen Werte aus Dateien kommen
                record
                    .editable()
                    .entrySet()
                    .stream()
                    .filter(field -> field.getValue() != null)
                    .forEach(field -> handler.set(entity, field.getKey(), field.getValue()));
                if (!entity.missingRequiredFields().isEmpty()) {
                    // Unvollständige Übung (z. B. ohne Muskelgruppe): nicht anlegen, statt den ganzen Import abzubrechen
                    throw ExerciseErrors.invalid();
                }
            } catch (GymprintException e) {
                conflicts++;
                continue;
            }
            Exercise saved = handler.save(entity);
            changes.record(ownerId, ExerciseSyncHandler.ENTITY, saved.getId(), SyncChangeKind.CREATED, saved.getVersion());
            reader.ids().map(record.id(), saved.getId());
            ownByName.putIfAbsent(nameKey(saved.getNameDe()), saved.getId());
            ownByName.putIfAbsent(nameKey(saved.getNameEn()), saved.getId());
            ownByName.remove("");
            created++;
        }
        return new ImportResult(SECTION, created, existing, conflicts);
    }

    private static String nameKey(String name) {
        return name == null ? "" : ExerciseSearchText.normalize(name);
    }

    @Override
    public void deleteAll(UUID ownerId) {
        exercises.anonymize(ownerId, ExerciseVisibility.PUBLIC);
        // Verweise anderer Module, die die Übung trotz Löschschutz noch halten (z. B. abgelehnte Vorschläge an
        // gemeinsamen Geräten, #83), fallen vorher weg
        List<UUID> own = exercises.findAllByOwnerIdOrderByIdAsc(ownerId).stream().filter(Exercise::isPrivate).map(Exercise::getId).toList();
        own.forEach(id -> deletionListeners.orderedStream().forEach(listener -> listener.beforeDelete(ownerId, id)));
        exercises.deleteAllByOwnerIdAndVisibility(ownerId, ExerciseVisibility.PRIVATE);
    }

    @Override
    public long count(UUID ownerId) {
        return exercises.countByOwnerId(ownerId);
    }

    @Override
    public Map<UserDataStatistic, Long> statistics(UUID ownerId) {
        return Map.of(UserDataStatistic.EXERCISES, exercises.countByOwnerId(ownerId));
    }
}
