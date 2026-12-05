package app.gymprint.ai.tool;

import app.gymprint.ai.anonymization.AiRun;
import app.gymprint.ai.anonymization.HealthRestriction;
import app.gymprint.exercise.service.ExerciseLibraryService;
import app.gymprint.exercise.service.ExerciseSummaryDto;
import app.gymprint.profile.service.ProfileService;
import app.gymprint.profile.service.ProfileService.CoachProfile;
import app.gymprint.profile.service.ProfileService.HealthData;
import app.gymprint.workout.domain.PersonalRecord;
import app.gymprint.workout.service.PersonalRecordService;
import app.gymprint.workout.service.WorkoutMetrics;
import java.math.RoundingMode;
import java.time.DayOfWeek;
import java.util.ArrayList;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;

/**
 * {@code get_fitness_profile} (#105, docs/02 §3.7.5): Ziel, Erfahrung, Verfügbarkeit, bekannte Bestwerte (ergänzt um
 * das geschätzte Maximum aus der Historie, FA-FIT-06), Vorlieben und aktive Notizen (maskiert). Gesundheitsangaben nur
 * mit Einwilligung und vergröbert nach docs/02 §3.7.16: Altersgruppe statt Geburtsjahr, ganze Kilogramm, Körperfett
 * ganzzahlig, Einschränkungen als normierte Kategorie ohne Seite und ohne Freitext. Das Geschlecht geht nie hinaus.
 * Fehlende Angaben nennt {@code missing}, damit der Trainer sagen kann, was den Plan verbessern würde (FA-FIT-01).
 */
@Component
@Order(85)
class GetFitnessProfileTool implements CoachTool {

    private static final String SCHEMA = ToolSchema.object().toJson();

    private static final Map<String, HealthRestriction> AREAS = Map.ofEntries(
        Map.entry("neck", HealthRestriction.NECK),
        Map.entry("shoulder_left", HealthRestriction.SHOULDER),
        Map.entry("shoulder_right", HealthRestriction.SHOULDER),
        Map.entry("elbow", HealthRestriction.ELBOW),
        Map.entry("wrist", HealthRestriction.WRIST),
        Map.entry("upper_back", HealthRestriction.UPPER_BACK),
        Map.entry("lower_back", HealthRestriction.LOWER_BACK),
        Map.entry("hip", HealthRestriction.HIP),
        Map.entry("knee_left", HealthRestriction.KNEE),
        Map.entry("knee_right", HealthRestriction.KNEE),
        Map.entry("ankle", HealthRestriction.ANKLE),
        Map.entry("cardiovascular", HealthRestriction.CARDIOVASCULAR)
    );

    private final ProfileService profiles;
    private final PersonalRecordService records;
    private final ExerciseLibraryService library;
    private final ExerciseRefs refs;

    GetFitnessProfileTool(ProfileService profiles, PersonalRecordService records, ExerciseLibraryService library, ExerciseRefs refs) {
        this.profiles = profiles;
        this.records = records;
        this.library = library;
        this.refs = refs;
    }

    @Override
    public String name() {
        return ToolRegistry.FITNESS_PROFILE_TOOL;
    }

    @Override
    public String description() {
        return (
            "Reads the user's fitness profile: goals, experience, availability, known best lifts, exercise preferences and training notes; " +
            "body data and limitations only if the user consented. Never use excluded exercises."
        );
    }

    @Override
    public String inputSchema() {
        return SCHEMA;
    }

