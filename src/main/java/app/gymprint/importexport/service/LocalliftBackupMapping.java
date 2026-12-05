package app.gymprint.importexport.service;

import app.gymprint.exercise.domain.ExerciseSearchText;
import app.gymprint.exercise.service.LibraryMatcher;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;

/**
 * Bildet eine LOCALlift-Sicherung (Typen aus LOCALlift {@code src/types/*.ts}) auf die Abschnitte der Gymprint-Sicherung
 * ab (#95, ADR 0068). Die Datensätze haben die Felder des Exports, damit die Beiträge aus #94 sie wie eine
 * Gymprint-Sicherung prüfen und einlesen; ungültige Werte zählen dort als Konflikt.
 *
 * <ul>
 *   <li>IDs: UUID Version 5 aus {@code localift:<typ>:<id>} ({@link LocalliftIds}); Kind-IDs aus Eltern-ID und
 *       Position.
 *   <li>Übungen (MIG-02): Slug-ID bzw. LOCALlift-ID der Bibliothek, sonst Name oder Aliasname ({@link LibraryMatcher}),
 *       sonst eine eigene Übung mit abgebildeten Muskelgruppen ({@link LocalliftMuscles}). Platzhalter, die LOCALlift
 *       beim eigenen Import als „Importierte Übung“ angelegt hat, heißen wie in den Einheiten.
 *   <li>Gewichte: in kg mit einer Nachkommastelle. Die Einheit eines Satzes der Vorlage steht in der Vorlage; ein
 *       protokollierter Satz nimmt die Einheit der Vorlage seiner Übung im Plan, sonst {@code weightUnit} (Antwort aus
 *       der Vorschau), sonst die Einheit der Einstellungen (Fassung 2), sonst Pfund, wenn eine Vorlage Pfund nennt.
 *   <li>Einheiten ohne {@code completedAt}: Ende = letzter Satz, sonst Start plus {@code durationSeconds}, sonst Start;
 *       jeweils mit „Ende korrigiert“.
 * </ul>
 */
final class LocalliftBackupMapping {

    static final String PLACEHOLDER_NAME = "Importierte Übung";
    static final double KG_PER_LB = 0.45359237;

    private static final List<String> EQUIPMENT = List.of("barbell", "dumbbell", "machine", "bodyweight", "cable", "other");
    private static final List<String> REPS_TYPES = List.of("reps_weight", "reps_bodyweight", "reps_assisted");
    private static final List<String> PLAN_TAGS = List.of(
        "strength",
        "hypertrophy",
        "endurance",
        "mobility",
        "full_body",
        "upper_body",
        "lower_body",
        "push",
        "pull",
        "legs"
    );
    /** Deutsche Tags aus LOCALlift → Plan-Tags; die englischen Tags gleichen Namens passen von selbst. */
    private static final Map<String, String> GERMAN_TAGS = Map.of(
        "kraft", "strength",
        "hypertrophie", "hypertrophy",
        "ausdauer", "endurance",
        "mobilitaet", "mobility",
        "ganzkoerper", "full_body",
        "oberkoerper", "upper_body",
        "unterkoerper", "lower_body",
        "beine", "legs"
    );
    private static final Map<String, String> MEALS = Map.of("fruehstueck", "breakfast", "mittagessen", "lunch", "abendessen", "dinner", "snack", "snack");
    private static final DateTimeFormatter TIME = DateTimeFormatter.ofPattern("HH:mm");

    /** Übung, auf die ein LOCALlift-Verweis zeigt. */
    private record Target(UUID id, String name, String trackingType, boolean library) {}

    private final Map<String, Object> root;
    private final int version;
    private final LibraryMatcher library;
    private final String settingsUnit;
    private final boolean poundsFound;
    private final String defaultUnit;

    private final Map<String, Map<String, Object>> definitions = new LinkedHashMap<>();
    private final Map<String, List<String>> sessionNames = new HashMap<>();
    private final Map<String, Target> targets = new LinkedHashMap<>();
    private final List<Map<String, Object>> ownExercises = new ArrayList<>();
    private final Map<String, Map<String, Object>> plansById = new HashMap<>();

