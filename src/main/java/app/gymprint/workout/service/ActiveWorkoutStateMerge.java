package app.gymprint.workout.service;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

/**
 * Zusammenführen zweier Stände des aktiven Trainings (#72, ADR 0045, docs/02 §3.6): Der jüngere Stand gewinnt im
 * Ganzen (aktuelle Übung, Pause, Timer, Werte), erfasste Sätze aber je Satz. Ein Satz, den nur der ältere Stand kennt,
 * bleibt erhalten, außer einer der beiden Stände hat ihn zurückgenommen oder gelöscht ({@code removedSetIds}). Ebenso
 * bleibt eine Übung erhalten, die nur der ältere kennt (spontan hinzugefügt, nach einem Artwechsel geteilt).
 *
 * <p>So geht nichts verloren, was ein Gerät vor der Übernahme durch ein anderes noch erfasst, aber nicht übertragen
 * hat; Restkonflikte (derselbe Satz auf beiden Geräten erfasst) stehen danach als zwei Sätze da und lassen sich
 * löschen.
 */
final class ActiveWorkoutStateMerge {

    static final String EXERCISES = "exercises";
    static final String SETS = "loggedSets";
    static final String REMOVED = "removedSetIds";

    /** Höchstzahl gemerkter zurückgenommener Sätze; ältere fallen heraus (der Stand ist begrenzt). */
    static final int MAX_REMOVED = 500;

    private ActiveWorkoutStateMerge() {}

    /** Ergebnis aus einem älteren und einem jüngeren Stand; ohne Unterschied der jüngere unverändert. */
    @SuppressWarnings("unchecked")
    static Map<String, Object> merge(Map<String, Object> older, Map<String, Object> newer) {
        Set<String> removed = new LinkedHashSet<>(ids(older.get(REMOVED)));
        removed.addAll(ids(newer.get(REMOVED)));
        List<Map<String, Object>> olderExercises = exercises(older);
        List<Map<String, Object>> newerExercises = exercises(newer);
        Map<String, Map<String, Object>> olderById = new LinkedHashMap<>();
        for (Map<String, Object> exercise : olderExercises) {
            olderById.putIfAbsent(String.valueOf(exercise.get("id")), exercise);
        }

        boolean changed = false;
        List<Map<String, Object>> result = new ArrayList<>();
        Set<String> present = new LinkedHashSet<>();
        for (Map<String, Object> exercise : newerExercises) {
            String id = String.valueOf(exercise.get("id"));
            present.add(id);
            Map<String, Object> other = olderById.get(id);
            List<Map<String, Object>> sets = sets(exercise);
            List<Map<String, Object>> merged = mergedSets(sets, other == null ? List.of() : sets(other), removed);
            if (merged.equals(sets)) {
                result.add(exercise);
            } else {
                Map<String, Object> copy = new LinkedHashMap<>(exercise);
                copy.put(SETS, merged);
                result.add(copy);
                changed = true;
            }
        }
        // Übungen nur im älteren Stand: nach ihrer Vorgängerin einfügen, sonst am Anfang
        String before = null;
        for (Map<String, Object> exercise : olderExercises) {
            String id = String.valueOf(exercise.get("id"));
            if (present.contains(id)) {
                before = id;
                continue;
            }
            Map<String, Object> copy = new LinkedHashMap<>(exercise);
            copy.put(SETS, mergedSets(sets(exercise), List.of(), removed));
            int at = 0;
            if (before != null) {
                for (int index = 0; index < result.size(); index++) {
                    if (before.equals(String.valueOf(result.get(index).get("id")))) {
                        at = index + 1;
                    }
                }
            }
            result.add(at, copy);
            present.add(id);
            before = id;
            changed = true;
        }
        List<String> removedList = new ArrayList<>(removed);
        if (removedList.size() > MAX_REMOVED) {
            removedList = removedList.subList(removedList.size() - MAX_REMOVED, removedList.size());
        }
        boolean removedChanged = !removedList.equals(ids(newer.get(REMOVED)));
        if (!changed && !removedChanged) {
            return newer;
        }
        Map<String, Object> state = new LinkedHashMap<>(newer);
        state.put(EXERCISES, result);
        if (!removedList.isEmpty()) {
            state.put(REMOVED, removedList);
        }
        return state;
    }

    /** Sätze des jüngeren Stands, ergänzt um Sätze nur im älteren; zurückgenommene fallen heraus, Ordnung nach Abschluss. */
    private static List<Map<String, Object>> mergedSets(
        List<Map<String, Object>> newer,
        List<Map<String, Object>> older,
        Set<String> removed
    ) {
        Set<String> known = new LinkedHashSet<>();
        List<Map<String, Object>> result = new ArrayList<>();
        for (Map<String, Object> set : newer) {
            String id = String.valueOf(set.get("id"));
            if (!removed.contains(id) && known.add(id)) {
                result.add(set);
            }
        }
        boolean added = false;
        for (Map<String, Object> set : older) {
            String id = String.valueOf(set.get("id"));
            if (!removed.contains(id) && known.add(id)) {
                result.add(set);
                added = true;
            }
        }
        if (added) {
            // Zeitstempel in ISO 8601 vom Gerät; stabile Sortierung lässt gleich alte Sätze in ihrer Reihenfolge
            result.sort(Comparator.comparing(set -> Objects.toString(set.get("completedAt"), "")));
        }
        return result;
    }

    @SuppressWarnings("unchecked")
    private static List<Map<String, Object>> exercises(Map<String, Object> state) {
        if (!(state.get(EXERCISES) instanceof List<?> list)) {
            return List.of();
        }
        List<Map<String, Object>> result = new ArrayList<>();
        for (Object item : list) {
            if (item instanceof Map<?, ?> map) {
                result.add((Map<String, Object>) map);
            }
        }
        return result;
    }

    @SuppressWarnings("unchecked")
    private static List<Map<String, Object>> sets(Map<String, Object> exercise) {
        if (!(exercise.get(SETS) instanceof List<?> list)) {
            return List.of();
        }
        List<Map<String, Object>> result = new ArrayList<>();
        for (Object item : list) {
            if (item instanceof Map<?, ?> map) {
                result.add((Map<String, Object>) map);
            }
        }
        return result;
    }

    private static List<String> ids(Object value) {
        if (!(value instanceof List<?> list)) {
            return List.of();
        }
        List<String> result = new ArrayList<>();
        for (Object item : list) {
            if (item instanceof String id) {
                result.add(id);
            }
        }
        return result;
    }
}
