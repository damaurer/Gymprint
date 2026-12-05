package app.gymprint.program.service;

import app.gymprint.exercise.service.ExerciseLibraryService;
import app.gymprint.exercise.service.ExerciseSummaryDto;
import app.gymprint.plan.service.PlanDuration;
import app.gymprint.plan.service.PlanExerciseData;
import app.gymprint.plan.service.PlanReferences;
import app.gymprint.plan.service.PlanReferences.PlanContent;
import app.gymprint.plan.service.SetTemplateData;
import app.gymprint.program.domain.TodayWorkout;
import app.gymprint.program.repository.TodayWorkoutRepository;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.workout.service.PlanSuggestion;
import app.gymprint.workout.service.WeeklyPlanSource;
import java.time.Clock;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.databind.json.JsonMapper;

/**
 * „Kurzes Training für heute“ (#106, docs/07 7.1, Werkzeug {@code adapt_today_workout}): Das Modell liefert nur das
 * Zeitbudget; gekürzt wird hier deterministisch aus dem fälligen Programmtag (ohne Programm aus dem vorgeschlagenen
 * Plan des Dashboards). Reihenfolge der Kürzung, bis die geschätzte Dauer ({@link PlanDuration}) passt:
 *
 * <ol>
 *   <li>Grundübungen (Mehrgelenk-Muster) zuerst, Isolationsübungen danach; sonst Reihenfolge des Plans.
 *   <li>Sätze von hinten nach vorn auf höchstens die Hälfte kürzen, aber nie unter zwei.
 *   <li>Pausen über 90 Sekunden auf drei Viertel kürzen, nie unter 60 Sekunden.
 *   <li>Übungen von hinten weglassen (Gruppen ganz), mindestens eine bleibt.
 * </ol>
 *
 * Plan und Programm bleiben unverändert; das Ergebnis ist eine Variante nur für heute ({@link TodayWorkout}, gespiegelt
 * als {@code today-workout}), die das Gerät beim Start anwendet.
 */
@Service
public class TodayWorkoutService {

    public static final int MIN_MINUTES = 10;
    public static final int MAX_MINUTES = 180;
    static final int MIN_SETS = 2;
    static final int MIN_REST = 60;

    /** Mehrgelenk-Muster (Grundübungen) im Wire-Format. */
    static final Set<String> COMPOUND = Set.of(
        "horizontal_press",
        "vertical_press",
        "horizontal_pull",
        "vertical_pull",
        "squat",
        "lunge",
        "hinge",
        "olympic_lift",
        "carry"
    );

    private final ProgramService programs;
    private final PlanSuggestion suggestion;
    private final PlanReferences plans;
    private final ExerciseLibraryService library;
    private final TodayWorkoutRepository todays;
    private final SyncChangeRecorder changes;
    private final JsonMapper json;
    private final Clock clock;

    TodayWorkoutService(
        ProgramService programs,
        PlanSuggestion suggestion,
        PlanReferences plans,
        ExerciseLibraryService library,
        TodayWorkoutRepository todays,
        SyncChangeRecorder changes,
        JsonMapper json,
        Clock clock
    ) {
        this.programs = programs;
        this.suggestion = suggestion;
        this.plans = plans;
        this.library = library;
        this.todays = todays;
        this.changes = changes;
        this.json = json;
        this.clock = clock;
    }

    /** Eine Übung der Variante: Planübung, Sätze und (gekürzte) Pause, {@code null} = wie im Plan. */
    public record Item(UUID planExerciseId, UUID exerciseId, int sets, Integer restSeconds) {}

    /**
     * @param programDayId Trainingstag, {@code null} ohne Programm
     * @param originalSeconds geschätzte Dauer des ganzen Plans
     * @param dropped weggelassene Übungen
     */
    public record Result(UUID id, UUID planId, String planName, UUID programDayId, String dayLabel, int budgetMinutes, int originalSeconds, int estimatedSeconds, int dropped, List<Item> exercises) {}