    LocalliftBackupMapping(Map<String, Object> root, int version, LibraryMatcher library, String weightUnit) {
        this.root = root;
        this.version = version;
        this.library = library;
        Map<String, Object> settings = version >= 2 ? map(root.get("settings")) : Map.of();
        this.settingsUnit = unit(settings.get("weightUnit"));
        boolean templatePounds = list(root.get("plans"))
            .stream()
            .flatMap(plan -> list(map(plan).get("exercises")).stream())
            .flatMap(exercise -> list(map(exercise).get("sets")).stream())
            .anyMatch(set -> "lb".equals(unit(map(set).get("weightUnit"))));
        this.poundsFound = templatePounds || "lb".equals(settingsUnit);
        this.defaultUnit = Objects.requireNonNullElse(weightUnit, Objects.requireNonNullElse(settingsUnit, templatePounds ? "lb" : "kg"));
    }

    /** Angaben für die Vorschau; erst nach {@link #sections()} vollständig. */
    ImportSummaryDto.SourceDto details() {
        List<String> missing = version >= 2 ? List.of() : List.of("settings", "nutrition");
        List<String> notices = new ArrayList<>();
        if (version >= 2 && !list(root.get("nutritionDays")).isEmpty()) {
            notices.add("nutrition-utc-date");
        }
        long matched = targets.values().stream().filter(Target::library).count();
        return new ImportSummaryDto.SourceDto(version, missing, matched, defaultUnit, poundsFound, notices);
    }

    /** Abschnitt → Typ → Datensätze im Format der Gymprint-Sicherung. */
    Map<String, Map<String, List<Map<String, Object>>>> sections() {
        for (Object raw : list(root.get("exercises"))) {
            Map<String, Object> exercise = map(raw);
            String id = text(exercise.get("id"));
            if (id != null) {
                definitions.putIfAbsent(id, exercise);
            }
        }
        for (Object raw : list(root.get("sessions"))) {
            for (Object item : list(map(raw).get("exercises"))) {
                Map<String, Object> exercise = map(item);
                String id = text(exercise.get("exerciseId"));
                String name = trimmed(exercise.get("exerciseName"), Integer.MAX_VALUE);
                if (id != null && name != null && !isPlaceholderName(name)) {
                    sessionNames.computeIfAbsent(id, key -> new ArrayList<>()).add(name);
                }
            }
        }
        Map<String, Map<String, List<Map<String, Object>>>> sections = new LinkedHashMap<>();
        // Alle Übungen der Datei kommen herüber, auch unbenutzte eigene
        definitions.keySet().forEach(this::target);
        List<Map<String, Object>> plans = plans();
        List<Map<String, Object>> sessions = sessions();
        put(sections, "exercises", "exercise", ownExercises);
        put(sections, "plans", "plan", plans);
        put(sections, "workouts", "session", sessions);
        if (version >= 2) {
            nutrition(sections);
            Map<String, Object> settings = map(root.get("settings"));
            if (!settings.isEmpty()) {
                put(sections, "settings", "settings", List.of(settings(settings)));
            }
        }
        return sections;
    }

    private static void put(Map<String, Map<String, List<Map<String, Object>>>> sections, String section, String type, List<Map<String, Object>> records) {
        if (!records.isEmpty()) {
            sections.computeIfAbsent(section, key -> new LinkedHashMap<>()).put(type, List.copyOf(records));
        }
    }

    // --- Übungen ---------------------------------------------------------------------------------------------------

