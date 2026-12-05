package app.gymprint.ai.tool;

import app.gymprint.exercise.service.ExerciseSummaryDto;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.function.Predicate;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Collectors;
import tools.jackson.core.JacksonException;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Planerzeugung in einem Schritt (#100, docs/02 §3.7.4, Port von LOCALlift {@code src/ai/plan-generator.ts}), ohne
 * Datenbank und Modell, damit jede Regel für sich testbar ist:
 *
 * <ol>
 *   <li>{@link #resolve}: Zielmuskeln (genannt oder über Splits, Push = Brust, Schultern, Trizeps), Equipment, Niveau,
 *       Fokus und Anzahl aus dem Ziel des Modells und der Originalnachricht.
 *   <li>{@link #select}: Bibliothek vorfiltern und auf höchstens {@code maxCandidates} begrenzen, ausgewogen je
 *       Zielmuskel.
 *   <li>{@link #slots}: Positionen reihum einer Zielmuskelgruppe zuordnen, nur Übungen mit dieser Hauptmuskelgruppe;
 *       die erste Position einer großen Gruppe bekommt eine Grundübung, die übrigen Isolationsübungen. Grundübungen
 *       stehen vorn und haben weniger Wiederholungen und längere Pausen (FR-07).
 *   <li>{@link #schema} und {@link #prompt}: ein Modellaufruf, dessen Ausgabe auf erlaubte IDs und Bereiche beschränkt
 *       ist.
 *   <li>{@link #check}: Nachprüfung jeder Ausgabe; {@link #fallback} baut den Plan deterministisch, wenn auch der
 *       zweite Versuch nicht passt.
 * </ol>
 */
final class PlanGenerator {

    static final int MIN_EXERCISES = 3;
    static final int MAX_EXERCISES = 8;
    static final int DEFAULT_EXERCISES = 5;
    static final int MIN_SETS = 2;
    static final int MAX_SETS = 5;
    static final int DEFAULT_SETS = 3;

    /** Allgemein verbreitete Geräte, wenn kein Gym gesetzt ist (E-24). */
    static final Set<String> COMMON_EQUIPMENT = Set.of("barbell", "ez_bar", "dumbbell", "kettlebell", "cable", "machine", "bodyweight", "pull_up_bar", "band");

    /** Bewegungsmuster von Grundübungen (mehrgelenkig); alle übrigen gelten als Isolation. */
    static final Set<String> COMPOUND_PATTERNS = Set.of("horizontal_press", "vertical_press", "horizontal_pull", "vertical_pull", "squat", "lunge", "hinge", "olympic_lift", "carry");

    private static final List<TargetMuscle> FULL_BODY = List.of(TargetMuscle.LEGS, TargetMuscle.CHEST, TargetMuscle.BACK, TargetMuscle.SHOULDERS, TargetMuscle.ABS);

    /** Splits in derselben Reihenfolge wie {@link PlanRequests#SPLITS}, dazu Arme. */
    private static final List<Map.Entry<Pattern, List<TargetMuscle>>> SPLIT_MUSCLES = List.of(
        Map.entry(PlanRequests.SPLITS.get(0), List.of(TargetMuscle.CHEST, TargetMuscle.SHOULDERS, TargetMuscle.TRICEPS)),
        Map.entry(PlanRequests.SPLITS.get(1), List.of(TargetMuscle.BACK, TargetMuscle.BICEPS)),
        Map.entry(PlanRequests.SPLITS.get(2), List.of(TargetMuscle.LEGS, TargetMuscle.GLUTES)),
        Map.entry(PlanRequests.SPLITS.get(3), List.of(TargetMuscle.CHEST, TargetMuscle.BACK, TargetMuscle.SHOULDERS)),
        Map.entry(PlanRequests.SPLITS.get(4), List.of(TargetMuscle.LEGS, TargetMuscle.GLUTES)),
        Map.entry(Pattern.compile("\\barm(e|tag|training|s?\\b)|\\barms?[ -]?day"), List.of(TargetMuscle.BICEPS, TargetMuscle.TRICEPS))
    );

    private static final List<Map.Entry<Pattern, TargetMuscle>> NAMED_MUSCLES = List.of(
        Map.entry(Pattern.compile("brust|\\bchest\\b"), TargetMuscle.CHEST),
        Map.entry(Pattern.compile("rücken|\\bback\\b"), TargetMuscle.BACK),
        Map.entry(Pattern.compile("schulter|shoulder"), TargetMuscle.SHOULDERS),
        Map.entry(Pattern.compile("bizeps|biceps"), TargetMuscle.BICEPS),
        Map.entry(Pattern.compile("trizeps|triceps"), TargetMuscle.TRICEPS),
        Map.entry(Pattern.compile("bauch|\\bcore\\b|\\babs\\b"), TargetMuscle.ABS),
        Map.entry(Pattern.compile("gesäß|glute|\\bpo\\b"), TargetMuscle.GLUTES)
    );

    private static final List<Map.Entry<Pattern, String>> EQUIPMENT_WORDS = List.of(
        Map.entry(Pattern.compile("kurzhantel|dumbbell"), "dumbbell"),
        Map.entry(Pattern.compile("langhantel|barbell"), "barbell"),
        Map.entry(Pattern.compile("sz-stange|sz-hantel|ez-?bar|ez-stange"), "ez_bar"),
        Map.entry(Pattern.compile("kabel|seilzug|\\bcable"), "cable"),
        Map.entry(Pattern.compile("maschine|machine"), "machine"),
        Map.entry(Pattern.compile("kettlebell"), "kettlebell"),
        Map.entry(Pattern.compile("widerstandsband|gummiband|\\bbands?\\b"), "band"),
        Map.entry(Pattern.compile("klimmzugstange|pull-?up bar"), "pull_up_bar")
    );

    private static final Pattern BODYWEIGHT_ONLY = Pattern.compile(
        "ohne (geräte|equipment|hantel\\w*|ausrüstung)|eigengewicht|körpergewicht|bodyweight|calisthenics|no equipment|without equipment"
    );
    private static final Pattern AT_HOME = Pattern.compile("zu ?hause|daheim|at home");
    private static final Pattern FULL_BODY_WORDS = Pattern.compile("ganzkörper|ganzkoerper|full ?body");
    private static final Pattern COUNT = Pattern.compile("(\\d+)\\s*(übungen|uebungen|exercises)");
    private static final Pattern BEGINNER = Pattern.compile("anfänger|einsteiger|beginner|novice");
    private static final Pattern ADVANCED = Pattern.compile("fortgeschritten|experte|profi|advanced|expert");
    private static final Pattern CARDIO = Pattern.compile("ausdauer|kondition|hiit|cardio|abnehmen|fettverbrennung|endurance|fat loss|weight loss");
    private static final Pattern MOBILITY = Pattern.compile("mobil|dehn|beweglich|stretch|yoga");
    private static final Pattern STRENGTH = Pattern.compile("kraft|stärke|maximal|strength|\\bstrong");
    private static final Pattern STRENGTH_ENDURANCE = Pattern.compile("kraftausdauer|muscular endurance");

    private PlanGenerator() {}

    // --- Anfrage -----------------------------------------------------------------------------------------------------

    /** Anfrage des Werkzeugs: Ziel und Angaben des Modells, dazu die Originalnachricht der Person. */
    record Request(String goal, List<TargetMuscle> muscles, List<String> equipment, Integer count, String userMessage) {}

    /** Ganzzahlbereich. */
    record Range(int min, int max) {
        boolean contains(int value) {
            return value >= min && value <= max;
        }

        int middle(int step) {
            int middle = (min + max) / 2;
            return Math.max(min, Math.min(max, middle - Math.floorMod(middle - min, step)));
        }
    }

    /** Trainingsfokus mit Bereichen für Wiederholungen und Pausen in Sekunden (FR-07). */
    record Focus(String key, Range reps, Range rest) {
        /** Grundübungen: untere Hälfte der Wiederholungen, obere Hälfte der Pausen; Isolation umgekehrt. */
        Range reps(boolean compound) {
            int middle = (reps.min + reps.max) / 2;
            return compound ? new Range(reps.min, middle) : new Range(middle + 1, reps.max);
        }

        Range rest(boolean compound) {
            int middle = rest.middle(15);
            return compound ? new Range(middle, rest.max) : new Range(rest.min, Math.max(rest.min, middle - 15));
        }

        String label(String language) {
            boolean en = "en".equals(language);
            return switch (key) {
                case "endurance" -> en ? "Endurance" : "Ausdauer";
                case "beginner" -> en ? "Beginner" : "Einsteiger";
                case "strength" -> en ? "Strength" : "Kraft";
                default -> en ? "Hypertrophy" : "Muskelaufbau";
            };
        }
    }

    /** Aufgelöste Anfrage. */
    record Resolved(String goal, String text, List<TargetMuscle> muscles, List<String> equipment, boolean bodyweightOnly, int count, Focus focus) {
        boolean beginner() {
            return BEGINNER.matcher(text).find();
        }

        boolean advanced() {
            return ADVANCED.matcher(text).find();
        }

        boolean cardio() {
            return CARDIO.matcher(text).find();
        }

        boolean mobility() {
            return MOBILITY.matcher(text).find();
        }
    }

    static int clampCount(Integer count) {
        return Math.min(MAX_EXERCISES, Math.max(MIN_EXERCISES, count == null ? DEFAULT_EXERCISES : count));
    }

    static Focus focus(String lowerCaseText) {
        if (CARDIO.matcher(lowerCaseText).find()) {
            return new Focus("endurance", new Range(12, 20), new Range(30, 60));
        }
        if (BEGINNER.matcher(lowerCaseText).find()) {
            return new Focus("beginner", new Range(8, 15), new Range(60, 90));
        }
        if (STRENGTH.matcher(lowerCaseText).find() && !STRENGTH_ENDURANCE.matcher(lowerCaseText).find()) {
            return new Focus("strength", new Range(3, 6), new Range(120, 240));
        }
        return new Focus("hypertrophy", new Range(6, 12), new Range(60, 120));
    }

    /**
     * Füllt Lücken aus den Texten. Splits zählen aus dem Ziel; aus der Originalnachricht nur, wenn das Ziel keinen nennt
     * und die Nachricht genau einen, damit bei „Push, Pull und Beine“ jeder Plan bei seinem Split bleibt. Ein genannter
     * Split entscheidet allein (kleine Modelle fügen fremde Muskeln an); sonst die Wahl des Modells, ergänzt um genannte
     * Muskeln, ohne alles Ganzkörper. Genanntes Equipment schlägt das des Modells.
     */
    static Resolved resolve(Request request) {
        String goal = lower(request.goal());
        String message = lower(request.userMessage());
        boolean messageIsOnePlan = PlanRequests.splitCount(message) <= 1;
        // Muskeln nur aus der Nachricht, wenn sie genau einen Plan meint; Equipment, Niveau, Fokus und Anzahl immer
        // (kleine Modelle lassen sie im Ziel weg, auch bei „Push, Pull und Beine für Kraft“)
        String muscleText = (goal + " " + (messageIsOnePlan ? message : "")).strip();
        String text = (goal + " " + message).strip();

        List<TargetMuscle> split = splitMuscles(goal);
        if (split.isEmpty() && messageIsOnePlan) {
            split = splitMuscles(message);
        }
        Set<TargetMuscle> named = new LinkedHashSet<>();
        for (Map.Entry<Pattern, TargetMuscle> entry : NAMED_MUSCLES) {
            if (entry.getKey().matcher(muscleText).find()) {
                named.add(entry.getValue());
            }
        }
        Set<TargetMuscle> chosen = new LinkedHashSet<>(split.isEmpty() ? request.muscles() : split);
        chosen.addAll(named);
        List<TargetMuscle> muscles = FULL_BODY_WORDS.matcher(muscleText).find() || chosen.isEmpty() ? FULL_BODY : List.copyOf(chosen);

        Set<String> namedEquipment = new LinkedHashSet<>();
        for (Map.Entry<Pattern, String> entry : EQUIPMENT_WORDS) {
            if (entry.getKey().matcher(text).find()) {
                namedEquipment.add(entry.getValue());
            }
        }
        boolean bodyweightOnly =
            BODYWEIGHT_ONLY.matcher(text).find() || (AT_HOME.matcher(text).find() && namedEquipment.isEmpty() && request.equipment().isEmpty());
        List<String> equipment = bodyweightOnly ? List.of("bodyweight") : !namedEquipment.isEmpty() ? List.copyOf(namedEquipment) : List.copyOf(request.equipment());

        Integer count = request.count();
        if (count == null) {
            Matcher matcher = COUNT.matcher(text);
            if (matcher.find()) {
                count = Integer.parseInt(matcher.group(1).length() > 2 ? "99" : matcher.group(1));
            }
        }
        return new Resolved(request.goal() == null ? "" : request.goal().strip(), text, muscles, equipment, bodyweightOnly, clampCount(count), focus(text));
    }

    private static List<TargetMuscle> splitMuscles(String text) {
        Set<TargetMuscle> muscles = new LinkedHashSet<>();
        for (Map.Entry<Pattern, List<TargetMuscle>> entry : SPLIT_MUSCLES) {
            if (entry.getKey().matcher(text).find()) {
                muscles.addAll(entry.getValue());
            }
        }
        return List.copyOf(muscles);
    }

    // --- Kandidaten --------------------------------------------------------------------------------------------------

    /** Übung mit ihrer Kennung für das Modell (Slug oder Platzhalter). */
    record Candidate(String id, ExerciseSummaryDto exercise) {
        boolean compound() {
            return exercise.movementPattern() != null && COMPOUND_PATTERNS.contains(exercise.movementPattern());
        }

        List<String> muscles() {
            return exercise.muscleGroups() == null ? List.of() : exercise.muscleGroups();
        }

        String name(String language) {
            return ExerciseRefs.name(exercise, language);
        }
    }

    /**
     * Engt die Bibliothek ein: ohne Dehnen, Ausdauer und Expertenübungen, solange das Ziel sie nicht verlangt, dann
     * genanntes Equipment (Eigengewicht nur, wenn sonst zu wenig bleibt), ohne Gym nur verbreitete Geräte, dann
     * Zielmuskeln. Jeder Schritt gilt nur, wenn genug Übungen bleiben. Danach höchstens {@code maxCandidates}, reihum je
     * Zielmuskel, geprüfte und beidseitige Grundformen zuerst.
     *
     * @param gymChecked Kandidaten sind schon auf ein Gym gefiltert (dann kein Filter auf verbreitete Geräte)
     */
    static List<Candidate> select(List<Candidate> library, Resolved request, boolean gymChecked, int maxCandidates) {
        int minimum = request.count() + 2;
        Catalog catalog = new Catalog(library, minimum);
        if (!request.mobility()) {
            catalog.keep(c -> !"mobility".equals(c.exercise().category()) && !"mobility".equals(c.exercise().movementPattern()));
        }
        if (!request.cardio()) {
            catalog.keep(c -> !"conditioning".equals(c.exercise().category()) && !Set.of("jump", "sprint", "cardio").contains(String.valueOf(c.exercise().movementPattern())));
        }
        if (request.beginner()) {
            catalog.keep(c -> !Set.of("advanced", "expert").contains(String.valueOf(c.exercise().difficulty())) && !"olympic".equals(c.exercise().category()));
        } else if (!request.advanced()) {
            catalog.keep(c -> !"expert".equals(c.exercise().difficulty()) && !"olympic".equals(c.exercise().category()));
        }
        if (!request.equipment().isEmpty()) {
            if (!catalog.keep(c -> request.equipment().contains(c.exercise().equipment()))) {
                catalog.keep(c -> request.equipment().contains(c.exercise().equipment()) || "bodyweight".equals(c.exercise().equipment()));
            }
        } else if (!gymChecked) {
            catalog.keep(c -> COMMON_EQUIPMENT.contains(c.exercise().equipment()));
        }
        catalog.keep(c -> request.muscles().stream().anyMatch(m -> m.trains(c.muscles())));

        Comparator<Candidate> order = Comparator.<Candidate>comparingInt(c -> "reviewed".equals(c.exercise().reviewStatus()) ? 0 : 1)
            .thenComparingInt(c -> c.exercise().unilateral() ? 1 : 0)
            .thenComparingInt(c -> difficultyRank(c.exercise().difficulty(), request))
            .thenComparingInt(c -> c.name("de").length())
            .thenComparing(c -> String.valueOf(c.exercise().slug()))
            .thenComparing(Candidate::id);
        Map<TargetMuscle, List<Candidate>> byMuscle = new LinkedHashMap<>();
        request.muscles().forEach(muscle -> byMuscle.put(muscle, new ArrayList<>()));
        List<Candidate> rest = new ArrayList<>();
        for (Candidate candidate : catalog.items) {
            request.muscles().stream().filter(m -> m.primary(candidate.muscles())).findFirst().map(byMuscle::get).orElse(rest).add(candidate);
        }
        byMuscle.values().forEach(list -> list.sort(order));
        rest.sort(order);
        List<Candidate> selected = new ArrayList<>();
        int round = 0;
        boolean added = true;
        while (selected.size() < maxCandidates && added) {
            added = false;
            for (List<Candidate> list : byMuscle.values()) {
                if (round < list.size() && selected.size() < maxCandidates) {
                    selected.add(list.get(round));
                    added = true;
                }
            }
            round++;
        }
        for (Candidate candidate : rest) {
            if (selected.size() >= maxCandidates) {
                break;
            }
            selected.add(candidate);
        }
        return selected;
    }

    private static int difficultyRank(String difficulty, Resolved request) {
        if (difficulty == null) {
            return 2;
        }
        return switch (difficulty) {
            case "beginner" -> request.beginner() ? 0 : 1;
            case "intermediate" -> request.beginner() ? 1 : 0;
            case "advanced" -> request.advanced() ? 0 : 3;
            default -> 4;
        };
    }

    /** Liste, die ein Filter nur ersetzt, wenn genug übrig bleibt. */
    private static final class Catalog {

        List<Candidate> items;
        final int minimum;

        Catalog(List<Candidate> items, int minimum) {
            this.items = items;
            this.minimum = minimum;
        }

        boolean keep(Predicate<Candidate> predicate) {
            List<Candidate> filtered = items.stream().filter(predicate).toList();
            if (filtered.size() >= minimum && filtered.size() < items.size()) {
                items = filtered;
                return true;
            }
            return filtered.size() == items.size();
        }
    }

    // --- Positionen --------------------------------------------------------------------------------------------------

    /** Eine Position des Plans mit Zielmuskel, Art, erlaubten Übungen und Bereichen. */
    record Slot(String key, TargetMuscle muscle, boolean compound, List<Candidate> candidates, Range reps, Range rest) {
        Set<String> ids() {
            return candidates.stream().map(Candidate::id).collect(Collectors.toCollection(LinkedHashSet::new));
        }
    }

    /**
     * Ordnet jeder Position reihum einen Zielmuskel zu. Erlaubt sind Übungen mit dieser Hauptmuskelgruppe (sonst, die
     * ihn mittrainieren, sonst alle). Die erste Position einer großen Gruppe bekommt eine Grundübung, sonst Isolation,
     * soweit vorhanden. Positionen mit gleichem Muskel und gleicher Art teilen sich die Übungen, damit keine zweimal
     * vorkommt. Grundübungen kommen nach vorn.
     */
    static List<Slot> slots(List<Candidate> catalog, Resolved request, Focus focus) {
        List<TargetMuscle> muscles = request.muscles();
        int count = Math.min(request.count(), catalog.size());
        record Draft(TargetMuscle muscle, boolean compound, List<Candidate> pool) {}
        List<Draft> drafts = new ArrayList<>();
        for (int i = 0; i < count; i++) {
            TargetMuscle muscle = muscles.get(i % muscles.size());
            boolean first = i < muscles.size();
            List<Candidate> pool = catalog.stream().filter(c -> muscle.primary(c.muscles())).toList();
            if (pool.isEmpty()) {
                pool = catalog.stream().filter(c -> muscle.trains(c.muscles())).toList();
            }
            if (pool.isEmpty()) {
                pool = catalog;
            }
            boolean wantCompound = first && muscle.large();
            List<Candidate> preferred = pool.stream().filter(c -> c.compound() == wantCompound).toList();
            boolean compound = preferred.isEmpty() ? !wantCompound : wantCompound;
            drafts.add(new Draft(muscle, compound, preferred.isEmpty() ? pool : preferred));
        }
        // gleiche Gruppe und Art: Übungen reihum aufteilen
        Map<String, Integer> totals = new LinkedHashMap<>();
        drafts.forEach(d -> totals.merge(d.muscle() + "/" + d.compound(), 1, Integer::sum));
        Map<String, Integer> seen = new LinkedHashMap<>();
        List<Draft> shared = new ArrayList<>();
        for (Draft draft : drafts) {
            String group = draft.muscle() + "/" + draft.compound();
            int total = totals.get(group);
            int index = seen.merge(group, 1, Integer::sum) - 1;
            List<Candidate> share = new ArrayList<>();
            for (int j = 0; j < draft.pool().size(); j++) {
                if (j % total == index) {
                    share.add(draft.pool().get(j));
                }
            }
            shared.add(new Draft(draft.muscle(), draft.compound(), share.isEmpty() ? draft.pool() : share));
        }
        // Übungen für mehrere Gruppen bleiben bei der ersten Position, solange keine leer wird
        Set<String> taken = new HashSet<>();
        List<Draft> disjoint = new ArrayList<>();
        for (Draft draft : shared) {
            List<Candidate> free = draft.pool().stream().filter(c -> !taken.contains(c.id())).toList();
            List<Candidate> candidates = free.isEmpty() ? draft.pool() : free;
            candidates.forEach(c -> taken.add(c.id()));
            disjoint.add(new Draft(draft.muscle(), draft.compound(), candidates));
        }
        List<Draft> ordered = new ArrayList<>(disjoint.stream().filter(Draft::compound).toList());
        ordered.addAll(disjoint.stream().filter(d -> !d.compound()).toList());
        List<Slot> slots = new ArrayList<>();
        for (int i = 0; i < ordered.size(); i++) {
            Draft draft = ordered.get(i);
            slots.add(new Slot((i + 1) + "_" + draft.muscle().key(), draft.muscle(), draft.compound(), List.copyOf(draft.pool()), focus.reps(draft.compound()), focus.rest(draft.compound())));
        }
        return slots;
    }

    // --- Modellaufruf ------------------------------------------------------------------------------------------------

    /** JSON-Schema der Ausgabe: je Position die erlaubten IDs, Sätze 2 bis 5, Wiederholungen und Pausen im Bereich. */
    static String schema(List<Slot> slots, JsonMapper json) {
        Map<String, Object> properties = new LinkedHashMap<>();
        for (Slot slot : slots) {
            Map<String, Object> item = new LinkedHashMap<>();
            item.put("type", "object");
            Map<String, Object> fields = new LinkedHashMap<>();
            fields.put("exerciseId", Map.of("type", "string", "enum", List.copyOf(slot.ids())));
            fields.put("sets", Map.of("type", "integer", "minimum", MIN_SETS, "maximum", MAX_SETS));
            fields.put("reps", Map.of("type", "integer", "minimum", slot.reps().min(), "maximum", slot.reps().max()));
            fields.put("restSeconds", Map.of("type", "integer", "minimum", slot.rest().min(), "maximum", slot.rest().max()));
            item.put("properties", fields);
            item.put("required", List.of("exerciseId", "sets", "reps", "restSeconds"));
            item.put("additionalProperties", false);
            properties.put(slot.key(), item);
        }
        Map<String, Object> exercises = new LinkedHashMap<>();
        exercises.put("type", "object");
        exercises.put("properties", properties);
        exercises.put("required", List.copyOf(properties.keySet()));
        exercises.put("additionalProperties", false);
        Map<String, Object> root = new LinkedHashMap<>();
        root.put("type", "object");
        Map<String, Object> top = new LinkedHashMap<>();
        top.put("name", Map.of("type", "string"));
        top.put("description", Map.of("type", "string"));
        top.put("exercises", exercises);
        root.put("properties", top);
        root.put("required", List.of("name", "description", "exercises"));
        root.put("additionalProperties", false);
        return json.writeValueAsString(root);
    }

    /** Hinweis an das Modell, wenn der Anbieter keine Schema-Ausgabe kann (wird an die Anfrage gehängt). */
    static String format(List<Slot> slots, String language) {
        String example = slots.stream().map(slot -> "\"" + slot.key() + "\": {\"exerciseId\": \"...\", \"sets\": 3, \"reps\": " + slot.reps().max() + ", \"restSeconds\": " + slot.rest().max() + "}").collect(Collectors.joining(", "));
        return ("en".equals(language) ? "Answer ONLY with JSON: " : "Antworte NUR mit JSON: ") + "{\"name\": \"...\", \"description\": \"...\", \"exercises\": {" + example + "}}";
    }

    /** Anfrage an das Modell; {@code problems} aus der Nachprüfung des ersten Versuchs, sonst leer. */
    static String prompt(Resolved request, List<Slot> slots, String language, List<String> problems) {
        boolean en = "en".equals(language);
        Map<String, Candidate> catalog = new LinkedHashMap<>();
        slots.forEach(slot -> slot.candidates().forEach(c -> catalog.putIfAbsent(c.id(), c)));
        String lines = catalog.values().stream().map(c -> c.id() + ": " + c.name(language) + " (" + c.exercise().equipment() + "; " + String.join(", ", c.muscles()) + ")").collect(Collectors.joining("\n"));
        String positions = slots.stream()
            .map(slot -> slot.key() + " = " + slot.muscle().label(language) + ", " + (slot.compound() ? (en ? "compound" : "Grundübung") : (en ? "isolation" : "Isolation")) + ", " + (en ? "allowed: " : "erlaubt: ") + String.join(", ", slot.ids()))
            .collect(Collectors.joining("\n"));
        Focus focus = request.focus();
        String retry = problems.isEmpty() ? "" : (en ? "\n\nYour previous answer was invalid: " : "\n\nDeine vorige Antwort war ungültig: ") + String.join("; ", problems) + (en ? ". Correct it." : ". Korrigiere das.");
        if (en) {
            return """
                You are an experienced personal trainer and create a workout plan in English.
                Goal of the user: %s

                Rules:
                - Exactly %d exercises, one per position, each exercise only once.
                - Positions (key = target muscle, type, allowed exercise ids):
                %s
                - Training focus %s: %d-%d reps, %d-%d s rest; compound exercises with fewer reps and longer rest than isolation exercises (the allowed ranges per position are fixed).
                - A short, motivating plan name and a description in 1 to 2 sentences.
                - Use only exercises from this catalog (id: name (equipment; muscles)):
                %s%s""".formatted(request.goal(), slots.size(), positions, focus.label(language), focus.reps().min(), focus.reps().max(), focus.rest().min(), focus.rest().max(), lines, retry);
        }
        return """
            Du bist ein erfahrener Personal Trainer und erstellst einen Trainingsplan auf Deutsch.
            Ziel des Nutzers: %s

            Regeln:
            - Genau %d Übungen, eine je Position, jede Übung nur einmal.
            - Positionen (Schlüssel = Zielmuskel, Art, erlaubte Übungs-IDs):
            %s
            - Trainingsfokus %s: %d–%d Wiederholungen, %d–%d s Pause; Grundübungen mit weniger Wiederholungen und längerer Pause als Isolationsübungen (die erlaubten Bereiche je Position stehen fest).
            - Kurzer, motivierender Planname und eine Beschreibung in 1–2 Sätzen.
            - Verwende ausschließlich Übungen aus diesem Katalog (ID: Name (Equipment; Muskeln)):
            %s%s""".formatted(request.goal(), slots.size(), positions, focus.label(language), focus.reps().min(), focus.reps().max(), focus.rest().min(), focus.rest().max(), lines, retry);
    }

    // --- Nachprüfung -------------------------------------------------------------------------------------------------

    /** Eine Übung des fertigen Plans. */
    record Planned(Candidate exercise, Slot slot, int sets, int reps, int restSeconds) {}

    /** Fertiger Plan. */
    record Plan(String name, String description, List<Planned> exercises) {}

    /** Ergebnis der Nachprüfung: Plan oder die Probleme für den zweiten Versuch. */
    record Check(Optional<Plan> plan, List<String> problems, String name, String description) {}

    /**
     * Prüft eine Ausgabe des Modells (tolerant geparst: erstes JSON-Objekt im Text, Übungen als Objekt je Position oder
     * als Liste). Gültig nur, wenn jede Position genau eine erlaubte, noch nicht verwendete Übung mit Werten im Bereich
     * hat. Name und Beschreibung werden auch bei Fehlern übernommen, falls vorhanden.
     */
    static Check check(String text, List<Slot> slots, JsonMapper json) {
        List<String> problems = new ArrayList<>();
        JsonNode root = firstObject(text, json).orElse(null);
        if (root == null) {
            return new Check(Optional.empty(), List.of("no JSON object"), null, null);
        }
        String name = textField(root, "name", app.gymprint.plan.domain.WorkoutPlan.MAX_NAME);
        String description = textField(root, "description", app.gymprint.plan.domain.WorkoutPlan.MAX_DESCRIPTION);
        JsonNode exercises = root.path("exercises");
        List<JsonNode> items = new ArrayList<>();
        Map<String, JsonNode> byKey = new LinkedHashMap<>();
        if (exercises.isObject()) {
            for (Map.Entry<String, JsonNode> entry : exercises.properties()) {
                byKey.put(entry.getKey(), entry.getValue());
                items.add(entry.getValue());
            }
        } else if (exercises.isArray()) {
            exercises.forEach(items::add);
        } else {
            return new Check(Optional.empty(), List.of("exercises missing"), name, description);
        }
        if (items.size() != slots.size()) {
            problems.add("expected exactly " + slots.size() + " exercises, got " + items.size());
        }
        // Zuordnung: zuerst über den Schlüssel, sonst über die Reihenfolge, sonst die erste freie Position mit der ID
        Map<Slot, JsonNode> assigned = new LinkedHashMap<>();
        List<JsonNode> unassigned = new ArrayList<>();
        for (int i = 0; i < items.size(); i++) {
            JsonNode item = items.get(i);
            Slot slot = null;
            for (Map.Entry<String, JsonNode> entry : byKey.entrySet()) {
                if (entry.getValue() == item) {
                    slot = slots.stream().filter(s -> s.key().equals(entry.getKey())).findFirst().orElse(null);
                }
            }
            if (slot == null && i < slots.size() && slots.get(i).ids().contains(item.path("exerciseId").asString(""))) {
                slot = slots.get(i);
            }
            if (slot == null || assigned.containsKey(slot)) {
                unassigned.add(item);
            } else {
                assigned.put(slot, item);
            }
        }
        for (JsonNode item : unassigned) {
            String id = item.path("exerciseId").asString("");
            Optional<Slot> free = slots.stream().filter(s -> !assigned.containsKey(s) && s.ids().contains(id)).findFirst();
            if (free.isPresent()) {
                assigned.put(free.get(), item);
            } else {
                problems.add("exerciseId " + (id.isEmpty() ? "missing" : "\"" + abbreviate(id) + "\"") + " is not allowed at any free position");
            }
        }
        List<Planned> planned = new ArrayList<>();
        Set<String> used = new HashSet<>();
        for (Slot slot : slots) {
            JsonNode item = assigned.get(slot);
            if (item == null) {
                problems.add("position " + slot.key() + " is missing");
                continue;
            }
            String id = item.path("exerciseId").asString("");
            if (!slot.ids().contains(id)) {
                problems.add("position " + slot.key() + ": exerciseId not allowed");
                continue;
            }
            if (!used.add(id)) {
                problems.add("position " + slot.key() + ": exercise used twice");
                continue;
            }
            Integer sets = integer(item.path("sets"));
            Integer reps = integer(item.path("reps"));
            Integer rest = integer(item.path("restSeconds"));
            if (sets == null || sets < MIN_SETS || sets > MAX_SETS) {
                problems.add("position " + slot.key() + ": sets must be " + MIN_SETS + "-" + MAX_SETS);
            }
            if (reps == null || !slot.reps().contains(reps)) {
                problems.add("position " + slot.key() + ": reps must be " + slot.reps().min() + "-" + slot.reps().max());
            }
            if (rest == null || !slot.rest().contains(rest)) {
                problems.add("position " + slot.key() + ": restSeconds must be " + slot.rest().min() + "-" + slot.rest().max());
            }
            if (sets != null && reps != null && rest != null) {
                Candidate candidate = slot.candidates().stream().filter(c -> c.id().equals(id)).findFirst().orElseThrow();
                planned.add(new Planned(candidate, slot, sets, reps, rest));
            }
        }
        if (!problems.isEmpty()) {
            return new Check(Optional.empty(), List.copyOf(new LinkedHashSet<>(problems)), name, description);
        }
        return new Check(Optional.of(new Plan(name, description, planned)), List.of(), name, description);
    }

    /**
     * Plan ohne Modell: je Position die erste noch freie Übung, 3 Sätze, Mitte der Bereiche. Name und Beschreibung aus
     * dem Modell, falls es welche lieferte.
     */
    static Plan fallback(List<Slot> slots, Resolved request, String language, String name, String description) {
        Set<String> used = new HashSet<>();
        List<Planned> planned = new ArrayList<>();
        for (Slot slot : slots) {
            Candidate candidate = slot.candidates().stream().filter(c -> !used.contains(c.id())).findFirst().orElse(null);
            if (candidate == null) {
                continue;
            }
            used.add(candidate.id());
            planned.add(new Planned(candidate, slot, DEFAULT_SETS, slot.reps().middle(1), slot.rest().middle(15)));
        }
        String muscles = request.muscles().stream().map(m -> m.label(language)).collect(Collectors.joining(", "));
        String fallbackName = ("en".equals(language) ? "AI plan: " : "KI-Plan: ") + muscles;
        String fallbackDescription = "en".equals(language)
            ? request.focus().label(language) + " for " + muscles + "."
            : request.focus().label(language) + " für " + muscles + ".";
        return new Plan(
            name == null ? abbreviate(fallbackName, app.gymprint.plan.domain.WorkoutPlan.MAX_NAME) : name,
            description == null ? fallbackDescription : description,
            planned
        );
    }

    /** Erstes vollständiges JSON-Objekt im Text (Zeichenketten beachtet), auch mit Text oder Codeblock davor. */
    static Optional<JsonNode> firstObject(String text, JsonMapper json) {
        if (text == null) {
            return Optional.empty();
        }
        int start = text.indexOf('{');
        while (start >= 0) {
            int depth = 0;
            boolean string = false;
            boolean escaped = false;
            for (int i = start; i < text.length(); i++) {
                char c = text.charAt(i);
                if (string) {
                    if (escaped) {
                        escaped = false;
                    } else if (c == '\\') {
                        escaped = true;
                    } else if (c == '"') {
                        string = false;
                    }
                } else if (c == '"') {
                    string = true;
                } else if (c == '{') {
                    depth++;
                } else if (c == '}' && --depth == 0) {
                    try {
                        JsonNode node = json.readTree(text.substring(start, i + 1));
                        if (node != null && node.isObject()) {
                            return Optional.of(node);
                        }
                    } catch (JacksonException e) {
                        // nächsten Anfang versuchen
                    }
                    break;
                }
            }
            start = text.indexOf('{', start + 1);
        }
        return Optional.empty();
    }

    private static Integer integer(JsonNode node) {
        if (node == null || node.isMissingNode() || node.isNull()) {
            return null;
        }
        if (node.isIntegralNumber() && node.canConvertToInt()) {
            return node.asInt();
        }
        if (node.isNumber() && node.asDouble() == Math.rint(node.asDouble())) {
            return (int) node.asDouble();
        }
        if (node.isString()) {
            try {
                return Integer.parseInt(node.asString().strip());
            } catch (NumberFormatException e) {
                return null;
            }
        }
        return null;
    }

    private static String textField(JsonNode root, String field, int max) {
        JsonNode node = root.path(field);
        if (!node.isString() || node.asString().isBlank()) {
            return null;
        }
        return abbreviate(node.asString().strip().replaceAll("\\s+", " "), max);
    }

    private static String abbreviate(String id) {
        return abbreviate(id, 60);
    }

    private static String abbreviate(String text, int max) {
        return text.length() <= max ? text : text.substring(0, max);
    }

    private static String lower(String text) {
        return text == null ? "" : text.toLowerCase(Locale.ROOT);
    }
}
