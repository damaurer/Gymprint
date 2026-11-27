package app.gymprint.gym.service;

import java.util.ArrayList;
import java.util.Collection;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;

/**
 * Regel FR-11 und Ersatz nach FR-16 für die Ausführbarkeit von Übungen je Gym (#85, ADR 0058). Gleich mit
 * {@code core/gyms/executability.ts} im Client; beide gegen {@code docs/formate/ausfuehrbarkeit-fixtures.json}
 * getestet. Neue Regel zuerst als Fall dort.
 *
 * <p>Ausführbar sind gelistete Übungen
 *
 * <ul>
 *   <li>mit Equipment {@code bodyweight} (in jedem Gym, FA-GYM-05) oder mit einer Ergänzung ohne Gerät ({@code anywhere}),
 *   <li>über jedes Gerät mit Status {@code available}, dem die Übung über seinen Datensatz zugeordnet ist,
 *   <li>über jedes verfügbare Gerät, an dem die Übung nur für dieses Gym ergänzt ist.
 * </ul>
 *
 * Ausschlüsse gehen immer vor: mit Gerät fällt nur dieses Gerät weg, ohne Gerät die Übung im ganzen Gym. Für eine
 * Person mit eigenen offenen Meldungen fallen die gemeldeten Geräte weg ({@link #forViewer}); bleibt keins und ist die
 * Übung nicht {@code anywhere}, ist sie für sie nicht ausführbar. IDs sind Texte, damit Server und Client gleich sortieren.
 */
public final class ExecutabilityRules {

    /** Equipment der Bibliothek, das kein Gerät braucht. */
    public static final String BODYWEIGHT = "bodyweight";
    public static final String ADDED = "added";
    public static final String EXCLUDED = "excluded";
    public static final String AVAILABLE = "available";

    /** Bewegungsmuster ohne Aussage über die Übung; sie zählen nicht als „gleiches Muster“ (wie im Client). */
    private static final Set<String> VAGUE_PATTERNS = Set.of("", "other", "mixed");

    private ExecutabilityRules() {}

    /** Gelistete Übung (aktiv, nicht abgelehnt, nicht zusammengeführt) mit ihrem Equipment. */
    public record ExerciseRef(String id, String equipment) {}

    /** Gerät im Gym mit wirksamem Status und den Übungen seines Datensatzes. */
    public record EquipmentRef(String id, String status, List<String> exerciseIds) {}

    /** Anpassung je Gym; {@code equipmentId} leer heißt „im ganzen Gym“. */
    public record OverrideRef(String exerciseId, String kind, String equipmentId) {}

    /** Ausführbare Übung: über diese Geräte (sortiert) und/oder ohne Gerät. */
    public record Executable(String exerciseId, List<String> equipmentIds, boolean anywhere) {}

    /** Ausführbare Übungen des Gyms, nach Übungs-ID sortiert. */
    public static List<Executable> compute(Collection<ExerciseRef> exercises, Collection<EquipmentRef> equipment, Collection<OverrideRef> overrides) {
        Map<String, ExerciseRef> listed = new HashMap<>();
        exercises.forEach(exercise -> listed.put(exercise.id(), exercise));
        Set<String> available = new HashSet<>();
        Map<String, Set<String>> devices = new TreeMap<>();
        Set<String> anywhere = new HashSet<>();
        for (EquipmentRef item : equipment) {
            if (!AVAILABLE.equals(item.status())) {
                continue;
            }
            available.add(item.id());
            for (String exerciseId : item.exerciseIds()) {
                if (listed.containsKey(exerciseId)) {
                    devices.computeIfAbsent(exerciseId, key -> new TreeSet<>()).add(item.id());
                }
            }
        }
        for (ExerciseRef exercise : exercises) {
            if (BODYWEIGHT.equals(exercise.equipment())) {
                anywhere.add(exercise.id());
            }
        }
        for (OverrideRef override : overrides) {
            if (!ADDED.equals(override.kind()) || !listed.containsKey(override.exerciseId())) {
                continue;
            }
            if (override.equipmentId() == null) {
                anywhere.add(override.exerciseId());
            } else if (available.contains(override.equipmentId())) {
                devices.computeIfAbsent(override.exerciseId(), key -> new TreeSet<>()).add(override.equipmentId());
            }
        }
        Set<String> excludedEverywhere = new HashSet<>();
        for (OverrideRef override : overrides) {
            if (!EXCLUDED.equals(override.kind())) {
                continue;
            }
            if (override.equipmentId() == null) {
                excludedEverywhere.add(override.exerciseId());
            } else {
                Set<String> on = devices.get(override.exerciseId());
                if (on != null) {
                    on.remove(override.equipmentId());
                }
            }
        }
        Set<String> ids = new TreeSet<>(devices.keySet());
        ids.addAll(anywhere);
        List<Executable> result = new ArrayList<>();
        for (String id : ids) {
            if (excludedEverywhere.contains(id)) {
                continue;
            }
            List<String> on = List.copyOf(devices.getOrDefault(id, Set.of()));
            boolean free = anywhere.contains(id);
            if (free || !on.isEmpty()) {
                result.add(new Executable(id, on, free));
            }
        }
        return result;
    }