    private Target target(String localiftId) {
        Target known = targets.get(localiftId);
        if (known != null) {
            return known;
        }
        Map<String, Object> definition = definitions.getOrDefault(localiftId, Map.of());
        String definedName = trimmed(definition.get("name"), Integer.MAX_VALUE);
        boolean placeholder = definedName == null || isPlaceholder(definition);
        List<String> names = new ArrayList<>();
        if (!placeholder) {
            names.add(definedName);
        }
        names.addAll(sessionNames.getOrDefault(localiftId, List.of()));
        Optional<LibraryMatcher.Match> match = library.byId(localiftId).or(() -> library.byNames(names));
        Target target;
        if (match.isPresent()) {
            LibraryMatcher.Match found = match.get();
            target = new Target(found.id(), found.nameDe(), repsType(found.defaultTrackingType(), found.trackingTypes()), true);
        } else {
            String name = names.isEmpty() ? PLACEHOLDER_NAME + " (" + localiftId + ")" : names.getFirst();
            name = cut(name, 120);
            UUID id = LocalliftIds.of("exercise", localiftId);
            Map<String, Object> record = ownExercise(id, name, placeholder ? Map.of() : definition);
            ownExercises.add(record);
            target = new Target(id, name, (String) record.get("defaultTrackingType"), false);
        }
        targets.put(localiftId, target);
        return target;
    }

    /** Eigene Übung im Format des Abschnitts {@code exercises}. */
    private static Map<String, Object> ownExercise(UUID id, String name, Map<String, Object> definition) {
        List<String> muscles = LocalliftMuscles.muscles(list(definition.get("muscleGroups")));
        String equipment = definition.get("equipment") instanceof String value && EQUIPMENT.contains(value) ? value : "other";
        String description = trimmed(definition.get("description"), 4000);
        String tracking = "bodyweight".equals(equipment) ? "reps_bodyweight" : "reps_weight";
        Map<String, Object> record = new LinkedHashMap<>();
        record.put("id", id.toString());
        record.put("nameDe", name);
        record.put("nameEn", name);
        record.put("descriptionDe", description);
        record.put("descriptionEn", description);
        record.put("aliases", List.of());
        record.put("category", LocalliftMuscles.category(definition.get("category"), muscles));
        record.put("movementPattern", LocalliftMuscles.movementPattern(muscles));
        record.put("equipment", equipment);
        record.put("muscleGroups", muscles);
        record.put("difficulty", null);
        record.put("defaultTrackingType", tracking);
        record.put("trackingTypes", List.of(tracking));
        record.put("unilateral", false);
        record.put("visibility", "private");
        record.put("reviewStatus", "unreviewed");
        return record;
    }

    /** Platzhalter aus dem Import in LOCALlift ({@code SettingsProvider.importBackup}). */
    private static boolean isPlaceholder(Map<String, Object> definition) {
        String name = text(definition.get("name"));
        return (name != null && isPlaceholderName(name)) || ("Import".equals(definition.get("category")) && "other".equals(definition.get("equipment")) && list(definition.get("muscleGroups")).isEmpty());
    }

    private static boolean isPlaceholderName(String name) {
        return ExerciseSearchText.normalize(name).equals(ExerciseSearchText.normalize(PLACEHOLDER_NAME));
    }

    /** LOCALlift kannte nur Wiederholungen: die passende Wiederholungsart der Übung, sonst {@code reps_weight}. */
    private static String repsType(String defaultType, List<String> types) {
        List<String> candidates = new ArrayList<>();
        candidates.add(defaultType);
        candidates.addAll(types == null ? List.of() : types);
        return candidates.stream().filter(Objects::nonNull).filter(REPS_TYPES::contains).findFirst().orElse("reps_weight");
    }

    // --- Pläne -----------------------------------------------------------------------------------------------------

