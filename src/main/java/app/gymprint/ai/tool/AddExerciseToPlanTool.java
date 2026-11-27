package app.gymprint.ai.tool;

import app.gymprint.exercise.service.ExerciseSummaryDto;
import app.gymprint.plan.domain.WorkoutPlan;
import app.gymprint.plan.service.CoachPlanService;
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;

/**
 * {@code add_exercise_to_plan}: genau eine Übung an einen bestehenden Plan hängen. Bevorzugt die {@code exerciseId}
 * aus {@code get_exercise_library}; sonst der Name: eine gleichnamige Übung wird verwendet, eine fehlende als eigene
 * angelegt ({@link NewExercise}). Ohne Sätze ein Satz mit 10 Wiederholungen (LOCALlift).
 */
@Component
@Order(50)
class AddExerciseToPlanTool implements CoachTool {

    static final int DEFAULT_REPS = 10;
    static final int DEFAULT_REST = 90;
    static final int MAX_SETS = 10;

    private static final String SCHEMA = ToolSchema.object()
        .string("planId", "planId of an existing plan (from get_existing_plans).")
        .string("exerciseId", "Optional: id of an exercise from get_exercise_library.")
        .string("name", "Name of the exercise (required without exerciseId); a missing exercise is created.")
        .enumArray("muscleGroups", "Optional: muscle groups for a new exercise.", ToolArguments.wireValues(app.gymprint.exercise.domain.MuscleGroup.class))
        .enumeration("equipment", "Optional: equipment for a new exercise.", ToolArguments.wireValues(app.gymprint.exercise.domain.Equipment.class))
        .objectArray(
            "sets",
            "Planned sets (at most 10), each with weightKg, reps or durationSeconds and optional restSeconds.",
            Map.of("weightKg", "Weight in kg", "reps", "Repetitions", "durationSeconds", "Duration for holds", "restSeconds", "Rest after the set")
        )
        .required("planId")
        .toJson();

    private final CoachPlanService plans;
    private final ExerciseRefs refs;
    private final NewExercise exercises;

    AddExerciseToPlanTool(CoachPlanService plans, ExerciseRefs refs, NewExercise exercises) {
        this.plans = plans;
        this.refs = refs;
        this.exercises = exercises;
    }

    @Override
    public String name() {
        return "add_exercise_to_plan";
    }

    @Override
    public String description() {
        return (
            "Adds EXACTLY ONE exercise to an EXISTING plan (planId from get_existing_plans). Only for additions to a plan. " +
            "Prefer exerciseId from get_exercise_library. If the exercise is missing there, give its name (plus optional muscleGroups and " +
            "equipment) instead; it is created automatically."
        );
    }

    @Override
    public String inputSchema() {
        return SCHEMA;
    }

    @Override
    public ToolResult call(ToolRequest request) {
        ToolArguments args = request.arguments();
        UUID planId = args.reference("planId").orElseThrow(() -> new ToolArgumentException("planId is required"));
        Optional<String> exerciseId = args.text("exerciseId", 120);
        Optional<String> name = args.text("name", NewExercise.MAX_NAME);
        if (exerciseId.isEmpty() && name.isEmpty()) {
            return ToolResult.error("invalid_arguments", "Give exerciseId or name.");
        }
        List<CoachPlanService.SetInput> sets = sets(args);
        if (plans.overview(request.ownerId()).stream().noneMatch(plan -> plan.id().equals(planId))) {
            return ToolResult.error("unknown_reference", "No plan with this planId. Use get_existing_plans.");
        }
        UUID target;
        boolean created = false;
        if (exerciseId.isPresent()) {
            target = refs.resolve(exerciseId.get(), request.ownerId()).orElse(null);
            if (target == null) {
                return ToolResult.error("unknown_reference", "Unknown exerciseId. Use get_exercise_library or give the name.");
            }
        } else {
            Optional<ExerciseSummaryDto> same = refs.exactName(name.get(), request.ownerId(), request.language());
            if (same.isPresent()) {
                target = same.get().id();
            } else {
                NewExercise.Created made = exercises.create(request, args);
                target = made.exerciseId();
                created = made.created();
            }
        }
        CoachPlanService.AddResult result = plans.addExercise(request.ownerId(), planId, target, null, sets);
        if (result.added().isEmpty()) {
            return switch (result.refusal()) {
                case PLAN_NOT_FOUND -> ToolResult.error("unknown_reference", "No plan with this planId. Use get_existing_plans.");
                case PLAN_FULL -> ToolResult.error("plan_full", "The plan already has " + WorkoutPlan.MAX_EXERCISES + " exercises.");
                case EXERCISE_UNAVAILABLE -> ToolResult.error("unknown_reference", "Unknown exerciseId. Use get_exercise_library or give the name.");
            };
        }
        CoachPlanService.AddedExercise added = result.added().get();
        ExerciseSummaryDto exercise = refs.visible(List.of(added.exerciseId()), request.ownerId()).get(added.exerciseId());
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("success", true);
        body.put("planId", request.run().ref(app.gymprint.ai.anonymization.ReferenceKind.PLAN, added.planId(), added.planName()));
        body.put("added", exercise == null ? name.orElse("") : ExerciseRefs.name(exercise, request.language()));
        body.put("createdExercise", created);
        body.put("sets", sets.size());
        body.put("exerciseCount", added.exerciseCount());
        return ToolResult.ok(body);
    }

    private static List<CoachPlanService.SetInput> sets(ToolArguments args) {
        List<CoachPlanService.SetInput> sets = new ArrayList<>();
        for (ToolArguments set : args.objects("sets", MAX_SETS)) {
            Integer duration = set.optionalInteger("durationSeconds", 1, 3600).orElse(null);
            Integer reps = set.optionalInteger("reps", 1, 100).orElse(duration == null ? DEFAULT_REPS : null);
            sets.add(
                new CoachPlanService.SetInput(
                    set.decimal("weightKg", BigDecimal.ZERO, new BigDecimal("1000")).map(value -> value.setScale(1, java.math.RoundingMode.HALF_UP)).orElse(null),
                    reps,
                    duration,
                    set.integer("restSeconds", DEFAULT_REST, 0, 900)
                )
            );
        }
        if (sets.isEmpty()) {
            sets.add(new CoachPlanService.SetInput(null, DEFAULT_REPS, null, DEFAULT_REST));
        }
        return sets;
    }
}