    /** Kürzt das heutige Training auf {@code minutes}; leer, wenn es nichts zu trainieren gibt. */
    @Transactional
    public Optional<Result> adapt(UUID ownerId, int minutes) {
        int budget = Math.max(MIN_MINUTES, Math.min(MAX_MINUTES, minutes));
        ZoneId zone = programs.zoneOf(ownerId, null);
        LocalDate today = clock.instant().atZone(zone).toLocalDate();
        Optional<WeeklyPlanSource.DueDay> due = programs.dueDay(ownerId, zone);
        UUID planId;
        UUID dayId = null;
        String label = null;
        if (due.isPresent() && due.get().programDayId() != null && due.get().planId() != null) {
            planId = due.get().planId();
            dayId = due.get().programDayId();
            label = due.get().label();
        } else {
            planId = suggestion.suggested(ownerId, zone).map(PlanReferences.PlanSummary::id).orElse(null);
        }
        Optional<PlanContent> content = plans.content(ownerId, planId);
        if (content.isEmpty() || content.get().exercises().isEmpty()) {
            return Optional.empty();
        }
        Map<UUID, ExerciseSummaryDto> exercises = library.visible(content.get().exercises().stream().map(PlanExerciseData::exerciseId).toList(), ownerId);
        List<PlanExerciseData> shortened = shorten(content.get().exercises(), exercises, budget * 60);
        List<Item> items = new ArrayList<>();
        Map<UUID, PlanExerciseData> originals = new LinkedHashMap<>();
        content.get().exercises().forEach(exercise -> originals.put(exercise.id(), exercise));
        for (PlanExerciseData exercise : shortened) {
            Integer rest = exercise.sets().isEmpty() ? null : exercise.sets().getFirst().restSeconds();
            Integer originalRest = originals.get(exercise.id()).sets().isEmpty() ? null : originals.get(exercise.id()).sets().getFirst().restSeconds();
            items.add(new Item(exercise.id(), exercise.exerciseId(), exercise.sets().size(), java.util.Objects.equals(rest, originalRest) ? null : rest));
        }
        int estimated = PlanDuration.estimate(shortened, PlanDuration.SECONDS_PER_SET);
        TodayWorkout today1 = todays.findAllByOwnerIdOrderByForDateAscIdAsc(ownerId).stream().filter(t -> t.getForDate().equals(today)).findFirst().orElse(null);
        boolean created = today1 == null;
        TodayWorkout entity = created ? new TodayWorkout(UUID.randomUUID(), ownerId) : today1;
        List<Map<String, Object>> wire = new ArrayList<>();
        for (Item item : items) {
            Map<String, Object> map = new LinkedHashMap<>();
            map.put("planExerciseId", item.planExerciseId().toString());
            map.put("sets", item.sets());
            map.put("restSeconds", item.restSeconds());
            wire.add(map);
        }
        entity.change(planId, dayId, today, budget, estimated, json.writeValueAsString(wire));
        TodayWorkout saved = todays.saveAndFlush(entity);
        changes.record(ownerId, ProgramReadHandlers.TodayWorkoutSyncHandler.ENTITY, saved.getId(), created ? SyncChangeKind.CREATED : SyncChangeKind.UPDATED, saved.getVersion());
        // Ältere Varianten gelten nicht mehr
        for (TodayWorkout old : todays.findAllByOwnerIdAndForDateLessThan(ownerId, today)) {
            todays.deleteByIdAndOwnerId(old.getId(), ownerId);
            changes.record(ownerId, ProgramReadHandlers.TodayWorkoutSyncHandler.ENTITY, old.getId(), SyncChangeKind.DELETED, old.getVersion() + 1);
        }
        return Optional.of(
            new Result(
                saved.getId(),
                planId,
                content.get().name(),
                dayId,
                label,
                budget,
                content.get().estimatedDurationSeconds(),
                estimated,
                content.get().exercises().size() - shortened.size(),
                List.copyOf(items)
            )
        );
    }