    private List<Map<String, Object>> plans() {
        List<Map<String, Object>> result = new ArrayList<>();
        Set<UUID> seen = new LinkedHashSet<>();
        for (Object raw : list(root.get("plans"))) {
            Map<String, Object> plan = map(raw);
            String localiftId = text(plan.get("id"));
            if (localiftId == null) {
                continue;
            }
            UUID id = LocalliftIds.of("plan", localiftId);
            if (!seen.add(id)) {
                continue;
            }
            plansById.put(localiftId, plan);
            Map<String, Object> record = new LinkedHashMap<>();
            record.put("id", id.toString());
            record.put("name", Objects.requireNonNullElse(trimmed(plan.get("name"), 100), "Plan"));
            record.put("description", trimmed(plan.get("description"), 2000));
            record.put("tags", tags(plan.get("tags")));
            record.put("origin", "imported");
            record.put("archived", false);
            record.put("estimatedDurationSeconds", null);
            List<Map<String, Object>> exercises = new ArrayList<>();
            List<Map<String, Object>> items = planExercises(plan);
            for (int i = 0; i < items.size(); i++) {
                Map<String, Object> item = items.get(i);
                String exerciseId = text(item.get("exerciseId"));
                if (exerciseId == null) {
                    continue;
                }
                Target target = target(exerciseId);
                String childKey = Objects.requireNonNullElse(text(item.get("id")), "#" + i);
                Map<String, Object> exercise = new LinkedHashMap<>();
                exercise.put("id", LocalliftIds.of("plan-exercise", localiftId + "/" + childKey).toString());
                exercise.put("exerciseId", target.id().toString());
                exercise.put("trackingType", target.trackingType());
                List<Map<String, Object>> sets = new ArrayList<>();
                for (Object set : list(item.get("sets"))) {
                    sets.add(templateSet(map(set), target.trackingType()));
                }
                exercise.put("sets", sets);
                exercises.add(exercise);
            }
            record.put("exercises", exercises);
            result.add(record);
        }
        return result;
    }

    private static List<Map<String, Object>> planExercises(Map<String, Object> plan) {
        List<Map<String, Object>> items = new ArrayList<>();
        for (Object raw : list(plan.get("exercises"))) {
            items.add(map(raw));
        }
        List<Map<String, Object>> sorted = new ArrayList<>(items);
        sorted.sort(Comparator.comparingDouble(item -> item.get("order") instanceof Number number ? number.doubleValue() : items.indexOf(item)));
        return sorted;
    }

    private Map<String, Object> templateSet(Map<String, Object> set, String trackingType) {
        Map<String, Object> result = new LinkedHashMap<>();
        Double kg = kg(set.get("weight"), Objects.requireNonNullElse(unit(set.get("weightUnit")), defaultUnit));
        if (kg != null && kg > 0) {
            result.put("weightKg", kg);
        }
        Integer reps = whole(set.get("reps"), 1000);
        if (reps != null) {
            result.put("reps", reps);
        }
        Integer rest = whole(set.get("restSeconds"), 3600);
        if (rest != null) {
            result.put("restSeconds", rest);
        }
        return result;
    }

    private static List<String> tags(Object value) {
        Set<String> known = new LinkedHashSet<>();
        for (Object tag : list(value)) {
            if (tag instanceof String text) {
                String key = ExerciseSearchText.normalize(text).replace(' ', '_');
                known.add(GERMAN_TAGS.getOrDefault(key.replace("_", ""), key));
            }
        }
        return PLAN_TAGS.stream().filter(known::contains).toList();
    }

    // --- Einheiten -------------------------------------------------------------------------------------------------

