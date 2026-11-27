package app.gymprint.ai.tool;

import app.gymprint.exercise.domain.Category;
import app.gymprint.exercise.domain.Equipment;
import app.gymprint.exercise.domain.MovementPattern;
import app.gymprint.exercise.domain.MuscleGroup;
import app.gymprint.exercise.domain.TrackingType;
import app.gymprint.exercise.domain.WireValue;
import app.gymprint.exercise.service.ExerciseService;
import app.gymprint.exercise.service.ExerciseSummaryDto;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import org.springframework.stereotype.Component;

/**
 * Legt eine eigene Übung aus Werkzeugargumenten an ({@code create_exercise}, fehlende Übung in
 * {@code add_exercise_to_plan}, #99). Der Name gilt für beide Sprachen; fehlende normierte Angaben werden aus der
 * Hauptmuskelgruppe und dem Equipment abgeleitet, damit eine Planübung nie ins Leere zeigt (LOCALlift
 * {@code resolveExerciseId}). Eine vorhandene gleiche Übung wird verwendet ({@link ExerciseService#createForCoach}).
 */
@Component
class NewExercise {

    static final int MAX_NAME = 100;
    static final int MAX_DESCRIPTION = 1000;

    private static final Set<Equipment> BODYWEIGHT = Set.of(Equipment.BODYWEIGHT, Equipment.PULL_UP_BAR, Equipment.RINGS, Equipment.SUSPENSION_TRAINER, Equipment.AB_WHEEL, Equipment.BOX);

    private final ExerciseService exercises;
    private final ExerciseRefs refs;

    NewExercise(ExerciseService exercises, ExerciseRefs refs) {
        this.exercises = exercises;
        this.refs = refs;
    }

    /**
     * @param id Kennung für das Modell
     * @param exerciseId echte ID
     */
    record Created(String id, UUID exerciseId, String name, boolean created) {}

    Created create(ToolRequest request, ToolArguments args) {
        String name = args.requiredText("name", MAX_NAME);
        List<MuscleGroup> muscles = args.wireList("muscleGroups", MuscleGroup.class, 8);
        if (muscles.isEmpty()) {
            muscles = List.of(MuscleGroup.FULL_BODY);
        }
        Equipment equipment = args.wire("equipment", Equipment.class).orElse(Equipment.OTHER);
        Category category = args.wire("category", Category.class).orElse(category(muscles.getFirst()));
        MovementPattern pattern = args.wire("movementPattern", MovementPattern.class).orElse(pattern(muscles.getFirst()));
        TrackingType tracking = equipment == Equipment.CARDIO_MACHINE ? TrackingType.ENDURANCE : BODYWEIGHT.contains(equipment) ? TrackingType.REPS_BODYWEIGHT : TrackingType.REPS_WEIGHT;
        Map<String, Object> definition = new LinkedHashMap<>();
        definition.put("nameDe", name);
        definition.put("nameEn", name);
        args.text("description", MAX_DESCRIPTION).ifPresent(text -> definition.put("en".equals(request.language()) ? "descriptionEn" : "descriptionDe", text));
        definition.put("aliases", args.textList("tags", 10, MAX_NAME).stream().filter(tag -> !tag.equalsIgnoreCase(name)).toList());
        definition.put("category", category.wire());
        definition.put("movementPattern", pattern.wire());
        definition.put("equipment", equipment.wire());
        definition.put("muscleGroups", muscles.stream().map(WireValue::wire).toList());
        definition.put("defaultTrackingType", tracking.wire());
        definition.put("trackingTypes", List.of(tracking.wire()));
        ExerciseService.CoachExercise result = exercises.createForCoach(request.ownerId(), definition);
        ExerciseSummaryDto stored = refs.visible(List.of(result.id()), request.ownerId()).get(result.id());
        if (stored == null) {
            throw new IllegalStateException("created exercise not visible");
        }
        return new Created(refs.id(stored, request.run()), stored.id(), ExerciseRefs.name(stored, request.language()), result.created());
    }

    static Category category(MuscleGroup main) {
        return switch (main) {
            case CHEST, UPPER_CHEST, FRONT_DELTS, SIDE_DELTS, TRICEPS -> Category.PUSH;
            case LATS, UPPER_BACK, TRAPS, REAR_DELTS, BICEPS, FOREARMS -> Category.PULL;
            case QUADS, CALVES, ADDUCTORS, ABDUCTORS, HIP_FLEXORS -> Category.LEGS;
            case HAMSTRINGS, GLUTES, LOWER_BACK -> Category.HINGE;
            case CORE, OBLIQUES, NECK -> Category.CORE;
            case FULL_BODY -> Category.CONDITIONING;
        };
    }

    static MovementPattern pattern(MuscleGroup main) {
        return switch (main) {
            case CHEST, UPPER_CHEST -> MovementPattern.HORIZONTAL_PRESS;
            case FRONT_DELTS -> MovementPattern.VERTICAL_PRESS;
            case SIDE_DELTS, REAR_DELTS, TRAPS -> MovementPattern.SHOULDER_RAISE;
            case TRICEPS -> MovementPattern.ELBOW_EXTENSION;
            case LATS -> MovementPattern.VERTICAL_PULL;
            case UPPER_BACK -> MovementPattern.HORIZONTAL_PULL;
            case BICEPS, FOREARMS -> MovementPattern.ELBOW_FLEXION;
            case QUADS -> MovementPattern.SQUAT;
            case HAMSTRINGS, GLUTES, LOWER_BACK -> MovementPattern.HINGE;
            case CALVES -> MovementPattern.CALF_RAISE;
            case ADDUCTORS -> MovementPattern.HIP_ADDUCTION;
            case ABDUCTORS -> MovementPattern.HIP_ABDUCTION;
            case CORE, HIP_FLEXORS, NECK -> MovementPattern.CORE_FLEXION;
            case OBLIQUES -> MovementPattern.ROTATION;
            case FULL_BODY -> MovementPattern.CARDIO;
        };
    }
}
