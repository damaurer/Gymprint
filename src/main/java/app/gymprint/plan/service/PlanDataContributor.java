package app.gymprint.plan.service;

import app.gymprint.account.data.ImportIds;
import app.gymprint.account.data.ImportMode;
import app.gymprint.account.data.ImportResult;
import app.gymprint.account.data.UserDataContributor;
import app.gymprint.account.data.UserDataOrder;
import app.gymprint.account.data.UserDataReader;
import app.gymprint.account.data.UserDataStatistic;
import app.gymprint.account.data.UserDataWriter;
import app.gymprint.exercise.domain.WireValue;
import app.gymprint.plan.domain.PlanOrigin;
import app.gymprint.plan.domain.WorkoutPlan;
import app.gymprint.plan.repository.WorkoutPlanRepository;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.web.rest.errors.GymprintException;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import org.springframework.stereotype.Component;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.node.ArrayNode;
import tools.jackson.databind.node.ObjectNode;

/**
 * Datenvertrag der Pläne (#58): Export aller Pläne mit Übungen und Sätzen in den Feldern des Sync-Protokolls; Import
 * (#94) legt fehlende Pläne an und überschreibt nie vorhandene; bei der Kontolöschung werden alle Pläne gelöscht
 * (Fassungen über den Fremdschlüssel mit).
 */
@Component
class PlanDataContributor implements UserDataContributor {

    static final String SECTION = "plans";
    static final String TYPE = "plan";

    private final WorkoutPlanRepository plans;
    private final PlanSyncHandler handler;
    private final PlanCodec codec;
    private final JsonMapper json;

    PlanDataContributor(WorkoutPlanRepository plans, PlanSyncHandler handler, PlanCodec codec, JsonMapper json) {
        this.json = json;
        this.plans = plans;
        this.handler = handler;
        this.codec = codec;
    }

    /** Format im Export; Feldnamen wie im Sync-Protokoll. */
    record PlanRecord(
        UUID id,
        String name,
        String description,
        List<String> tags,
        String origin,
        boolean archived,
        Integer estimatedDurationSeconds,
        List<Map<String, Object>> exercises
    ) {
        Map<String, Object> content() {
            Map<String, Object> fields = new LinkedHashMap<>();
            fields.put("name", name);
            fields.put("description", description);
            fields.put("tags", tags);
            fields.put("origin", origin == null ? PlanOrigin.IMPORTED.wire() : origin);
            fields.put("archived", archived);
            fields.put("exercises", exercises);
            return fields;
        }
    }

    @SuppressWarnings("unchecked")
    private PlanRecord record(WorkoutPlan plan) {
        Map<String, Object> wire = codec.toWire(codec.state(plan));
        return new PlanRecord(
            plan.getId(),
            plan.getName(),
            plan.getDescription(),
            (List<String>) wire.get("tags"),
            plan.getOrigin().wire(),
            plan.isArchived(),
            plan.getEstimatedDurationSeconds(),
            (List<Map<String, Object>>) wire.get("exercises")
        );
    }

    @Override
    public int getOrder() {
        return UserDataOrder.PLANS;
    }

    @Override
    public String section() {
        return SECTION;
    }

    @Override
    public Set<Class<?>> entities() {
        return Set.of(WorkoutPlan.class);
    }

    @Override
    public void export(UUID ownerId, UserDataWriter writer) {
        plans.findAllByOwnerIdOrderByIdAsc(ownerId).forEach(plan -> writer.write(TYPE, record(plan)));
    }