    private List<Map<String, Object>> sessions() {
        List<Map<String, Object>> result = new ArrayList<>();
        Set<UUID> seen = new LinkedHashSet<>();
        int index = 0;
        for (Object raw : list(root.get("sessions"))) {
            Map<String, Object> session = map(raw);
            String localiftId = Objects.requireNonNullElse(text(session.get("id")), "#" + index + "/" + session.get("startedAt"));
            index++;
            UUID id = LocalliftIds.of("session", localiftId);
            if (!seen.add(id)) {
                continue;
            }
            String planId = text(session.get("planId"));
            Map<String, Object> plan = planId == null ? null : plansById.get(planId);
            Object startedAt = instant(session.get("startedAt"));
            List<Map<String, Object>> exercises = new ArrayList<>();
            Instant lastSet = null;
            List<Object> items = list(session.get("exercises"));
            for (int i = 0; i < items.size(); i++) {
                Map<String, Object> item = map(items.get(i));
                String exerciseId = text(item.get("exerciseId"));
                if (exerciseId == null) {
                    continue;
                }
                Target target = target(exerciseId);
                String childKey = localiftId + "/" + i;
                Map<String, Object> exercise = new LinkedHashMap<>();
                exercise.put("id", LocalliftIds.of("session-exercise", childKey).toString());
                exercise.put("exerciseId", target.id().toString());
                exercise.put("exerciseName", cut(Objects.requireNonNullElse(trimmed(item.get("exerciseName"), 200), target.name()), 200));
                exercise.put("trackingType", target.trackingType());
                List<Map<String, Object>> templates = templates(plan, exerciseId);
                List<Map<String, Object>> sets = new ArrayList<>();
                List<Object> logged = list(item.get("loggedSets"));
                for (int j = 0; j < logged.size(); j++) {
                    Map<String, Object> set = map(logged.get(j));
                    String unit = templates.isEmpty() ? defaultUnit : Objects.requireNonNullElse(unit(templates.get(Math.min(j, templates.size() - 1)).get("weightUnit")), defaultUnit);
                    Double kg = kg(set.get("weight"), unit);
                    if (kg != null && kg == 0 && !"reps_weight".equals(target.trackingType())) {
                        kg = null;
                    }
                    Object completedAt = instant(set.get("completedAt"));
                    if (completedAt instanceof String text) {
                        Instant time = Instant.parse(text);
                        lastSet = lastSet == null || time.isAfter(lastSet) ? time : lastSet;
                    }
                    Map<String, Object> record = new LinkedHashMap<>();
                    record.put("id", LocalliftIds.of("set", childKey + "/" + j).toString());
                    record.put("position", j);
                    record.put("setType", "normal");
                    record.put("weightKg", kg);
                    record.put("reps", whole(set.get("reps"), 1000));
                    record.put("inputMethod", "tap");
                    record.put("completedAt", completedAt);
                    sets.add(record);
                }
                exercise.put("sets", sets);
                exercises.add(exercise);
            }
            Map<String, Object> record = new LinkedHashMap<>();
            record.put("id", id.toString());
            record.put("planId", plan == null ? null : LocalliftIds.of("plan", planId).toString());
            record.put("planName", trimmed(session.get("planName"), 100));
            record.put("startedAt", startedAt);
            end(record, session, startedAt, lastSet);
            record.put("origin", "imported");
            record.put("exercises", exercises);
            result.add(record);
        }
        return result;
    }

    /** Ende der Einheit; ohne {@code completedAt} korrigiert aus dem letzten Satz bzw. der Dauer. */
    private static void end(Map<String, Object> record, Map<String, Object> session, Object startedAt, Instant lastSet) {
        Object completedAt = instant(session.get("completedAt"));
        if (completedAt instanceof String && !(startedAt instanceof String start && Instant.parse((String) completedAt).isBefore(Instant.parse(start)))) {
            record.put("endedAt", completedAt);
            record.put("endCorrected", false);
            return;
        }
        if (!(startedAt instanceof String start)) {
            // Ungültiger Start: der Beitrag zählt die Einheit als Konflikt
            record.put("endedAt", completedAt);
            record.put("endCorrected", true);
            return;
        }
        Instant begin = Instant.parse(start);
        Instant end = lastSet;
        Integer duration = whole(session.get("durationSeconds"), Integer.MAX_VALUE);
        if (end == null && duration != null) {
            end = begin.plusSeconds(duration);
        }
        if (end == null || end.isBefore(begin)) {
            end = begin;
        }
        record.put("endedAt", end.toString());
        record.put("endCorrected", true);
    }

    /** Satzvorlagen der Übung im Plan der Einheit (für die Gewichtseinheit). */
    private static List<Map<String, Object>> templates(Map<String, Object> plan, String exerciseId) {
        if (plan == null) {
            return List.of();
        }
        for (Map<String, Object> item : planExercises(plan)) {
            if (exerciseId.equals(item.get("exerciseId"))) {
                List<Map<String, Object>> sets = new ArrayList<>();
                list(item.get("sets")).forEach(set -> sets.add(map(set)));
                return sets;
            }
        }
        return List.of();
    }