    /** Kürzung nach den Regeln oben; reine Funktion für Tests. */
    static List<PlanExerciseData> shorten(List<PlanExerciseData> plan, Map<UUID, ExerciseSummaryDto> exercises, int targetSeconds) {
        // Blöcke: einzelne Übung oder ganze Gruppe; Grundübungen zuerst (stabil)
        List<List<PlanExerciseData>> blocks = new ArrayList<>();
        for (PlanExerciseData exercise : plan) {
            if (exercise.groupId() != null && !blocks.isEmpty() && exercise.groupId().equals(blocks.getLast().getFirst().groupId())) {
                blocks.getLast().add(exercise);
            } else {
                blocks.add(new ArrayList<>(List.of(exercise)));
            }
        }
        List<List<PlanExerciseData>> ordered = new ArrayList<>();
        blocks.stream().filter(block -> compound(block, exercises)).forEach(ordered::add);
        blocks.stream().filter(block -> !compound(block, exercises)).forEach(ordered::add);
        List<PlanExerciseData> current = flatten(ordered);
        if (fits(current, targetSeconds)) {
            return current;
        }
        // Sätze kürzen: von hinten nach vorn je einen, bis Hälfte bzw. zwei erreicht
        boolean changed = true;
        while (changed && !fits(flatten(ordered), targetSeconds)) {
            changed = false;
            for (int b = ordered.size() - 1; b >= 0 && !fits(flatten(ordered), targetSeconds); b--) {
                List<PlanExerciseData> block = ordered.get(b);
                if (block.size() != 1 || block.getFirst().groupId() != null) {
                    continue;
                }
                PlanExerciseData exercise = block.getFirst();
                PlanExerciseData original = plan.stream().filter(p -> p.id().equals(exercise.id())).findFirst().orElse(exercise);
                int floor = Math.max(MIN_SETS, (rows(original.sets()) + 1) / 2);
                // Einseitig: ein Satzpaar links/rechts zählt als ein Satz und fällt ganz weg
                List<SetTemplateData> sets = exercise.sets();
                boolean pair = sets.size() >= 2 && "right".equals(sets.getLast().side()) && "left".equals(sets.get(sets.size() - 2).side());
                int step = pair ? 2 : 1;
                if (rows(sets) > floor) {
                    block.set(0, withSets(exercise, sets.subList(0, sets.size() - step)));
                    changed = true;
                }
            }
        }
        if (fits(flatten(ordered), targetSeconds)) {
            return flatten(ordered);
        }
        // Pausen kürzen
        for (List<PlanExerciseData> block : ordered) {
            if (block.size() != 1 || block.getFirst().groupId() != null) {
                continue;
            }
            PlanExerciseData exercise = block.getFirst();
            List<SetTemplateData> sets = exercise.sets().stream().map(TodayWorkoutService::shorterRest).toList();
            block.set(0, withSets(exercise, sets));
        }
        // Übungen von hinten weglassen, mindestens eine bleibt
        while (ordered.size() > 1 && !fits(flatten(ordered), targetSeconds)) {
            ordered.removeLast();
        }
        return flatten(ordered);
    }

    /** Sätze, ein Paar links/rechts als einer gezählt. */
    static int rows(List<SetTemplateData> sets) {
        int rows = 0;
        for (int i = 0; i < sets.size(); i++) {
            if ("left".equals(sets.get(i).side()) && i + 1 < sets.size() && "right".equals(sets.get(i + 1).side())) {
                i++;
            }
            rows++;
        }
        return rows;
    }

    private static boolean compound(List<PlanExerciseData> block, Map<UUID, ExerciseSummaryDto> exercises) {
        ExerciseSummaryDto first = exercises.get(block.getFirst().exerciseId());
        return first != null && first.movementPattern() != null && COMPOUND.contains(first.movementPattern());
    }

    private static boolean fits(List<PlanExerciseData> exercises, int targetSeconds) {
        return PlanDuration.estimate(exercises, PlanDuration.SECONDS_PER_SET) <= targetSeconds;
    }

    private static List<PlanExerciseData> flatten(List<List<PlanExerciseData>> blocks) {
        List<PlanExerciseData> result = new ArrayList<>();
        Set<UUID> seen = new HashSet<>();
        for (List<PlanExerciseData> block : blocks) {
            for (PlanExerciseData exercise : block) {
                if (seen.add(exercise.id())) {
                    result.add(exercise);
                }
            }
        }
        return result;
    }

    private static PlanExerciseData withSets(PlanExerciseData exercise, List<SetTemplateData> sets) {
        return new PlanExerciseData(exercise.id(), exercise.exerciseId(), exercise.trackingType(), exercise.params(), exercise.groupId(), exercise.groupType(), exercise.groupParams(), sets);
    }

    private static SetTemplateData shorterRest(SetTemplateData set) {
        Integer rest = set.restSeconds();
        if (rest == null || rest <= 90) {
            return set;
        }
        int shorter = Math.max(MIN_REST, (int) Math.round(rest * 0.75 / 5.0) * 5);
        return new SetTemplateData(set.weightKg(), set.reps(), set.durationSeconds(), set.distanceMeters(), set.rounds(), set.intensityValue(), set.intensityUnit(), set.side(), shorter);
    }
}
