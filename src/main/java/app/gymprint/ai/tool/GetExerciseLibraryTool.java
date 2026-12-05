package app.gymprint.ai.tool;

import app.gymprint.exercise.domain.Equipment;
import app.gymprint.exercise.domain.MuscleGroup;
import app.gymprint.exercise.service.ExerciseLibraryService;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;

/** {@code get_exercise_library}: Übungen suchen (für alle und eigene), Standard 20 Treffer, höchstens 50 (docs/02 §3.7.5). */
@Component
@Order(10)
class GetExerciseLibraryTool implements CoachTool {

    static final int DEFAULT_LIMIT = 20;
    static final int MAX_LIMIT = 50;

    private static final String SCHEMA = ToolSchema.object()
        .string("query", "Optional free text search in names and aliases, e.g. \"bench press\" or \"Kniebeuge\".")
        .enumeration("muscleGroup", "Optional: only exercises training this muscle group.", ToolArguments.wireValues(MuscleGroup.class))
        .enumeration("equipment", "Optional: only exercises with this equipment.", ToolArguments.wireValues(Equipment.class))
        .integer("limit", "Optional: maximum number of results (default 20, at most 50).", 1, MAX_LIMIT)
        .toJson();

    private final ExerciseLibraryService library;
    private final ExerciseRefs refs;

    GetExerciseLibraryTool(ExerciseLibraryService library, ExerciseRefs refs) {
        this.library = library;
        this.refs = refs;
    }

    @Override
    public String name() {
        return "get_exercise_library";
    }

    @Override
    public String description() {
        return (
            "Searches the exercise library (shared exercises and the user's own) and returns matching exercise ids. " +
            "Use specific parameters (query, muscleGroup, equipment) instead of reading the whole library repeatedly. " +
            "Call it before adding exercises to a plan so you use valid exercise ids."
        );
    }

    @Override
    public String inputSchema() {
        return SCHEMA;
    }

    @Override
    public ToolResult call(ToolRequest request) {
        ToolArguments args = request.arguments();
        String query = args.text("query", 100).orElse(null);
        List<String> muscles = args.wire("muscleGroup", MuscleGroup.class).map(value -> List.of(value.wire())).orElse(List.of());
        List<String> equipment = args.wire("equipment", Equipment.class).map(value -> List.of(value.wire())).orElse(List.of());
        int limit = args.integer("limit", DEFAULT_LIMIT, 1, MAX_LIMIT);
        ExerciseLibraryService.ExercisePageDto page = library.search(
            new ExerciseLibraryService.SearchQuery(query, muscles, equipment, List.of(), List.of(), List.of(), request.language(), 0, limit, request.ownerId())
        );
        if (query != null) {
            // Nur eine Suche nach Namen gibt die Websuche frei (#102), nicht ein reiner Filter nach Muskel oder Gerät
            request.session().state().librarySearched();
        }
        Map<String, Object> result = new LinkedHashMap<>();
        if (query != null) {
            result.put("query", query);
        }
        result.put("total", page.total());
        result.put("exercises", page.items().stream().map(item -> refs.compact(item, request.run())).toList());
        if (page.items().isEmpty()) {
            result.put("hint", "No matching exercise. Try other words. If the user asks about an exercise that is missing, use search_exercise_web; create one with create_exercise only if the user wants it.");
        }
        return ToolResult.ok(result);
    }
}