    // --- Ernährung und Einstellungen -------------------------------------------------------------------------------

    private void nutrition(Map<String, Map<String, List<Map<String, Object>>>> sections) {
        Map<String, Object> goals = map(root.get("nutritionGoals"));
        if (!goals.isEmpty()) {
            Map<String, Object> record = new LinkedHashMap<>();
            record.put("kcal", whole(goals.get("calories"), Integer.MAX_VALUE));
            record.put("proteinG", whole(goals.get("protein"), Integer.MAX_VALUE));
            record.put("carbsG", whole(goals.get("carbs"), Integer.MAX_VALUE));
            record.put("fatG", whole(goals.get("fat"), Integer.MAX_VALUE));
            record.put("waterMl", whole(goals.get("waterMl"), Integer.MAX_VALUE));
            if (!record.containsValue(null)) {
                put(sections, "nutrition", "goals", List.of(record));
            }
        }
        List<Map<String, Object>> days = new ArrayList<>();
        List<Map<String, Object>> entries = new ArrayList<>();
        Set<String> dates = new LinkedHashSet<>();
        for (Object raw : list(root.get("nutritionDays"))) {
            Map<String, Object> day = map(raw);
            // LOCALlift speichert das UTC-Datum; es wird unverändert übernommen (Hinweis in der Vorschau)
            String date = date(day.get("date"));
            if (date == null || !dates.add(date)) {
                continue;
            }
            Map<String, Object> dayRecord = new LinkedHashMap<>();
            dayRecord.put("date", date);
            dayRecord.put("waterMl", Objects.requireNonNullElse(whole(day.get("waterMl"), Integer.MAX_VALUE), 0));
            dayRecord.put("goals", null);
            days.add(dayRecord);
            List<Object> items = list(day.get("entries"));
            for (int i = 0; i < items.size(); i++) {
                Map<String, Object> entry = map(items.get(i));
                String key = Objects.requireNonNullElse(text(entry.get("id")), date + "/" + i);
                Map<String, Object> record = new LinkedHashMap<>();
                record.put("id", LocalliftIds.of("food-entry", key).toString());
                record.put("date", date);
                record.put("name", trimmed(entry.get("name"), 80));
                record.put("kcal", whole(entry.get("calories"), Integer.MAX_VALUE));
                record.put("proteinG", grams(entry.get("protein")));
                record.put("carbsG", grams(entry.get("carbs")));
                record.put("fatG", grams(entry.get("fat")));
                record.put("meal", MEALS.getOrDefault(LocalliftMuscles.key(text(entry.get("mealType"))), "snack"));
                Object eatenAt = instant(entry.get("loggedAt"));
                record.put("eatenAt", eatenAt instanceof String ? eatenAt : null);
                record.put("favorite", false);
                entries.add(record);
            }
        }
        put(sections, "nutrition", "day", days);
        put(sections, "nutrition", "entry", entries);
    }

    /** Einstellungen (MIG-04): Einheit, Sprache, Design, Erinnerung; die KI-Einstellungen gelten nur für LOCALlift. */
    private Map<String, Object> settings(Map<String, Object> settings) {
        Map<String, Object> record = new LinkedHashMap<>();
        record.put("weightUnit", settingsUnit);
        record.put("theme", settings.get("theme") instanceof String theme && List.of("dark", "light").contains(theme) ? theme : null);
        record.put("language", settings.get("language") instanceof String language && List.of("de", "en").contains(language) ? language : null);
        for (String field : List.of("reduceMotion", "weekStart", "aiEnabled", "logEffort", "logNote", "undoSeconds")) {
            record.put(field, null);
        }
        record.put("reminderEnabled", settings.get("reminderEnabled") instanceof Boolean enabled ? enabled : null);
        record.put("reminderTime", time(settings.get("reminderTime")));
        record.put("reminderDays", days(settings.get("reminderDays")));
        record.put("notifyPlanProposal", null);
        record.put("notifyProposalExpiring", null);
        record.put("notifyCoachAnswer", null);
        record.put("singleKeyShortcuts", null);
        return record;
    }

