package app.gymprint.ai.tool;

import app.gymprint.exercise.service.ExerciseSummaryDto;
import app.gymprint.gym.service.WeightSteps;
import app.gymprint.plan.service.PlanDuration;
import app.gymprint.plan.service.PlanExerciseData;
import app.gymprint.plan.service.SetTemplateData;
import app.gymprint.program.service.ProgramRules;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collection;
import java.util.Comparator;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.stream.Collectors;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Regeln der Programmerstellung (#107, docs/02 §3.7.9, ADR 0080), ohne Datenbank und Modell, damit jede Regel für sich
 * testbar ist. Die Fachlogik entscheidet, was erlaubt ist; das Modell wählt nur innerhalb dieser Grenzen und
 * formuliert:
 *
 * <ol>
 *   <li>Auswertung ({@link #stats}): je Übung Einheiten, Überspringen, spontane Ergänzungen, bester Satz am Anfang und
 *       zuletzt, Stagnation nach FR-14.
 *   <li>Rahmen ({@link #newFrame}, {@link #updateFrame}): Split aus den Tagen (FA-PROG-03), Übungszahl aus der Dauer
 *       ({@link #exerciseCount} über {@link PlanDuration}), Kandidaten je Position (ausführbar, nicht ausgeschlossen,
 *       ohne Konflikt mit Einschränkungen, passende Schwierigkeit), fixierte und austauschpflichtige Positionen,
 *       Höchstzahl der Austausche (FR-13).
 *   <li>Auswahl: {@link #schema} und {@link #prompt}, je Position nur Kandidaten-IDs, je Änderung ein Grund aus
 *       {@link #REASONS} und Fakten-IDs.
 *   <li>Prüfung ({@link #check}): Struktur, Bereiche, Höchstzahl, FR-16, jede Änderung mit Grund und vorhandenen Fakten
 *       (TNFA-12).
 *   <li>Zielgewichte ({@link #targetWeight}) aus der Historie, gerundet auf die Schritte des Geräts (FR-17).
 * </ol>
 */
public final class ProgramDesign {

    /** Gründe einer Änderung (FR-15), dazu {@code new_program} für die Tage eines neuen Programms (ADR 0080). */
    public static final List<String> REASONS = List.of(
        "stagnation",
        "equipment_unavailable",
        "new_limitation",
        "goal_change",
        "variety",
        "often_skipped",
        "user_request",
        "new_program"
    );

    /** Gründe, die einen Ersatz außerhalb von Bewegungsmuster und Muskeln erlauben (FR-16 „sofern der Grund nichts anderes verlangt“). */
    static final Set<String> FREE_REPLACEMENT = Set.of("goal_change", "new_limitation", "user_request");

    public static final int MIN_DAYS = 1;
    public static final int MAX_DAYS = 6;
    public static final int DEFAULT_DAYS = 3;
    public static final int DEFAULT_MINUTES = 60;
    static final int MAX_ALTERNATIVES = 4;
    static final int MAX_EXPLANATION = 300;

    /** Bewegungsmuster, die eine Einschränkung meidet (FA-PROG-04, nur mit Einwilligung). */
    private static final Map<String, Set<String>> AREA_PATTERNS = Map.ofEntries(
        Map.entry("shoulder_left", Set.of("vertical_press", "olympic_lift")),
        Map.entry("shoulder_right", Set.of("vertical_press", "olympic_lift")),
        Map.entry("elbow", Set.of("olympic_lift")),
        Map.entry("wrist", Set.of("olympic_lift")),
        Map.entry("neck", Set.of("olympic_lift", "carry")),
        Map.entry("upper_back", Set.of("olympic_lift")),
        Map.entry("lower_back", Set.of("hinge", "olympic_lift", "carry")),
        Map.entry("hip", Set.of("jump", "sprint")),
        Map.entry("knee_left", Set.of("lunge", "jump", "sprint")),
        Map.entry("knee_right", Set.of("lunge", "jump", "sprint")),
        Map.entry("ankle", Set.of("jump", "sprint")),
        Map.entry("cardiovascular", Set.of("jump", "sprint", "cardio", "olympic_lift"))
    );

    private static final Map<String, Set<String>> MOVEMENT_PATTERNS = Map.of(
        "overhead",
        Set.of("vertical_press", "olympic_lift"),
        "jumping",
        Set.of("jump"),
        "deep_knee_bend",
        Set.of("squat", "lunge"),
        "spinal_loading",
        Set.of("hinge", "olympic_lift", "carry"),
        "running",
        Set.of("sprint", "cardio"),
        "kneeling",
        Set.of()
    );

    /** Muskelgruppen, deren Übungen als Hauptmuskel eine Einschränkung stark belasten. */
    private static final Map<String, Set<String>> AREA_MUSCLES = Map.of("lower_back", Set.of("lower_back"), "neck", Set.of("neck"));

    private ProgramDesign() {}

    // --- Profil ------------------------------------------------------------------------------------------------------

    /**
     * Was der Rahmen von der Person braucht. {@code avoidedPatterns}/{@code avoidedMuscles} nur mit Einwilligung (sonst
     * leer, Abnahmekriterium 11).
     */
    public record Profile(
        String goal,
        String experience,
        Integer daysPerWeek,
        Integer sessionMinutes,
        Set<String> avoidedPatterns,
        Set<String> avoidedMuscles,
        Set<UUID> excluded,
        Set<UUID> favorites,
        Set<UUID> disliked
    ) {
        public Profile {
            avoidedPatterns = Set.copyOf(avoidedPatterns);
            avoidedMuscles = Set.copyOf(avoidedMuscles);
            excluded = Set.copyOf(excluded);
            favorites = Set.copyOf(favorites);
            disliked = Set.copyOf(disliked);
        }

        public int days() {
            return Math.clamp(daysPerWeek == null ? DEFAULT_DAYS : daysPerWeek, MIN_DAYS, MAX_DAYS);
        }

        public int minutes() {
            return Math.clamp(sessionMinutes == null ? DEFAULT_MINUTES : sessionMinutes, 20, 180);
        }

        /** Text für die Filter der Planerzeugung (Niveau, Fokus). */
        String text() {
            String level = switch (experience == null ? "" : experience) {
                case "beginner" -> "anfänger";
                case "advanced", "expert" -> "fortgeschritten";
                default -> "";
            };
            String aim = switch (goal == null ? "" : goal) {
                case "strength" -> "kraft";
                case "endurance" -> "ausdauer";
                case "mobility" -> "mobilität";
                default -> "";
            };
            return (aim + " " + level).strip();
        }
    }

    /** Meidbare Bewegungsmuster aus Körperbereichen und gemiedenen Bewegungen (FA-PROG-04). */
    public static Set<String> avoidedPatterns(Collection<String> bodyAreas, Collection<String> avoidedMovements) {
        Set<String> patterns = new LinkedHashSet<>();
        bodyAreas.forEach(area -> patterns.addAll(AREA_PATTERNS.getOrDefault(area, Set.of())));
        avoidedMovements.forEach(movement -> patterns.addAll(MOVEMENT_PATTERNS.getOrDefault(movement, Set.of())));
        return patterns;
    }

    public static Set<String> avoidedMuscles(Collection<String> bodyAreas) {
        Set<String> muscles = new LinkedHashSet<>();
        bodyAreas.forEach(area -> muscles.addAll(AREA_MUSCLES.getOrDefault(area, Set.of())));
        return muscles;
    }

    /** Darf die Übung in das Programm (ohne Ausführbarkeit)? Nicht ausgeschlossen, kein Konflikt, passende Schwierigkeit. */
    static boolean allowed(ExerciseSummaryDto exercise, Profile profile) {
        if (profile.excluded().contains(exercise.id())) {
            return false;
        }
        if (exercise.movementPattern() != null && profile.avoidedPatterns().contains(exercise.movementPattern())) {
            return false;
        }
        List<String> muscles = exercise.muscleGroups() == null ? List.of() : exercise.muscleGroups();
        if (!muscles.isEmpty() && profile.avoidedMuscles().contains(muscles.getFirst())) {
            return false;
        }
        String difficulty = exercise.difficulty() == null ? "" : exercise.difficulty();
        return switch (profile.experience() == null ? "intermediate" : profile.experience()) {
            case "beginner" -> !Set.of("advanced", "expert").contains(difficulty);
            case "advanced", "expert" -> true;
            default -> !"expert".equals(difficulty);
        };
    }

    // --- Split und Umfang --------------------------------------------------------------------------------------------

    /** Ein Trainingstag des Rahmens: Schlüssel {@code d1} …, Bezeichnung und Zielmuskeln. */
    public record DayFrame(String key, String label, List<String> muscles) {
        List<TargetMuscle> targets() {
            return muscles.stream().flatMap(m -> TargetMuscle.parse(m).stream()).toList();
        }
    }

    public record Split(String key, List<DayFrame> days) {}

    private static final List<TargetMuscle> FULL_BODY = List.of(TargetMuscle.LEGS, TargetMuscle.CHEST, TargetMuscle.BACK, TargetMuscle.SHOULDERS, TargetMuscle.GLUTES, TargetMuscle.ABS);
    private static final List<TargetMuscle> UPPER = List.of(TargetMuscle.CHEST, TargetMuscle.BACK, TargetMuscle.SHOULDERS, TargetMuscle.BICEPS, TargetMuscle.TRICEPS);
    private static final List<TargetMuscle> LOWER = List.of(TargetMuscle.LEGS, TargetMuscle.GLUTES, TargetMuscle.ABS);
    private static final List<TargetMuscle> PUSH = List.of(TargetMuscle.CHEST, TargetMuscle.SHOULDERS, TargetMuscle.TRICEPS);
    private static final List<TargetMuscle> PULL = List.of(TargetMuscle.BACK, TargetMuscle.BICEPS);
    private static final List<TargetMuscle> LEGS = List.of(TargetMuscle.LEGS, TargetMuscle.GLUTES, TargetMuscle.ABS);

    /** FA-PROG-03: 1 bis 3 Tage Ganzkörper, 4 Oberkörper/Unterkörper, 5 bis 6 Push/Pull/Beine. */
    public static Split split(int days, String language) {
        int count = Math.clamp(days, MIN_DAYS, MAX_DAYS);
        boolean en = "en".equals(language);
        List<DayFrame> frames = new ArrayList<>();
        String key;
        if (count <= 3) {
            key = "full_body";
            for (int i = 0; i < count; i++) {
                frames.add(day(i, (en ? "Full body " : "Ganzkörper ") + letter(i, count), FULL_BODY));
            }
        } else if (count == 4) {
            key = "upper_lower";
            for (int i = 0; i < 4; i++) {
                boolean upper = i % 2 == 0;
                String name = upper ? (en ? "Upper body " : "Oberkörper ") : (en ? "Lower body " : "Unterkörper ");
                frames.add(day(i, name + (i < 2 ? "A" : "B"), upper ? UPPER : LOWER));
            }
        } else {
            key = "push_pull_legs";
            String[] names = en ? new String[] { "Push ", "Pull ", "Legs " } : new String[] { "Push ", "Pull ", "Beine " };
            List<List<TargetMuscle>> muscles = List.of(PUSH, PULL, LEGS);
            for (int i = 0; i < count; i++) {
                frames.add(day(i, names[i % 3] + (i < 3 ? "A" : "B"), muscles.get(i % 3)));
            }
        }
        return new Split(key, List.copyOf(frames));
    }

    private static String letter(int index, int count) {
        return count == 1 ? "" : String.valueOf((char) ('A' + index));
    }

    private static DayFrame day(int index, String label, List<TargetMuscle> muscles) {
        return new DayFrame("d" + (index + 1), label.strip(), muscles.stream().map(TargetMuscle::key).toList());
    }

    /** Fokus aus Ziel und Erfahrung (Bereiche aus der Planerzeugung, FR-07). */
    public static PlanGenerator.Focus focus(Profile profile) {
        return PlanGenerator.focus(profile.text());
    }

    /**
     * Übungen je Einheit aus der Dauer (FA-PROG-03): so viele, wie mit drei Sätzen und den Pausen des Fokus nach
     * {@link PlanDuration} in die Minuten passen (Grund- und Isolationsübungen im Wechsel), zwischen 3 und 8.
     */
    public static int exerciseCount(int minutes, PlanGenerator.Focus focus) {
        int budget = minutes * 60;
        int best = PlanGenerator.MIN_EXERCISES;
        for (int count = PlanGenerator.MIN_EXERCISES; count <= PlanGenerator.MAX_EXERCISES; count++) {
            List<PlanExerciseData> exercises = new ArrayList<>();
            for (int i = 0; i < count; i++) {
                boolean compound = i < Math.max(1, count / 2);
                int rest = focus.rest(compound).middle(15);
                List<SetTemplateData> sets = new ArrayList<>();
                for (int s = 0; s < PlanGenerator.DEFAULT_SETS; s++) {
                    sets.add(new SetTemplateData(null, focus.reps(compound).middle(1), null, null, null, null, null, null, rest));
                }
                exercises.add(new PlanExerciseData(UUID.randomUUID(), UUID.randomUUID(), "reps_weight", null, null, null, null, sets));
            }
            if (PlanDuration.estimate(exercises, PlanDuration.SECONDS_PER_SET) <= budget) {
                best = count;
            }
        }
        return best;
    }

    // --- Rahmen ------------------------------------------------------------------------------------------------------

    /** Kandidat: Übung mit ihrer Kennung für das Modell (Slug oder Platzhalter). */
    public record Option(String id, ExerciseSummaryDto exercise) {
        PlanGenerator.Candidate candidate() {
            return new PlanGenerator.Candidate(id, exercise);
        }

        String pattern() {
            return exercise.movementPattern();
        }

        String primaryMuscle() {
            return exercise.muscleGroups() == null || exercise.muscleGroups().isEmpty() ? null : exercise.muscleGroups().getFirst();
        }
    }

    /**
     * Eine Position: Zielmuskel, Art, erlaubte Übungen, Bereiche. Bei einer Aktualisierung mit {@code current} (bisherige
     * Übung und Werte); {@code fixed} = bleibt (eigene Änderung, abgelehnter Austausch, reine Intensitätsanpassung),
     * {@code mustReplace} = nicht mehr ausführbar oder ausgeschlossen.
     */
    public record Position(
        String key,
        String muscle,
        boolean compound,
        List<Option> candidates,
        PlanGenerator.Range reps,
        PlanGenerator.Range rest,
        Option current,
        Integer currentSets,
        Integer currentReps,
        Integer currentRest,
        boolean fixed,
        boolean mustReplace
    ) {
        Set<String> ids() {
            return candidates.stream().map(Option::id).collect(Collectors.toCollection(LinkedHashSet::new));
        }
    }

    /** Ein Tag mit Positionen; {@code programDayId} bei einer Aktualisierung. {@code removed}: Übungen ohne Ersatz. */
    public record DayPlan(DayFrame frame, UUID programDayId, List<Position> positions, List<Option> removed) {}

    /**
     * Rahmen eines Vorschlags. {@code kind} {@code new}, {@code rebuild} oder {@code intensity} (FA-PROG-05a);
     * {@code maxExchanges} nach FR-13 (austauschpflichtige zählen extra).
     */
    public record Frame(String kind, Split split, PlanGenerator.Focus focus, List<DayPlan> days, int maxExchanges, boolean gymChecked) {
        boolean update() {
            return !"new".equals(kind) && days.stream().anyMatch(d -> d.positions().stream().anyMatch(p -> p.current() != null));
        }

        int positionCount() {
            return days.stream().mapToInt(d -> d.positions().size()).sum();
        }
    }

    /**
     * Neues Programm (oder Umbau mit anderem Split): Split und Übungszahl aus dem Profil, je Tag Positionen wie in der
     * Planerzeugung über höchstens {@code maxCandidates} Kandidaten insgesamt.
     *
     * @param pool ausführbare (bzw. ohne Gym verbreitete) Übungen, schon ohne verbotene ({@link #allowed})
     */
    public static Frame newFrame(String kind, List<Option> pool, Profile profile, String language, boolean gymChecked, int maxCandidates) {
        Split split = split(profile.days(), language);
        PlanGenerator.Focus focus = focus(profile);
        int count = exerciseCount(profile.minutes(), focus);
        List<Option> usable = withoutDisliked(pool, profile, count);
        Set<List<String>> distinct = split.days().stream().map(DayFrame::muscles).collect(Collectors.toCollection(LinkedHashSet::new));
        int perDay = Math.max(count + 2, maxCandidates / Math.max(1, distinct.size()));
        Map<String, Option> byId = new LinkedHashMap<>();
        usable.forEach(option -> byId.put(option.id(), option));
        List<PlanGenerator.Candidate> candidates = usable.stream().map(Option::candidate).toList();
        Map<List<String>, List<PlanGenerator.Slot>> cache = new LinkedHashMap<>();
        Map<List<String>, Integer> occurrences = new LinkedHashMap<>();
        List<DayPlan> days = new ArrayList<>();
        for (DayFrame frame : split.days()) {
            List<PlanGenerator.Slot> slots = cache.computeIfAbsent(frame.muscles(), muscles -> {
                PlanGenerator.Resolved resolved = new PlanGenerator.Resolved(frame.label(), profile.text(), frame.targets(), List.of(), false, count, focus);
                List<PlanGenerator.Candidate> catalog = new ArrayList<>(PlanGenerator.select(candidates, resolved, gymChecked, perDay));
                // Favoriten kommen immer in den Katalog, wenn sie die Muskeln des Tages trainieren
                Set<String> inCatalog = catalog.stream().map(PlanGenerator.Candidate::id).collect(Collectors.toSet());
                candidates
                    .stream()
                    .filter(c -> profile.favorites().contains(c.exercise().id()) && !inCatalog.contains(c.id()))
                    .filter(c -> frame.targets().stream().anyMatch(m -> m.trains(c.muscles())))
                    .limit(MAX_ALTERNATIVES)
                    .forEach(catalog::add);
                return PlanGenerator.slots(catalog, resolved, focus);
            });
            // Wiederholte Tagestypen (Ganzkörper A/B/C) beginnen mit anderen Kandidaten, damit die Tage sich unterscheiden
            int occurrence = occurrences.merge(frame.muscles(), 1, Integer::sum) - 1;
            List<Position> positions = new ArrayList<>();
            for (PlanGenerator.Slot slot : slots) {
                List<Option> options = favoritesFirst(rotate(slot.candidates().stream().map(c -> byId.get(c.id())).toList(), occurrence), profile);
                positions.add(new Position(slot.key(), slot.muscle().key(), slot.compound(), options, slot.reps(), slot.rest(), null, null, null, null, false, false));
            }
            days.add(new DayPlan(frame, null, List.copyOf(positions), List.of()));
        }
        return new Frame(kind, split, focus, List.copyOf(days), 0, gymChecked);
    }

    static <T> List<T> rotate(List<T> items, int by) {
        if (items.size() < 2 || by % items.size() == 0) {
            return items;
        }
        List<T> rotated = new ArrayList<>(items);
        java.util.Collections.rotate(rotated, -(by % items.size()));
        return List.copyOf(rotated);
    }

    /** Ungeliebte Übungen nur, wenn sonst zu wenige bleiben. */
    private static List<Option> withoutDisliked(List<Option> pool, Profile profile, int count) {
        List<Option> liked = pool.stream().filter(o -> !profile.disliked().contains(o.exercise().id())).toList();
        return liked.size() >= count * 3 ? liked : pool;
    }

    private static List<Option> favoritesFirst(List<Option> options, Profile profile) {
        List<Option> sorted = new ArrayList<>(options);
        sorted.sort(Comparator.comparingInt(o -> profile.favorites().contains(o.exercise().id()) ? 0 : 1));
        return List.copyOf(sorted);
    }

    /** Bisherige Übung eines Programmtags für die Aktualisierung. {@code option} leer, wenn die Übung nicht mehr sichtbar ist. */
    public record CurrentExercise(UUID exerciseId, Option option, int sets, Integer reps, Integer rest, boolean executable, boolean fixed) {}

    /**
     * Ein bisheriger Programmtag. {@code removedByUser}: Übungen, die die Person selbst aus dem Tag entfernt hat
     * (FA-PROG-19); sie kommen dort nicht als Ersatz zurück.
     */
    public record CurrentDay(UUID programDayId, String label, List<CurrentExercise> exercises, Set<UUID> removedByUser) {
        public CurrentDay {
            removedByUser = Set.copyOf(removedByUser);
        }

        public CurrentDay(UUID programDayId, String label, List<CurrentExercise> exercises) {
            this(programDayId, label, exercises, Set.of());
        }
    }

    /**
     * Aktualisierung eines bestehenden Programms mit gleicher Tageszahl: Positionen sind die bisherigen Übungen. Nicht
     * mehr ausführbare oder verbotene sind austauschpflichtig (Ersatz mit gleichem Bewegungsmuster oder gleicher
     * Hauptmuskelgruppe, FR-16); fixierte und bei reiner Intensitätsanpassung alle bleiben; sonst sind bis zu
     * {@link #MAX_ALTERNATIVES} Ersatzübungen erlaubt. {@code rejected}: abgelehnte Austausche (alt → neu), die nicht
     * wieder vorgeschlagen werden.
     */
    public static Frame updateFrame(
        String kind,
        List<CurrentDay> current,
        List<Option> pool,
        Profile profile,
        String language,
        boolean gymChecked,
        Map<UUID, Set<UUID>> rejected
    ) {
        return updateFrame(kind, current, pool, profile, language, gymChecked, rejected, false);
    }

    /**
     * Wie oben; {@code cautious} bei einer Akzeptanz unter 50 % (FR-18): höchstens halb so viele freiwillige
     * Austausche (mindestens einer bei einem Umbau), austauschpflichtige zählen weiter extra.
     */
    public static Frame updateFrame(
        String kind,
        List<CurrentDay> current,
        List<Option> pool,
        Profile profile,
        String language,
        boolean gymChecked,
        Map<UUID, Set<UUID>> rejected,
        boolean cautious
    ) {
        return updateFrame(kind, current, pool, profile, language, gymChecked, rejected, cautious, ProgramRules.DEFAULTS.maxExchangePercent());
    }

    /** Wie oben; {@code maxExchangePercent} höchster Anteil freiwilliger Austausche aus der Administration (#110). */
    public static Frame updateFrame(
        String kind,
        List<CurrentDay> current,
        List<Option> pool,
        Profile profile,
        String language,
        boolean gymChecked,
        Map<UUID, Set<UUID>> rejected,
        boolean cautious,
        int maxExchangePercent
    ) {
        PlanGenerator.Focus focus = focus(profile);
        boolean intensity = "intensity".equals(kind);
        List<DayPlan> days = new ArrayList<>();
        List<DayFrame> frames = new ArrayList<>();
        int mustReplace = 0;
        int exercises = 0;
        for (int d = 0; d < current.size(); d++) {
            CurrentDay day = current.get(d);
            List<Position> positions = new ArrayList<>();
            List<Option> removed = new ArrayList<>();
            Set<String> muscles = new LinkedHashSet<>();
            Set<UUID> inDay = day.exercises().stream().map(CurrentExercise::exerciseId).collect(Collectors.toCollection(HashSet::new));
            // selbst entfernte Übungen kommen nicht als Ersatz zurück (bewusste Entscheidung der Person)
            inDay.addAll(day.removedByUser());
            int index = 0;
            for (CurrentExercise item : day.exercises()) {
                exercises++;
                Option own = item.option();
                ExerciseSummaryDto summary = own == null ? null : own.exercise();
                TargetMuscle muscle = summary == null ? TargetMuscle.LEGS : TargetMuscle.parse(own.primaryMuscle()).orElse(TargetMuscle.LEGS);
                muscles.add(muscle.key());
                boolean compound = own != null && own.candidate().compound();
                boolean replace = own == null || !item.executable() || !allowed(summary, profile);
                // FA-PROG-14: abgelehnte Austausche nicht wieder, außer die Grundlage hat sich geändert (Übung muss weg)
                Set<UUID> notAgain = replace ? Set.of() : rejected.getOrDefault(item.exerciseId(), Set.of());
                List<Option> alternatives = own == null ? List.of() : alternatives(own, pool, profile, inDay, notAgain);
                List<Option> candidates;
                if (replace) {
                    if (alternatives.isEmpty()) {
                        if (own != null) {
                            removed.add(own);
                        }
                        continue;
                    }
                    mustReplace++;
                    candidates = alternatives;
                } else if (item.fixed() || intensity) {
                    candidates = List.of(own);
                } else {
                    candidates = new ArrayList<>();
                    candidates.add(own);
                    candidates.addAll(alternatives);
                }
                index++;
                positions.add(
                    new Position(
                        index + "_" + muscle.key(),
                        muscle.key(),
                        compound,
                        List.copyOf(candidates),
                        widen(focus.reps(compound), item.reps()),
                        widen(focus.rest(compound), item.rest()),
                        own,
                        item.sets(),
                        item.reps(),
                        item.rest(),
                        item.fixed() && !replace,
                        replace
                    )
                );
            }
            DayFrame frame = new DayFrame("d" + (d + 1), day.label(), List.copyOf(muscles));
            frames.add(frame);
            days.add(new DayPlan(frame, day.programDayId(), List.copyOf(positions), List.copyOf(removed)));
        }
        // FR-13: höchstens ein Drittel (Anteil aus der Administration, #110); nicht mehr ausführbare werden immer ersetzt
        int regular = intensity ? 0 : Math.max(1, (int) Math.floor(exercises * maxExchangePercent / 100.0));
        if (cautious && regular > 1) {
            regular = regular / 2;
        }
        String split = current.size() <= 3 ? "full_body" : current.size() == 4 ? "upper_lower" : "push_pull_legs";
        return new Frame(kind, new Split(split, List.copyOf(frames)), focus, List.copyOf(days), mustReplace + regular, gymChecked);
    }

    /** Bereich, der den bisherigen Wert einschließt: Beibehalten ist immer erlaubt. */
    static PlanGenerator.Range widen(PlanGenerator.Range range, Integer current) {
        if (current == null || current <= 0 || range.contains(current)) {
            return range;
        }
        return new PlanGenerator.Range(Math.min(range.min(), current), Math.max(range.max(), current));
    }

    /** Ersatz für eine Übung (FR-16): gleiches Bewegungsmuster zuerst, dann gleiche Hauptmuskelgruppe; nicht im Tag, nicht abgelehnt. */
    static List<Option> alternatives(Option own, List<Option> pool, Profile profile, Set<UUID> inDay, Set<UUID> rejected) {
        List<Option> same = new ArrayList<>();
        List<Option> muscle = new ArrayList<>();
        for (Option option : pool) {
            UUID id = option.exercise().id();
            if (inDay.contains(id) || rejected.contains(id) || !allowed(option.exercise(), profile)) {
                continue;
            }
            if (own.pattern() != null && own.pattern().equals(option.pattern())) {
                same.add(option);
            } else if (own.primaryMuscle() != null && own.primaryMuscle().equals(option.primaryMuscle())) {
                muscle.add(option);
            }
        }
        Comparator<Option> order = Comparator.<Option>comparingInt(o -> profile.favorites().contains(o.exercise().id()) ? 0 : 1)
            .thenComparingInt(o -> profile.disliked().contains(o.exercise().id()) ? 1 : 0)
            .thenComparingInt(o -> "reviewed".equals(o.exercise().reviewStatus()) ? 0 : 1)
            .thenComparing(Option::id);
        same.sort(order);
        muscle.sort(order);
        List<Option> result = new ArrayList<>(same);
        result.addAll(muscle);
        return List.copyOf(result.subList(0, Math.min(MAX_ALTERNATIVES, result.size())));
    }

    // --- Fakten, Schema, Prompt --------------------------------------------------------------------------------------

    /**
     * Ein Fakt der Momentaufnahme mit ID ({@code F1} …), Bereich ({@code profile}, {@code health}, {@code gym},
     * {@code history}, {@code program}, {@code decision}, {@code request}) und kompaktem Text für den Prompt.
     */
    public record Fact(String id, String section, String text) {}

    static final String NO_POSITION = "";

    /** JSON-Schema der Auswahl: je Tag und Position nur Kandidaten-IDs und Bereiche; Änderungen mit festen Gründen und Fakten. */
    public static String schema(Frame frame, List<Fact> facts, JsonMapper json) {
        Map<String, Object> days = new LinkedHashMap<>();
        Set<String> positionKeys = new LinkedHashSet<>();
        positionKeys.add(NO_POSITION);
        for (DayPlan day : frame.days()) {
            Map<String, Object> properties = new LinkedHashMap<>();
            for (Position position : day.positions()) {
                positionKeys.add(position.key());
                Map<String, Object> fields = new LinkedHashMap<>();
                fields.put("exerciseId", Map.of("type", "string", "enum", List.copyOf(position.ids())));
                fields.put("sets", Map.of("type", "integer", "minimum", PlanGenerator.MIN_SETS, "maximum", PlanGenerator.MAX_SETS));
                fields.put("reps", Map.of("type", "integer", "minimum", position.reps().min(), "maximum", position.reps().max()));
                fields.put("restSeconds", Map.of("type", "integer", "minimum", position.rest().min(), "maximum", position.rest().max()));
                properties.put(position.key(), object(fields, List.of("exerciseId", "sets", "reps", "restSeconds")));
            }
            Map<String, Object> exercises = object(properties, List.copyOf(properties.keySet()));
            days.put(day.frame().key(), object(Map.of("exercises", exercises), List.of("exercises")));
        }
        Map<String, Object> change = new LinkedHashMap<>();
        change.put("day", Map.of("type", "string", "enum", frame.days().stream().map(d -> d.frame().key()).toList()));
        change.put("position", Map.of("type", "string", "enum", List.copyOf(positionKeys)));
        change.put("reason", Map.of("type", "string", "enum", REASONS));
        change.put("explanation", Map.of("type", "string", "maxLength", MAX_EXPLANATION));
        change.put("facts", Map.of("type", "array", "minItems", 1, "items", Map.of("type", "string", "enum", facts.stream().map(Fact::id).toList())));
        Map<String, Object> root = new LinkedHashMap<>();
        root.put("name", Map.of("type", "string", "maxLength", 60));
        root.put("days", object(days, List.copyOf(days.keySet())));
        root.put("changes", Map.of("type", "array", "items", object(change, List.of("day", "position", "reason", "explanation", "facts"))));
        return json.writeValueAsString(object(root, List.of("name", "days", "changes")));
    }

    private static Map<String, Object> object(Map<String, Object> properties, List<String> required) {
        Map<String, Object> node = new LinkedHashMap<>();
        node.put("type", "object");
        node.put("properties", properties);
        node.put("required", required);
        node.put("additionalProperties", false);
        return node;
    }

    /** Formathinweis für Anbieter ohne Schema-Ausgabe. */
    public static String format(Frame frame, String language) {
        String days = frame
            .days()
            .stream()
            .map(day ->
                "\"" + day.frame().key() + "\": {\"exercises\": {" +
                day.positions().stream().map(p -> "\"" + p.key() + "\": {\"exerciseId\": \"...\", \"sets\": 3, \"reps\": " + p.reps().max() + ", \"restSeconds\": " + p.rest().max() + "}").collect(Collectors.joining(", ")) +
                "}}"
            )
            .collect(Collectors.joining(", "));
        String change = "{\"day\": \"d1\", \"position\": \"\", \"reason\": \"...\", \"explanation\": \"...\", \"facts\": [\"F1\"]}";
        return ("en".equals(language) ? "Answer ONLY with JSON: " : "Antworte NUR mit JSON: ") + "{\"name\": \"...\", \"days\": {" + days + "}, \"changes\": [" + change + "]}";
    }

    /** Anfrage der Auswahl; {@code problems} aus der Prüfung des ersten Versuchs. */
    public static String prompt(Frame frame, List<Fact> facts, String language, List<String> problems) {
        boolean en = "en".equals(language);
        Map<String, Option> catalog = new LinkedHashMap<>();
        frame.days().forEach(day -> day.positions().forEach(p -> p.candidates().forEach(c -> catalog.putIfAbsent(c.id(), c))));
        String lines = catalog
            .values()
            .stream()
            .map(c -> c.id() + ": " + c.candidate().name(language) + " (" + c.exercise().equipment() + "; " + String.join(", ", c.candidate().muscles()) + ")")
            .collect(Collectors.joining("\n"));
        StringBuilder days = new StringBuilder();
        for (DayPlan day : frame.days()) {
            days.append(day.frame().key()).append(" = ").append(day.frame().label()).append('\n');
            for (Position p : day.positions()) {
                days.append("  ").append(p.key()).append(": ").append(p.compound() ? (en ? "compound" : "Grundübung") : (en ? "isolation" : "Isolation"));
                if (p.current() != null) {
                    days
                        .append(", ")
                        .append(en ? "current " : "bisher ")
                        .append(p.current().id())
                        .append(" ")
                        .append(p.currentSets())
                        .append("x")
                        .append(p.currentReps() == null ? "-" : p.currentReps());
                    if (p.currentRest() != null) {
                        // ohne die bisherige Pause könnte das Modell sie nicht beibehalten (eine geänderte braucht einen Grund)
                        days.append(en ? ", rest " : ", Pause ").append(p.currentRest()).append(" s");
                    }
                    if (p.mustReplace()) {
                        days.append(en ? ", MUST be replaced" : ", MUSS ersetzt werden");
                    } else if (p.fixed()) {
                        days.append(en ? ", keep" : ", beibehalten");
                    }
                }
                days.append(", ").append(en ? "allowed: " : "erlaubt: ").append(String.join(", ", p.ids())).append('\n');
            }
        }
        String factLines = facts.stream().map(f -> f.id() + ": " + f.text()).collect(Collectors.joining("\n"));
        PlanGenerator.Focus focus = frame.focus();
        String retry = problems.isEmpty() ? "" : (en ? "\n\nYour previous answer was invalid: " : "\n\nDeine vorige Antwort war ungültig: ") + String.join("; ", problems) + (en ? ". Correct it." : ". Korrigiere das.");
        String changes;
        if (!frame.update()) {
            changes = en
                ? "- For EVERY day exactly one entry in \"changes\" with position \"\", reason \"new_program\" (or \"user_request\" for a wish of the user) and a short explanation of the day that cites facts."
                : "- Für JEDEN Tag genau ein Eintrag in \"changes\" mit position \"\", reason \"new_program\" (oder \"user_request\" bei einem Wunsch der Person) und einer kurzen Erklärung des Tages, die sich auf Fakten stützt.";
        } else {
            changes = en
                ? "- At most " + frame.maxExchanges() + " exercises may be replaced. Every replaced exercise and every changed sets/reps/rest value needs one entry in \"changes\" (day, position, reason, explanation, facts). Unchanged positions need none."
                : "- Höchstens " + frame.maxExchanges() + " Übungen dürfen ersetzt werden. Jede ersetzte Übung und jede geänderte Satz-, Wiederholungs- oder Pausenzahl braucht einen Eintrag in \"changes\" (Tag, Position, Grund, Erklärung, Fakten). Unveränderte Positionen brauchen keinen.";
        }
        if (en) {
            return """
                You are an experienced personal trainer and design a weekly training program in English (%s, kind: %s).

                Days and positions (key: type, allowed exercise ids):
                %s
                Rules:
                - One exercise per position, each exercise at most once per day, only allowed ids.
                - Training focus %s: %d-%d reps, %d-%d s rest; the allowed ranges per position are fixed. 2 to 5 sets.
                %s
                - Reasons only from: %s. Explanations in 1 to 2 sentences; "facts" names only fact ids from the list below that support it.
                - A short program name.

                Facts (id: fact):
                %s

                Exercise catalog (id: name (equipment; muscles)):
                %s%s""".formatted(
                    frame.split().key(),
                    frame.kind(),
                    days.toString().strip(),
                    focus.label(language),
                    focus.reps().min(),
                    focus.reps().max(),
                    focus.rest().min(),
                    focus.rest().max(),
                    changes,
                    String.join(", ", REASONS),
                    factLines,
                    lines,
                    retry
                );
        }
        return """
            Du bist ein erfahrener Personal Trainer und erstellst ein Wochenprogramm auf Deutsch (%s, Art: %s).

            Tage und Positionen (Schlüssel: Art, erlaubte Übungs-IDs):
            %s
            Regeln:
            - Eine Übung je Position, jede Übung höchstens einmal je Tag, nur erlaubte IDs.
            - Trainingsfokus %s: %d–%d Wiederholungen, %d–%d s Pause; die erlaubten Bereiche je Position stehen fest. 2 bis 5 Sätze.
            %s
            - Gründe nur aus: %s. Erklärungen in 1–2 Sätzen; "facts" nennt nur Fakten-IDs aus der Liste unten, die sie stützen.
            - Ein kurzer Programmname.

            Fakten (ID: Fakt):
            %s

            Übungskatalog (ID: Name (Equipment; Muskeln)):
            %s%s""".formatted(
                frame.split().key(),
                frame.kind(),
                days.toString().strip(),
                focus.label(language),
                focus.reps().min(),
                focus.reps().max(),
                focus.rest().min(),
                focus.rest().max(),
                changes,
                String.join(", ", REASONS),
                factLines,
                lines,
                retry
            );
    }

    // --- Prüfung -----------------------------------------------------------------------------------------------------

    public record Chosen(Position position, Option exercise, int sets, int reps, int restSeconds) {
        boolean exchanged() {
            return position.current() != null && !position.current().id().equals(exercise.id());
        }

        boolean intensityChanged() {
            return (
                position.current() != null &&
                !exchanged() &&
                (!Integer.valueOf(sets).equals(position.currentSets()) ||
                    !Integer.valueOf(reps).equals(position.currentReps()) ||
                    (position.currentRest() != null && restSeconds != position.currentRest()))
            );
        }
    }

    public record ChosenDay(DayPlan day, List<Chosen> exercises) {}

    public record ChangeOut(String day, String position, String reason, String explanation, List<String> facts) {}

    public record Result(String name, List<ChosenDay> days, List<ChangeOut> changes) {}

    public record Check(Optional<Result> result, List<String> problems) {}

    /**
     * Prüft die Auswahl (docs/02 §3.7.9 Schritt 5): je Position eine erlaubte, im Tag noch nicht verwendete Übung mit
     * Werten im Bereich; Höchstzahl der Austausche, austauschpflichtige ersetzt, FR-16; jede Änderung mit Grund aus der
     * Liste, Erklärung und mindestens einem vorhandenen Fakt (TNFA-12); neues Programm: ein Eintrag je Tag.
     */
    public static Check check(String text, Frame frame, List<Fact> facts, JsonMapper json) {
        List<String> problems = new ArrayList<>();
        JsonNode root = PlanGenerator.firstObject(text, json).orElse(null);
        if (root == null) {
            return new Check(Optional.empty(), List.of("no JSON object"));
        }
        JsonNode daysNode = root.path("days");
        Set<String> factIds = facts.stream().map(Fact::id).collect(Collectors.toSet());
        List<ChosenDay> chosenDays = new ArrayList<>();
        for (int d = 0; d < frame.days().size(); d++) {
            DayPlan day = frame.days().get(d);
            JsonNode dayNode = daysNode.isArray() ? daysNode.path(d) : daysNode.path(day.frame().key());
            JsonNode exercises = dayNode.path("exercises");
            List<Chosen> chosen = new ArrayList<>();
            Set<String> used = new HashSet<>();
            int index = 0;
            for (Position position : day.positions()) {
                JsonNode item = exercises.isArray() ? exercises.path(index) : exercises.path(position.key());
                index++;
                String where = day.frame().key() + "." + position.key();
                if (item.isMissingNode() || !item.isObject()) {
                    problems.add(where + " is missing");
                    continue;
                }
                String id = item.path("exerciseId").asString("");
                if (!position.ids().contains(id)) {
                    problems.add(where + ": exerciseId not allowed");
                    continue;
                }
                if (!used.add(id)) {
                    problems.add(where + ": exercise used twice in the day");
                    continue;
                }
                Integer sets = integer(item.path("sets"));
                Integer reps = integer(item.path("reps"));
                Integer rest = integer(item.path("restSeconds"));
                if (sets == null || sets < PlanGenerator.MIN_SETS || sets > PlanGenerator.MAX_SETS) {
                    problems.add(where + ": sets must be " + PlanGenerator.MIN_SETS + "-" + PlanGenerator.MAX_SETS);
                }
                if (reps == null || !position.reps().contains(reps)) {
                    problems.add(where + ": reps must be " + position.reps().min() + "-" + position.reps().max());
                }
                if (rest == null || !position.rest().contains(rest)) {
                    problems.add(where + ": restSeconds must be " + position.rest().min() + "-" + position.rest().max());
                }
                if (sets != null && reps != null && rest != null) {
                    Option option = position.candidates().stream().filter(c -> c.id().equals(id)).findFirst().orElseThrow();
                    chosen.add(new Chosen(position, option, sets, reps, rest));
                }
            }
            if (day.positions().isEmpty()) {
                problems.add(day.frame().key() + " has no exercises");
            }
            chosenDays.add(new ChosenDay(day, List.copyOf(chosen)));
        }

        List<ChangeOut> changes = new ArrayList<>();
        JsonNode changesNode = root.path("changes");
        if (changesNode.isArray()) {
            for (JsonNode node : changesNode) {
                String day = node.path("day").asString("");
                String position = node.path("position").asString(NO_POSITION);
                String reason = node.path("reason").asString("");
                String explanation = node.path("explanation").asString("").strip();
                List<String> cited = new ArrayList<>();
                node.path("facts").forEach(f -> cited.add(f.asString("")));
                String where = "change " + day + "." + position;
                if (frame.days().stream().noneMatch(d -> d.frame().key().equals(day))) {
                    problems.add(where + ": unknown day");
                    continue;
                }
                if (!REASONS.contains(reason)) {
                    problems.add(where + ": reason must be one of " + String.join(", ", REASONS));
                }
                if (explanation.isEmpty()) {
                    problems.add(where + ": explanation missing");
                }
                if (cited.isEmpty() || !factIds.containsAll(cited)) {
                    problems.add(where + ": facts must name existing fact ids");
                }
                changes.add(new ChangeOut(day, position, reason, abbreviate(explanation, MAX_EXPLANATION), List.copyOf(new LinkedHashSet<>(cited))));
            }
        } else {
            problems.add("changes missing");
        }

        if (!frame.update()) {
            for (DayPlan day : frame.days()) {
                if (changes.stream().noneMatch(c -> c.day().equals(day.frame().key()))) {
                    problems.add("change for " + day.frame().key() + " is missing");
                }
            }
        } else {
            int exchanges = 0;
            for (ChosenDay day : chosenDays) {
                for (Chosen item : day.exercises()) {
                    String key = day.day().frame().key();
                    Optional<ChangeOut> change = changes.stream().filter(c -> c.day().equals(key) && c.position().equals(item.position().key())).findFirst();
                    if (item.exchanged()) {
                        exchanges++;
                        if (change.isEmpty()) {
                            problems.add("change for " + key + "." + item.position().key() + " is missing");
                        } else if (!similar(item.position().current(), item.exercise()) && !FREE_REPLACEMENT.contains(change.get().reason())) {
                            problems.add(key + "." + item.position().key() + ": replacement needs the same movement pattern or primary muscle");
                        }
                    } else if (item.intensityChanged() && change.isEmpty()) {
                        problems.add("change for " + key + "." + item.position().key() + " is missing");
                    }
                    if (item.position().mustReplace() && !item.exchanged()) {
                        problems.add(key + "." + item.position().key() + " must be replaced");
                    }
                }
            }
            if (exchanges > frame.maxExchanges()) {
                problems.add("at most " + frame.maxExchanges() + " exercises may be replaced, got " + exchanges);
            }
        }
        if (!problems.isEmpty()) {
            return new Check(Optional.empty(), List.copyOf(new LinkedHashSet<>(problems)));
        }
        String name = root.path("name").isString() ? abbreviate(root.path("name").asString().strip(), 60) : "";
        return new Check(Optional.of(new Result(name, List.copyOf(chosenDays), List.copyOf(changes))), List.of());
    }

    /** FR-16: gleiches Bewegungsmuster oder gleiche Hauptmuskelgruppe. */
    static boolean similar(Option before, Option after) {
        return (
            (before.pattern() != null && before.pattern().equals(after.pattern())) ||
            (before.primaryMuscle() != null && before.primaryMuscle().equals(after.primaryMuscle()))
        );
    }

    // --- Auswertung --------------------------------------------------------------------------------------------------

    /** Eine Einheit mit der Übung: bester Satz und Status ({@code skipped}, {@code added}, {@code replaced} oder leer). */
    public record Occurrence(Instant at, BigDecimal bestKg, Integer bestReps, String status) {}

    /**
     * Auswertung einer Übung seit Versionsbeginn (FA-PROG-09). {@code first…}/{@code last…}: bester Satz der ersten und
     * letzten Einheit mit Sätzen; {@code bestKg}/{@code bestReps}: bester Satz insgesamt (für Zielgewichte).
     */
    public record ExerciseStats(
        UUID exerciseId,
        int sessions,
        int skipped,
        int added,
        BigDecimal firstKg,
        Integer firstReps,
        BigDecimal lastKg,
        Integer lastReps,
        boolean stagnated
    ) {
        public boolean oftenSkipped() {
            return skipped >= 3 && skipped * 2 >= sessions;
        }

        public boolean progressed() {
            return firstKg != null && lastKg != null && (lastKg.compareTo(firstKg) > 0 || (lastKg.compareTo(firstKg) == 0 && lastReps != null && firstReps != null && lastReps > firstReps));
        }
    }

    public static ExerciseStats stats(UUID exerciseId, List<Occurrence> occurrences) {
        List<Occurrence> ordered = occurrences.stream().sorted(Comparator.comparing(Occurrence::at)).toList();
        int skipped = (int) ordered.stream().filter(o -> "skipped".equals(o.status())).count();
        int added = (int) ordered.stream().filter(o -> "added".equals(o.status())).count();
        List<Occurrence> done = ordered.stream().filter(o -> !"skipped".equals(o.status()) && (o.bestKg() != null || o.bestReps() != null)).toList();
        Occurrence first = done.isEmpty() ? null : done.getFirst();
        Occurrence last = done.isEmpty() ? null : done.getLast();
        return new ExerciseStats(
            exerciseId,
            ordered.size(),
            skipped,
            added,
            first == null ? null : first.bestKg(),
            first == null ? null : first.bestReps(),
            last == null ? null : last.bestKg(),
            last == null ? null : last.bestReps(),
            stagnated(done)
        );
    }

    /**
     * FR-14: stagniert, wenn über mindestens drei Einheiten weder Gewicht noch Wiederholungen beim besten Satz über den
     * Stand davor (bzw. die erste der drei) steigen.
     */
    static boolean stagnated(List<Occurrence> done) {
        if (done.size() < 3) {
            return false;
        }
        int start = done.size() >= 4 ? done.size() - 4 : 0;
        Occurrence reference = done.get(start);
        for (int i = start + 1; i < done.size(); i++) {
            if (better(done.get(i), reference)) {
                return false;
            }
        }
        return true;
    }

    private static boolean better(Occurrence candidate, Occurrence reference) {
        int weight = compare(candidate.bestKg(), reference.bestKg());
        if (weight != 0) {
            return weight > 0;
        }
        return candidate.bestReps() != null && (reference.bestReps() == null || candidate.bestReps() > reference.bestReps());
    }

    private static int compare(BigDecimal a, BigDecimal b) {
        return (a == null ? BigDecimal.ZERO : a).compareTo(b == null ? BigDecimal.ZERO : b);
    }

    /**
     * Art einer Aktualisierung (FA-PROG-05a): Umbau, wenn eine Übung ersetzt werden muss, häufig übersprungen wird oder
     * die Person etwas wünscht; sonst reine Intensitätsanpassung (Stagnation zuerst über Sätze und Wiederholungen, FR-14).
     */
    public static String updateKind(boolean mustReplace, Collection<ExerciseStats> stats, boolean wish) {
        if (mustReplace || wish || stats.stream().anyMatch(ExerciseStats::oftenSkipped)) {
            return "rebuild";
        }
        return "intensity";
    }

    // --- Zielgewichte ------------------------------------------------------------------------------------------------

    /** Gewichtsbereich und Schritt des Geräts im Gym (leer = ohne Angabe). */
    public record DeviceRange(BigDecimal stepKg, BigDecimal minKg, BigDecimal maxKg) {
        public static final DeviceRange NONE = new DeviceRange(null, null, null);
    }

    /**
     * Zielgewicht für {@code reps} Wiederholungen aus dem letzten besten Satz (Epley: 1RM = Gewicht × (1 + Wdh./30),
     * Ziel = 1RM / (1 + Ziel-Wdh./30)), gerundet auf die Schritte und in den Bereich des Geräts (FR-17). Ohne Historie mit
     * Gewicht leer.
     */
    public static BigDecimal targetWeight(ExerciseStats stats, int reps, DeviceRange device) {
        if (stats == null || stats.lastKg() == null || stats.lastKg().signum() <= 0) {
            return null;
        }
        int done = stats.lastReps() == null || stats.lastReps() <= 0 ? reps : stats.lastReps();
        double oneRepMax = stats.lastKg().doubleValue() * (1 + done / 30.0);
        double target = oneRepMax / (1 + reps / 30.0);
        BigDecimal value = BigDecimal.valueOf(target).setScale(2, RoundingMode.HALF_UP);
        BigDecimal step = device.stepKg() != null && device.stepKg().signum() > 0 ? device.stepKg() : new BigDecimal("2.5");
        return WeightSteps.fit(value, step, device.minKg(), device.maxKg());
    }

    // --- Hilfen ------------------------------------------------------------------------------------------------------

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

    static String abbreviate(String text, int max) {
        return text.length() <= max ? text : text.substring(0, max);
    }

    static String lower(String text) {
        return text == null ? "" : text.toLowerCase(Locale.ROOT);
    }
}
