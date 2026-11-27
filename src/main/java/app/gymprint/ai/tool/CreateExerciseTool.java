package app.gymprint.ai.tool;

import app.gymprint.exercise.domain.Category;
import app.gymprint.exercise.domain.Equipment;
import app.gymprint.exercise.domain.MovementPattern;
import app.gymprint.exercise.domain.MuscleGroup;
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;

/**
 * {@code create_exercise}: eigene Übung anlegen; gibt es schon eine gleiche, wird sie verwendet (LOCALlift: „existiert
 * bereits“). Fehlende normierte Angaben ergänzt {@link NewExercise}.
 */
@Component
@Order(20)
class CreateExerciseTool implements CoachTool {

    private static final String SCHEMA = ToolSchema.object()
        .string("name", "Name of the exercise in the user's language, e.g. \"Bulgarian Split Squat\".")
        .enumArray("muscleGroups", "Trained muscle groups, main muscle first.", ToolArguments.wireValues(MuscleGroup.class))
        .enumeration("equipment", "Required equipment.", ToolArguments.wireValues(Equipment.class))
        .enumeration("category", "Optional category.", ToolArguments.wireValues(Category.class))
        .enumeration("movementPattern", "Optional movement pattern.", ToolArguments.wireValues(MovementPattern.class))
        .stringArray("tags", "Optional alternative names.")
        .string("description", "Optional short description or technique cues in your own words.")
        .required("name")
        .toJson();

    private final NewExercise exercises;

    CreateExerciseTool(NewExercise exercises) {
        this.exercises = exercises;
    }

    @Override
    public String name() {
        return "create_exercise";
    }

    @Override
    public String description() {
        return (
            "Creates a new exercise of the user in the exercise library. Use it only when the user explicitly wants to add an exercise " +
            "or to store a missing one permanently. If the same exercise already exists, it is reused."
        );
    }

    @Override
    public String inputSchema() {
        return SCHEMA;
    }

    @Override
    public ToolResult call(ToolRequest request) {
        NewExercise.Created created = exercises.create(request, request.arguments());
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("success", true);
        result.put("exerciseId", created.id());
        result.put("exerciseName", created.name());
        result.put("created", created.created());
        if (!created.created()) {
            result.put("hint", "This exercise already exists in the library.");
        }
        return ToolResult.ok(result);
    }
}
