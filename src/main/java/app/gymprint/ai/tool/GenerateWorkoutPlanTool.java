package app.gymprint.ai.tool;

import app.gymprint.ai.anonymization.ReferenceKind;
import app.gymprint.exercise.domain.Equipment;
import app.gymprint.exercise.service.ExerciseLibraryService;
import app.gymprint.exercise.service.ExerciseSummaryDto;
import app.gymprint.gym.service.GymExecutability;
import app.gymprint.gym.service.GymReferences;
import app.gymprint.plan.service.CoachPlanService;
import app.gymprint.profile.service.ProfileService;
import app.gymprint.web.rest.errors.NotFoundException;
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import tools.jackson.databind.json.JsonMapper;

/**
 * {@code generate_workout_plan} (#100, docs/02 §3.7.3 bis §3.7.5): einen kompletten Plan erzeugen und als „KI Plan“
 * speichern, in einem Modellaufruf mit JSON-Schema ({@link PlanGenerator}). Kandidaten sind Übungen der Bibliothek der
 * Person ohne ausgeschlossene Übungen (FA-FIT-08); mit festem (oder genanntem) Gym nur dort ausführbare (FA-AI-03), ohne
 * Gym verbreitete Geräte mit Hinweis (E-24). Jede Ausgabe wird nachgeprüft; passt sie nicht, ein zweiter Versuch mit den Fehlern, danach ein
 * deterministischer Plan aus den Kandidaten statt eines Fehlers. Kennzahlen {@code gymprint.ai.plan.duration} (Tag
 * {@code outcome}: model, retry, fallback) und {@code gymprint.ai.plan.candidates}, nie Inhalte.
 */
@Component
@Order(45)
class GenerateWorkoutPlanTool implements CoachTool {

    private static final Logger LOG = LoggerFactory.getLogger(GenerateWorkoutPlanTool.class);

    /** So viele Übungen liest die Kandidatensuche höchstens (Seiten zu 100). */
    static final int MAX_LIBRARY = 1_000;

    private static final String SCHEMA = ToolSchema.object()
        .string("goal", "Goal and kind of the plan in the user's words, e.g. \"Push day for hypertrophy\" or \"Full body for beginners\".")
        .enumArray("muscleGroups", "Optional: target muscle groups.", TargetMuscle.keys())
        .enumArray("equipment", "Optional: allowed equipment. Leave empty if the user names none.", ToolArguments.wireValues(Equipment.class))
        .integer("exerciseCount", "Optional: number of exercises (3 to 8, default 5).", PlanGenerator.MIN_EXERCISES, PlanGenerator.MAX_EXERCISES)
        .string("gym", "Optional gym reference from an earlier result; default is the user's fixed gym.")
        .required("goal")
        .toJson();

    private final ExerciseLibraryService library;
    private final ExerciseRefs refs;
    private final GymReferences gyms;
    private final GymExecutability executability;
    private final CoachPlanService plans;
    private final PlanGenerationProperties properties;
    private final ProfileService profiles;
    private final JsonMapper json;
    private final ObjectProvider<MeterRegistry> meters;

    GenerateWorkoutPlanTool(
        ExerciseLibraryService library,
        ExerciseRefs refs,
        GymReferences gyms,
        GymExecutability executability,
        CoachPlanService plans,
        PlanGenerationProperties properties,
        ProfileService profiles,
        JsonMapper json,
        ObjectProvider<MeterRegistry> meters
    ) {
        this.library = library;
        this.refs = refs;
        this.gyms = gyms;
        this.executability = executability;
        this.plans = plans;
        this.properties = properties;
        this.profiles = profiles;
        this.json = json;
        this.meters = meters;
    }

    @Override
    public String name() {
        return "generate_workout_plan";
    }

    @Override
    public String description() {
        return (
            "Creates a COMPLETE new workout plan with suitable exercises from the user's library and saves it, in one call. " +
            "Use it for every request for a new plan or workout. For several plans (e.g. push/pull/legs) call it once per plan."
        );
    }

    @Override
    public String inputSchema() {
        return SCHEMA;
    }