    /**
     * Ergebnis für eine Person (FR-11, FA-GYM-13): Geräte aus ihren offenen Meldungen ({@code ownReports}: Gerät →
     * gemeldeter Status) fallen weg.
     */
    public static List<Executable> forViewer(List<Executable> executable, Map<String, String> ownReports) {
        if (ownReports.isEmpty()) {
            return executable;
        }
        List<Executable> result = new ArrayList<>();
        for (Executable item : executable) {
            List<String> on = item.equipmentIds().stream().filter(id -> ownReports.getOrDefault(id, AVAILABLE).equals(AVAILABLE)).toList();
            if (item.anywhere() || !on.isEmpty()) {
                result.add(new Executable(item.exerciseId(), on, item.anywhere()));
            }
        }
        return result;
    }

    /** Übung für den Ersatz: Name in der Sprache der Anfrage, Bewegungsmuster, Muskelgruppen (erste = primär). */
    public record Candidate(String id, String name, String movementPattern, List<String> muscleGroups) {}

    /**
     * Ersatzübungen nach FR-16 (wie {@code replacementCandidates} im Client, aber nur ausführbare): gleiches
     * Bewegungsmuster oder gleiche primäre Muskelgruppe; vorn, was beides teilt, dann das Muster, dann die Muskelgruppe,
     * bei Gleichstand mehr gemeinsame Muskelgruppen, dann der Name.
     */
    public static List<String> replacements(
        Candidate original,
        Collection<Candidate> candidates,
        Set<String> executable,
        Set<String> exclude,
        int limit,
        Comparator<String> names
    ) {
        String pattern = original.movementPattern() == null || VAGUE_PATTERNS.contains(original.movementPattern()) ? null : original.movementPattern();
        String primary = original.muscleGroups().isEmpty() ? null : original.muscleGroups().getFirst();
        Set<String> muscles = new HashSet<>(original.muscleGroups());
        record Scored(Candidate candidate, int score, long shared) {}
        List<Scored> scored = new ArrayList<>();
        for (Candidate candidate : candidates) {
            if (candidate.id().equals(original.id()) || exclude.contains(candidate.id()) || !executable.contains(candidate.id())) {
                continue;
            }
            boolean samePattern = pattern != null && pattern.equals(candidate.movementPattern());
            boolean samePrimary = primary != null && !candidate.muscleGroups().isEmpty() && primary.equals(candidate.muscleGroups().getFirst());
            if (!samePattern && !samePrimary) {
                continue;
            }
            long shared = candidate.muscleGroups().stream().filter(muscles::contains).count();
            scored.add(new Scored(candidate, (samePattern ? 2 : 0) + (samePrimary ? 1 : 0), shared));
        }
        return scored
            .stream()
            .sorted(
                Comparator.comparingInt(Scored::score)
                    .reversed()
                    .thenComparing(Comparator.comparingLong(Scored::shared).reversed())
                    .thenComparing(item -> item.candidate().name(), names)
            )
            .limit(limit)
            .map(item -> item.candidate().id())
            .toList();
    }
}