    /**
     * Gleiche ID bei der Person: gleich oder Konflikt, nie überschrieben. Ist die ID anderweitig vergeben, bekommen
     * Plan und Übungen neue UUIDs. Ein Plan mit ungültigen Werten oder nicht verfügbaren Übungen zählt als Konflikt.
     */
    @Override
    public ImportResult importData(UUID ownerId, UserDataReader reader, ImportMode mode) {
        long created = 0;
        long existing = 0;
        long conflicts = 0;
        for (PlanRecord record : reader.read(TYPE, PlanRecord.class)) {
            Map<String, Object> content;
            try {
                content = codec.parsePatch(resolved(record, reader.ids()).content());
            } catch (GymprintException e) {
                conflicts++;
                continue;
            }
            Optional<WorkoutPlan> current = record.id() == null ? Optional.empty() : plans.findByIdAndOwnerId(record.id(), ownerId);
            if (current.isEmpty() && record.id() != null) {
                // Schon einmal importiert, als die ID anderweitig vergeben war
                current = plans.findByIdAndOwnerId(ImportIds.replacement(ownerId, record.id()), ownerId);
            }
            if (current.isPresent()) {
                reader.ids().map(record.id(), current.get().getId());
                if (comparable(codec.state(current.get())).equals(comparable(content))) {
                    existing++;
                } else {
                    conflicts++;
                }
                continue;
            }
            boolean fresh = record.id() == null || plans.existsById(record.id());
            UUID id = record.id() == null ? UUID.randomUUID() : fresh ? ImportIds.replacement(ownerId, record.id()) : record.id();
            if (fresh && plans.existsById(id)) {
                conflicts++;
                continue;
            }
            WorkoutPlan plan = new WorkoutPlan(id, ownerId);
            try {
                for (String field : PlanCodec.FIELDS) {
                    Object value = content.get(field);
                    if ("exercises".equals(field) && fresh) {
                        value = renumbered(PlanCodec.exerciseList(value), original -> ImportIds.replacement(ownerId, original));
                    }
                    if ("origin".equals(field)) {
                        plan.changeOrigin(WireValue.parse(PlanOrigin.class, (String) value));
                    } else if (value != null) {
                        handler.apply(plan, field, value);
                    }
                }
                handler.persist(plan, SyncChangeKind.CREATED);
            } catch (GymprintException e) {
                conflicts++;
                continue;
            }
            reader.ids().map(record.id(), plan.getId());
            created++;
        }
        return new ImportResult(SECTION, created, existing, conflicts);
    }

    /** Planinhalt ohne IDs der Planübungen und Gruppen (beim Import ggf. ersetzt), für den Vergleich. */
    private JsonNode comparable(Map<String, Object> state) {
        JsonNode node = json.valueToTree(state);
        node.forEach(PlanDataContributor::strip);
        return node;
    }

    private static void strip(JsonNode node) {
        if (node instanceof ObjectNode object) {
            object.remove(List.of("id", "groupId"));
            object.forEach(PlanDataContributor::strip);
        } else if (node instanceof ArrayNode array) {
            array.forEach(PlanDataContributor::strip);
        }
    }

    /** Verweise auf Übungen, deren ID der Import ersetzt hat (#94), zeigen auf die Übung bei der Person. */
    private static PlanRecord resolved(PlanRecord record, ImportIds ids) {
        if (record.exercises() == null) {
            return record;
        }
        List<Map<String, Object>> exercises = new ArrayList<>();
        for (Map<String, Object> exercise : record.exercises()) {
            if (exercise == null) {
                exercises.add(null);
                continue;
            }
            Map<String, Object> copy = new LinkedHashMap<>(exercise);
            copy.computeIfPresent("exerciseId", (key, value) -> ids.resolveWire(value));
            exercises.add(copy);
        }
        return new PlanRecord(
            record.id(),
            record.name(),
            record.description(),
            record.tags(),
            record.origin(),
            record.archived(),
            record.estimatedDurationSeconds(),
            exercises
        );
    }

    /** Neue UUIDs für Planübungen und Gruppen, damit ein kopierter Plan nichts mit dem Original teilt. */
    static List<PlanExerciseData> renumbered(List<PlanExerciseData> exercises) {
        return renumbered(exercises, original -> UUID.randomUUID());
    }

    /** Wie {@link #renumbered(List)}, mit IDs aus {@code ids} (beim Import aus der alten ID abgeleitet, #94). */
    static List<PlanExerciseData> renumbered(List<PlanExerciseData> exercises, java.util.function.UnaryOperator<UUID> ids) {
        Map<UUID, UUID> groups = new LinkedHashMap<>();
        List<PlanExerciseData> copy = new ArrayList<>();
        for (PlanExerciseData exercise : exercises) {
            UUID group = exercise.groupId() == null ? null : groups.computeIfAbsent(exercise.groupId(), ids);
            copy.add(
                new PlanExerciseData(
                    exercise.id() == null ? UUID.randomUUID() : ids.apply(exercise.id()),
                    exercise.exerciseId(),
                    exercise.trackingType(),
                    exercise.params(),
                    group,
                    exercise.groupType(),
                    exercise.groupParams(),
                    exercise.sets()
                )
            );
        }
        return copy;
    }

    @Override
    public void deleteAll(UUID ownerId) {
        plans.deleteAllByOwnerId(ownerId);
    }

    @Override
    public long count(UUID ownerId) {
        return plans.countByOwnerId(ownerId);
    }

    @Override
    public Map<UserDataStatistic, Long> statistics(UUID ownerId) {
        return Map.of(UserDataStatistic.PLANS, plans.countByOwnerId(ownerId));
    }
}