    @Override
    public ToolResult call(ToolRequest request) {
        long started = System.nanoTime();
        ToolArguments args = request.arguments();
        String goal = args.requiredText("goal", 300);
        List<TargetMuscle> muscles = new ArrayList<>(new LinkedHashSet<>(args.textList("muscleGroups", 8, 40).stream().flatMap(value -> TargetMuscle.parse(value).stream()).toList()));
        List<String> equipment = args.wireList("equipment", Equipment.class, 10).stream().map(Equipment::wire).toList();
        Integer count = args.optionalInteger("exerciseCount", PlanGenerator.MIN_EXERCISES, PlanGenerator.MAX_EXERCISES).orElse(null);
        Optional<UUID> requestedGym = args.reference("gym");
        PlanGenerator.Resolved resolved = PlanGenerator.resolve(new PlanGenerator.Request(goal, muscles, equipment, count, request.session().userMessage()));

        Optional<UUID> gymId = requestedGym.isPresent() ? gyms.target(request.ownerId(), requestedGym.get()) : gyms.fixedGym(request.ownerId());
        if (requestedGym.isPresent() && gymId.isEmpty()) {
            return ToolResult.error("unknown_reference", "Use only references from this conversation.");
        }
        List<PlanGenerator.Candidate> pool;
        try {
            pool = gymId.isPresent() ? executable(request, gymId.get(), resolved) : searched(request, resolved);
        } catch (NotFoundException e) {
            return ToolResult.error("unknown_reference", "Use only references from this conversation.");
        }
        // Ausgeschlossene Übungen verwendet der Trainer nie (FA-FIT-08, #105)
        Set<UUID> excluded = profiles.excludedExercises(request.ownerId());
        pool = pool.stream().filter(candidate -> !excluded.contains(candidate.exercise().id())).toList();
        List<PlanGenerator.Candidate> catalog = PlanGenerator.select(pool, resolved, gymId.isPresent(), properties.maxCandidates());
        if (catalog.size() < PlanGenerator.MIN_EXERCISES) {
            return gymId.isPresent()
                ? ToolResult.error("too_few_exercises", "Too few exercises for this request can be done in the user's gym. Suggest other muscle groups or equipment.")
                : ToolResult.error("too_few_exercises", "The library has too few exercises for this request. Suggest other muscle groups or equipment.");
        }
        record(meter -> DistributionSummary.builder("gymprint.ai.plan.candidates").description("Kandidaten je Planerzeugung").register(meter).record(catalog.size()));
        List<PlanGenerator.Slot> slots = PlanGenerator.slots(catalog, resolved, resolved.focus());

        String outcome = "model";
        PlanGenerator.Plan plan = null;
        String name = null;
        String description = null;
        List<String> problems = List.of();
        for (int attempt = 0; attempt < 2 && plan == null; attempt++) {
            Optional<String> answer;
            try {
                answer = request
                    .session()
                    .model()
                    .complete(
                        new ToolModel.Structured(
                            PlanGenerator.prompt(resolved, slots, request.language(), problems),
                            PlanGenerator.schema(slots, json),
                            PlanGenerator.format(slots, request.language()),
                            200 + slots.size() * 80,
                            properties.temperature(),
                            app.gymprint.ai.domain.AiUsageKind.PLAN
                        )
                    );
            } catch (RuntimeException e) {
                LOG.warn("Planerzeugung ohne Modell fortgesetzt ({})", e.getClass().getSimpleName());
                answer = Optional.empty();
            }
            if (answer.isEmpty()) {
                break;
            }
            PlanGenerator.Check check = PlanGenerator.check(answer.get(), slots, json);
            name = check.name() == null ? name : check.name();
            description = check.description() == null ? description : check.description();
            plan = check.plan().orElse(null);
            problems = check.problems();
            if (plan == null) {
                outcome = "retry";
            }
        }
        if (plan == null) {
            outcome = "fallback";
            plan = PlanGenerator.fallback(slots, resolved, request.language(), name, description);
        }

        List<CoachPlanService.NewPlanExercise> exercises = plan
            .exercises()
            .stream()
            .map(item -> new CoachPlanService.NewPlanExercise(item.exercise().exercise().id(), item.sets(), item.reps(), item.restSeconds()))
            .toList();
        CoachPlanService.CreatedPlan created = plans.createAiPlan(request.ownerId(), plan.name(), plan.description(), exercises);
        String finalOutcome = outcome;
        record(meter ->
            Timer.builder("gymprint.ai.plan.duration")
                .description("Dauer einer Planerzeugung")
                .tag("outcome", finalOutcome)
                .register(meter)
                .record(java.time.Duration.ofNanos(System.nanoTime() - started))
        );

        Map<String, Object> body = new LinkedHashMap<>();
        body.put("success", true);
        body.put("planId", request.run().ref(ReferenceKind.PLAN, created.planId(), created.name()));
        body.put("planName", created.name());
        body.put("origin", "ai_plan");
        body.put("focus", resolved.focus().label(request.language()));
        body.put("muscleGroups", resolved.muscles().stream().map(TargetMuscle::key).toList());
        List<Map<String, Object>> items = new ArrayList<>();
        for (PlanGenerator.Planned item : plan.exercises()) {
            Map<String, Object> compact = new LinkedHashMap<>();
            compact.put("id", item.exercise().id());
            compact.put("name", item.exercise().name(request.language()));
            compact.put("targetMuscle", item.slot().muscle().key());
            compact.put("type", item.slot().compound() ? "compound" : "isolation");
            compact.put("sets", item.sets());
            compact.put("reps", item.reps());
            compact.put("restSeconds", item.restSeconds());
            items.add(compact);
        }
        body.put("exercises", items);
        body.put("gymChecked", gymId.isPresent());
        if (gymId.isEmpty()) {
            body.put("hint", "No gym is set: the plan uses commonly available equipment and was not checked against a gym. Tell the user briefly.");
        }
        body.put("next", "Summarize the plan briefly and name only exercises from this result. The user can open it in the plans.");
        return ToolResult.ok(body);
    }