    /** Wochentage Montag bis Sonntag als Bitmaske (Bit 0 = Montag), wie in LOCALlift {@code reminderDays}. */
    private static Integer days(Object value) {
        List<Object> days = list(value);
        if (days.size() != 7) {
            return null;
        }
        int mask = 0;
        for (int i = 0; i < 7; i++) {
            if (Boolean.TRUE.equals(days.get(i))) {
                mask |= 1 << i;
            }
        }
        return mask;
    }

    // --- Werte -----------------------------------------------------------------------------------------------------

    /** {@code kg} oder {@code lb} (LOCALlift: {@code lbs}); sonst {@code null}. */
    private static String unit(Object value) {
        if ("lbs".equals(value) || "lb".equals(value)) {
            return "lb";
        }
        return "kg".equals(value) ? "kg" : null;
    }

    /** Gewicht in kg mit einer Nachkommastelle; negative oder ungültige Werte fallen weg. */
    static Double kg(Object value, String unit) {
        if (!(value instanceof Number number) || !Double.isFinite(number.doubleValue()) || number.doubleValue() < 0) {
            return null;
        }
        double kg = "lb".equals(unit) ? number.doubleValue() * KG_PER_LB : number.doubleValue();
        return Math.min(1000, BigDecimal.valueOf(kg).setScale(1, RoundingMode.HALF_UP).doubleValue());
    }

    private static Integer whole(Object value, int max) {
        if (!(value instanceof Number number) || !Double.isFinite(number.doubleValue()) || number.doubleValue() < 0) {
            return null;
        }
        return (int) Math.min(max, Math.round(number.doubleValue()));
    }

    private static Double grams(Object value) {
        if (!(value instanceof Number number) || !Double.isFinite(number.doubleValue()) || number.doubleValue() < 0) {
            return null;
        }
        return BigDecimal.valueOf(number.doubleValue()).setScale(1, RoundingMode.HALF_UP).doubleValue();
    }

    /** Zeitpunkt in der Form, in der Gymprint ihn ausgibt; ungültige Texte bleiben, damit der Beitrag sie ablehnt. */
    private static Object instant(Object value) {
        if (!(value instanceof String text)) {
            return null;
        }
        try {
            return Instant.parse(text).toString();
        } catch (DateTimeParseException e) {
            return text;
        }
    }

    private static String date(Object value) {
        if (!(value instanceof String text)) {
            return null;
        }
        try {
            return LocalDate.parse(text).toString();
        } catch (DateTimeParseException e) {
            return null;
        }
    }

    private static String time(Object value) {
        if (!(value instanceof String text)) {
            return null;
        }
        try {
            return LocalTime.parse(text, TIME).format(TIME);
        } catch (DateTimeParseException e) {
            return null;
        }
    }

    private static String text(Object value) {
        return value instanceof String text && !text.isBlank() ? text : null;
    }

    private static String trimmed(Object value, int max) {
        String text = text(value);
        return text == null ? null : cut(text.strip(), max);
    }

    private static String cut(String text, int max) {
        return text.length() <= max ? text : text.substring(0, max).strip();
    }

    @SuppressWarnings("unchecked")
    private static Map<String, Object> map(Object value) {
        if (value == null) {
            return Map.of();
        }
        if (!(value instanceof Map<?, ?> map)) {
            throw ImportErrors.invalid();
        }
        return (Map<String, Object>) map;
    }

    @SuppressWarnings("unchecked")
    private static List<Object> list(Object value) {
        if (value == null) {
            return List.of();
        }
        if (!(value instanceof List<?> list)) {
            throw ImportErrors.invalid();
        }
        return (List<Object>) list;
    }
}