    @Override
    public ToolResult call(ToolRequest request) {
        AiRun run = request.run();
        CoachProfile profile = profiles.coachProfile(request.ownerId());
        List<String> missing = new ArrayList<>();
        Map<String, Object> result = new LinkedHashMap<>();

        Map<String, Object> goal = new LinkedHashMap<>();
        put(goal, "main", profile.mainGoal(), missing, "goal");
        if (profile.secondaryGoal() != null) {
            goal.put("secondary", profile.secondaryGoal());
        }
        result.put("goal", goal);

        Map<String, Object> experience = new LinkedHashMap<>();
        put(experience, "level", profile.experience(), missing, "experience");
        if (profile.trainingYears() != null) {
            experience.put("trainingYears", profile.trainingYears());
        }
        result.put("experience", experience);

        Map<String, Object> availability = new LinkedHashMap<>();
        put(availability, "daysPerWeek", profile.daysPerWeek(), missing, "daysPerWeek");
        if (!profile.preferredWeekdays().isEmpty()) {
            availability.put("preferredWeekdays", profile.preferredWeekdays().stream().map(DayOfWeek::name).map(day -> day.toLowerCase(Locale.ROOT)).toList());
        }
        put(availability, "sessionMinutes", profile.sessionMinutes(), missing, "sessionMinutes");
        result.put("availability", availability);

        Map<String, Object> lifts = new LinkedHashMap<>();
        Map<UUID, String> baseLifts = new LinkedHashMap<>();
        for (String slug : List.of("ex-squat", "ex-bench-press", "ex-deadlift", "ex-barbell-shoulder-press")) {
            library.listedBySlug(slug).ifPresent(exercise -> baseLifts.put(exercise.id(), slug));
        }
        profile.knownMaxes().forEach((slug, kg) -> lifts.put(slug, Map.of("knownMaxKg", Math.round(kg))));
        for (PersonalRecord record : records.of(request.ownerId())) {
            String slug = baseLifts.get(record.getExerciseId());
            if (slug != null && WorkoutMetrics.RecordKind.ESTIMATED_MAX.wire().equals(record.getKind())) {
                @SuppressWarnings("unchecked")
                Map<String, Object> lift = new LinkedHashMap<>((Map<String, Object>) lifts.getOrDefault(slug, Map.of()));
                lift.put("estimatedMaxFromHistoryKg", record.getValue().setScale(0, RoundingMode.HALF_UP).longValue());
                lifts.put(slug, lift);
            }
        }
        if (!lifts.isEmpty()) {
            result.put("bestLifts", lifts);
        }

        Map<String, Object> preferences = new LinkedHashMap<>();
        exercises(preferences, "favorite", profile.favoriteExercises(), request);
        exercises(preferences, "disliked", profile.dislikedExercises(), request);
        exercises(preferences, "excluded", profile.excludedExercises(), request);
        result.put("exercisePreferences", preferences);

        if (!profile.notes().isEmpty()) {
            result.put("notes", profile.notes().stream().map(run::text).toList());
        }

        result.put("healthConsent", profile.health().isPresent());
        profile.health().ifPresent(health -> result.put("health", health(health, run, missing)));
        if (profile.health().isEmpty()) {
            result.put("healthHint", "The user has not consented to sharing body data and limitations. Do not ask for them in detail and do not guess.");
        }
        result.put("missing", missing);
        result.put("rules", "Never use excluded exercises. Prefer favorites, avoid disliked ones. No diagnoses.");
        return ToolResult.ok(result);
    }

    private static void put(Map<String, Object> target, String key, Object value, List<String> missing, String name) {
        if (value == null) {
            missing.add(name);
        } else {
            target.put(key, value);
        }
    }

    private void exercises(Map<String, Object> target, String key, Collection<UUID> ids, ToolRequest request) {
        if (ids.isEmpty()) {
            return;
        }
        Map<UUID, ExerciseSummaryDto> visible = refs.visible(ids, request.ownerId());
        List<Map<String, Object>> items = new ArrayList<>();
        for (UUID id : ids) {
            ExerciseSummaryDto exercise = visible.get(id);
            if (exercise != null) {
                Map<String, Object> item = new LinkedHashMap<>();
                item.put("id", refs.id(exercise, request.run()));
                item.put("name", ExerciseRefs.name(exercise, request.language()));
                items.add(item);
            }
        }
        target.put(key, items);
    }

    private static Map<String, Object> health(HealthData health, AiRun run, List<String> missing) {
        Map<String, Object> result = new LinkedHashMap<>();
        if (health.birthYear() != null) {
            result.put("ageGroup", run.ageGroup(health.birthYear()));
        } else {
            missing.add("age");
        }
        if (health.heightCm() != null) {
            result.put("heightCm", health.heightCm());
        }
        if (health.weightKg() != null) {
            result.put("bodyWeightKg", run.bodyWeightKg(health.weightKg()));
            result.put("weighed", run.relativeDate(health.weighedOn()));
        } else {
            missing.add("bodyWeight");
        }
        if (health.bodyFatPct() != null) {
            result.put("bodyFatPercent", health.bodyFatPct().setScale(0, RoundingMode.HALF_UP).intValue());
        }
        Set<HealthRestriction> restrictions = new LinkedHashSet<>();
        health.bodyAreas().forEach(area -> {
            HealthRestriction restriction = AREAS.get(area);
            if (restriction != null) {
                restrictions.add(restriction);
            }
        });
        result.put("restrictions", run.health(restrictions));
        result.put("avoidMovements", health.avoidedMovements());
        return result;
    }
}
