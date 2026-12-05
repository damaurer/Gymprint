package app.gymprint.ai.tool;

import app.gymprint.ai.anonymization.ReferenceKind;
import app.gymprint.exercise.domain.MuscleGroup;
import app.gymprint.exercise.service.ExerciseSummaryDto;
import app.gymprint.gym.service.EquipmentDtos;
import app.gymprint.gym.service.GymEquipmentService;
import app.gymprint.gym.service.GymExecutability;
import app.gymprint.gym.service.GymReferences;
import app.gymprint.web.rest.errors.NotFoundException;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;

/**
 * {@code get_gym_equipment} (#85): Geräte und ausführbare Übungen eines Gyms, ohne Namen und Ort des Gyms (ADR 0070).
 * Standard ist das feste Gym der Person; das aktuelle Gym kennt nur das Gerät (ADR 0059). Ein anderes Gym nur über
 * einen Platzhalter dieses Laufs.
 */
@Component
@Order(70)
class GetGymEquipmentTool implements CoachTool {

    static final int MAX_EXERCISES = 50;

    private static final String SCHEMA = ToolSchema.object()
        .string("gym", "Optional gym reference from an earlier result; default is the user's fixed gym.")
        .enumeration("muscleGroup", "Optional: only executable exercises for this muscle group.", ToolArguments.wireValues(MuscleGroup.class))
        .toJson();

    private final GymReferences gyms;
    private final GymEquipmentService equipment;
    private final GymExecutability executability;
    private final ExerciseRefs refs;

    GetGymEquipmentTool(GymReferences gyms, GymEquipmentService equipment, GymExecutability executability, ExerciseRefs refs) {
        this.gyms = gyms;
        this.equipment = equipment;
        this.executability = executability;
        this.refs = refs;
    }

    @Override
    public String name() {
        return "get_gym_equipment";
    }

    @Override
    public String description() {
        return "Returns the equipment of the user's fixed gym (or a given gym) and the exercises that can be done there, optionally for one muscle group.";
    }

    @Override
    public String inputSchema() {
        return SCHEMA;
    }

    @Override
    public ToolResult call(ToolRequest request) {
        ToolArguments args = request.arguments();
        Optional<UUID> requested = args.reference("gym");
        Optional<MuscleGroup> muscle = args.wire("muscleGroup", MuscleGroup.class);
        Optional<UUID> gymId = requested.isPresent() ? gyms.target(request.ownerId(), requested.get()) : gyms.fixedGym(request.ownerId());
        if (gymId.isEmpty()) {
            return requested.isPresent()
                ? ToolResult.error("unknown_reference", "Use only references from this conversation.")
                : ToolResult.error("no_gym", "The user has no fixed gym. Ask which equipment is available instead of guessing.");
        }
        EquipmentDtos.GymEquipmentListDto list;
        GymExecutability.ExecutableListDto executable;
        try {
            list = equipment.list(request.ownerId(), gymId.get(), false);
            executable = executability.executable(request.ownerId(), gymId.get());
        } catch (NotFoundException e) {
            return ToolResult.error("unknown_reference", "Use only references from this conversation.");
        }
        List<Map<String, Object>> devices = new ArrayList<>();
        for (EquipmentDtos.AreaDto area : list.areas()) {
            for (EquipmentDtos.GymEquipmentDto item : area.items()) {
                Map<String, Object> device = new LinkedHashMap<>();
                device.put("name", item.name());
                device.put("type", item.typeId());
                if (item.quantity() > 1) {
                    device.put("quantity", item.quantity());
                }
                if (!"available".equals(item.effectiveStatus())) {
                    device.put("status", item.effectiveStatus());
                }
                if (item.weightMin() != null && item.weightMax() != null) {
                    device.put("weightKg", item.weightMin().stripTrailingZeros().toPlainString() + "-" + item.weightMax().stripTrailingZeros().toPlainString());
                }
                devices.add(device);
            }
        }
        Map<UUID, ExerciseSummaryDto> known = refs.visible(executable.exercises().stream().map(GymExecutability.ExecutableDto::exerciseId).toList(), request.ownerId());
        List<Map<String, Object>> exercises = new ArrayList<>();
        int total = 0;
        for (GymExecutability.ExecutableDto item : executable.exercises()) {
            ExerciseSummaryDto exercise = known.get(item.exerciseId());
            if (exercise == null || (muscle.isPresent() && !exercise.muscleGroups().contains(muscle.get().wire()))) {
                continue;
            }
            total++;
            if (exercises.size() < MAX_EXERCISES) {
                Map<String, Object> compact = new LinkedHashMap<>();
                compact.put("id", refs.id(exercise, request.run()));
                compact.put("name", ExerciseRefs.name(exercise, request.language()));
                compact.put("muscleGroups", exercise.muscleGroups());
                exercises.add(compact);
            }
        }
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("gym", request.run().ref(ReferenceKind.GYM, gymId.get()));
        result.put("fixedGym", requested.isEmpty());
        result.put("equipment", devices);
        result.put("executableExercises", total);
        result.put("exercises", exercises);
        if (total > exercises.size()) {
            result.put("hint", "Only the first " + MAX_EXERCISES + " exercises are listed; filter by muscleGroup for others.");
        }
        return ToolResult.ok(result);
    }
}