    /** Ausführbare Übungen des Gyms (FA-AI-03), auf die Zielmuskeln beschränkt. */
    private List<PlanGenerator.Candidate> executable(ToolRequest request, UUID gymId, PlanGenerator.Resolved resolved) {
        List<UUID> ids = executability.executable(request.ownerId(), gymId).exercises().stream().map(GymExecutability.ExecutableDto::exerciseId).toList();
        Map<UUID, ExerciseSummaryDto> visible = refs.visible(ids, request.ownerId());
        List<PlanGenerator.Candidate> candidates = new ArrayList<>();
        for (UUID id : ids) {
            ExerciseSummaryDto exercise = visible.get(id);
            if (exercise != null && resolved.muscles().stream().anyMatch(m -> m.trains(exercise.muscleGroups()))) {
                candidates.add(new PlanGenerator.Candidate(refs.id(exercise, request.run()), exercise));
            }
        }
        return candidates;
    }

    /**
     * Übungen der Bibliothek der Person (für alle und eigene) zu den Zielmuskeln; mit genanntem Equipment nur dieses und
     * Eigengewicht, sonst verbreitete Geräte (E-24).
     */
    private List<PlanGenerator.Candidate> searched(ToolRequest request, PlanGenerator.Resolved resolved) {
        Set<String> fine = new LinkedHashSet<>();
        resolved.muscles().forEach(m -> fine.addAll(m.fine()));
        Set<String> allowed = new LinkedHashSet<>(resolved.equipment().isEmpty() ? PlanGenerator.COMMON_EQUIPMENT : resolved.equipment());
        allowed.add("bodyweight");
        List<PlanGenerator.Candidate> candidates = new ArrayList<>();
        int size = ExerciseLibraryService.MAX_PAGE_SIZE;
        for (int page = 0; page * size < MAX_LIBRARY; page++) {
            ExerciseLibraryService.ExercisePageDto result = library.search(
                new ExerciseLibraryService.SearchQuery("", List.copyOf(fine), List.copyOf(allowed), List.of(), List.of(), List.of(), request.language(), page, size, request.ownerId())
            );
            for (ExerciseSummaryDto exercise : result.items()) {
                candidates.add(new PlanGenerator.Candidate(refs.id(exercise, request.run()), exercise));
            }
            if ((long) (page + 1) * size >= result.total()) {
                break;
            }
        }
        return candidates;
    }

    private void record(java.util.function.Consumer<MeterRegistry> action) {
        MeterRegistry registry = meters.getIfAvailable();
        if (registry != null) {
            action.accept(registry);
        }
    }
}
