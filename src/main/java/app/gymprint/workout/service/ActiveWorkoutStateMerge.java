package app.gymprint.workout.service;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

/**
 * Zusammenführen zweier Stände des aktiven Trainings (#72, ADR 0045, docs/02 §3.6): Der jüngere Stand gewinnt im
 * Ganzen (aktuelle Übung, Pause, Timer, Werte), erfasste Sätze aber je Satz. Ein Satz, den nur der ältere Stand kennt,
 * bleibt erhalten, außer einer der beiden Stände hat ihn zurückgenommen oder gelöscht ({@code removedSetIds}). Ebenso
 * bleibt eine Übung erhalten, die nur der ältere kennt (spontan hinzugefügt, nach einem Artwechsel geteilt).
 *
 * <ul>
 *   <li>Hat der jüngere Stand eine Übung ohne erfasste Sätze ersetzt oder ihre Art gewechselt (gleiche ID, andere
 *       Übung bzw. Art), gehören Sätze des älteren nicht zur neuen Übung: Sie bleiben als eigene Übung davor stehen,
 *       wie beim Ersetzen mit erfassten Sätzen.
 *   <li>Haben beide Stände an derselben Übung Sätze erfasst, die der andere nicht kennt, kann derselbe Satz doppelt da
 *       sein (auf beiden Geräten erfasst). Ob es zwei Sätze waren, weiß nur die Person: Beide bleiben, gekennzeichnet in
 *       {@code possibleDuplicateSetIds}; die Person löscht einen oder behält beide.
 *   <li>{@code currentIndex} zeigt nach dem Einfügen weiter auf die aktuelle Übung des jüngeren Stands.
 * </ul>
 */
final class ActiveWorkoutStateMerge {

    static final String EXERCISES = "exercises";
    static final String SETS = "loggedSets";
    static final String REMOVED = "removedSetIds";
    static final String DUPLICATES = "possibleDuplicateSetIds";
    static final String CURRENT = "currentIndex";

    /** Höchstzahl gemerkter zurückgenommener Sätze; ältere fallen heraus (der Stand ist begrenzt). */
    static final int MAX_REMOVED = 500;

    private ActiveWorkoutStateMerge() {}

    /** Ergebnis aus einem älteren und einem jüngeren Stand; ohne Unterschied der jüngere unverändert. */
    static Map<String, Object> merge(Map<String, Object> older, Map<String, Object> newer) {
        Set<String> removed = new LinkedHashSet<>(ids(older.get(REMOVED)));
        removed.addAll(ids(newer.get(REMOVED)));
        List<Map<String, Object>> newerExercises = exercises(newer);
        // Ein Satz gehört genau einer Übung: Was der jüngere irgendwo kennt, kommt nicht ein zweites Mal dazu
        Set<String> newerSetIds = setIds(newerExercises);
        Map<String, Map<String, Object>> newerById = new LinkedHashMap<>();
        for (Map<String, Object> exercise : newerExercises) {
            newerById.putIfAbsent(idOf(exercise), exercise);
        }
        // Ersetzt oder Art gewechselt ohne erfasste Sätze (gleiche ID, andere Übung bzw. Art): Sätze des älteren
        // bleiben bei ihrer Übung, als eigene Übung davor; ohne solche Sätze ist die alte Übung abgelöst
        List<Map<String, Object>> olderExercises = new ArrayList<>();
        for (Map<String, Object> exercise : exercises(older)) {
            Map<String, Object> other = newerById.get(idOf(exercise));
            if (other == null || sameExercise(exercise, other)) {
                olderExercises.add(exercise);
            } else {
                Map<String, Object> split = splitOff(exercise, removed, newerSetIds);
                if (split != null) {
                    olderExercises.add(split);
                }
            }
        }
        Map<String, Map<String, Object>> olderById = new LinkedHashMap<>();
        for (Map<String, Object> exercise : olderExercises) {
            olderById.putIfAbsent(idOf(exercise), exercise);
        }
        Set<String> olderSetIds = setIds(exercises(older));

        boolean changed = false;
        List<Map<String, Object>> result = new ArrayList<>();
        Set<String> present = new LinkedHashSet<>();
        for (Map<String, Object> exercise : newerExercises) {
            String id = idOf(exercise);
            present.add(id);
            Map<String, Object> other = olderById.get(id);
            List<Map<String, Object>> sets = sets(exercise);
            List<Map<String, Object>> olderOnly = other == null ? List.of() : unknownSets(sets(other), removed, newerSetIds);
            List<Map<String, Object>> merged = mergedSets(sets, olderOnly, removed);
            List<String> duplicates = duplicates(exercise, merged, olderOnly, olderSetIds, removed);
            if (merged.equals(sets) && duplicates.equals(ids(exercise.get(DUPLICATES)))) {
                result.add(exercise);
            } else {
                Map<String, Object> copy = new LinkedHashMap<>(exercise);
                copy.put(SETS, merged);
                if (duplicates.isEmpty()) {
                    copy.remove(DUPLICATES);
                } else {
                    copy.put(DUPLICATES, duplicates);
                }
                result.add(copy);
                changed = true;
            }
        }
        // Übungen nur im älteren Stand: nach ihrer Vorgängerin einfügen, sonst am Anfang
        String before = null;
        for (Map<String, Object> exercise : olderExercises) {
            String id = idOf(exercise);
            if (present.contains(id)) {
                before = id;
                continue;
            }
            Map<String, Object> copy = new LinkedHashMap<>(exercise);
            copy.put(SETS, mergedSets(unknownSets(sets(exercise), removed, newerSetIds), List.of(), removed));
            copy.remove(DUPLICATES);
            int at = 0;
            if (before != null) {
                for (int index = 0; index < result.size(); index++) {
                    if (before.equals(idOf(result.get(index)))) {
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
        // Eingefügte Übungen verschieben die Positionen: die aktuelle Übung des jüngeren Stands bleibt aktuell
        if (newer.get(CURRENT) instanceof Number index && index.intValue() >= 0 && index.intValue() < newerExercises.size()) {
            String current = idOf(newerExercises.get(index.intValue()));
            for (int position = 0; position < result.size(); position++) {
                if (current.equals(idOf(result.get(position)))) {
                    state.put(CURRENT, position);
                    break;
                }
            }
        }
        return state;
    }

    /** Gleiche Übung in gleicher Art; sonst hat ein Stand sie ohne erfasste Sätze ersetzt oder die Art gewechselt. */
    private static boolean sameExercise(Map<String, Object> one, Map<String, Object> other) {
        return (
            Objects.equals(one.get("exerciseId"), other.get("exerciseId")) &&
            Objects.equals(one.get("trackingType"), other.get("trackingType"))
        );
    }

    /**
     * Die Übung des älteren Stands mit ihren Sätzen, die der jüngere nicht kennt, als eigene Übung (ID aus der bisherigen
     * abgeleitet, damit wiederholtes Zusammenführen sie wiederfindet); ohne solche Sätze {@code null}. Wie beim Ersetzen
     * mit erfassten Sätzen behält sie nur die erledigten Zielsätze.
     */
    private static Map<String, Object> splitOff(Map<String, Object> older, Set<String> removed, Set<String> newerSetIds) {
        List<Map<String, Object>> sets = mergedSets(unknownSets(sets(older), removed, newerSetIds), List.of(), removed);
        if (sets.isEmpty()) {
            return null;
        }
        Map<String, Object> copy = new LinkedHashMap<>(older);
        String key = "gymprint/merged-exercise/" + idOf(older) + "/" + older.get("exerciseId") + "/" + older.get("trackingType");
        copy.put("id", UUID.nameUUIDFromBytes(key.getBytes(StandardCharsets.UTF_8)).toString());
        copy.put(SETS, sets);
        copy.remove("draft");
        copy.remove("mark");
        copy.remove(DUPLICATES);
        if (older.get("targets") instanceof List<?> targets) {
            long work = sets.stream().filter(set -> !"warmup".equals(set.get("setType"))).count();
            boolean sided = sets.stream().anyMatch(set -> set.get("side") != null);
            int keep = (int) Math.min(targets.size(), work % 2 == 1 && sided ? work + 1 : work);
            copy.put("targets", new ArrayList<>(targets.subList(0, keep)));
        }
        return copy;
    }

    /** Sätze, die weder zurückgenommen sind noch im jüngeren Stand stehen. */
    private static List<Map<String, Object>> unknownSets(List<Map<String, Object>> sets, Set<String> removed, Set<String> known) {
        List<Map<String, Object>> result = new ArrayList<>();
        for (Map<String, Object> set : sets) {
            String id = idOf(set);
            if (!removed.contains(id) && !known.contains(id)) {
                result.add(set);
            }
        }
        return result;
    }

    /**
     * Vielleicht doppelt erfasst: Kommen Sätze des älteren Stands hinzu, während der jüngere an derselben Übung Sätze hat,
     * die der ältere nicht kennt, haben beide Geräte unabhängig voneinander erfasst. Gekennzeichnet bleiben bisher
     * gekennzeichnete Sätze, die es noch gibt, dazu beide Seiten; mit weniger als zwei entfällt das Kennzeichen.
     */
    private static List<String> duplicates(
        Map<String, Object> newer,
        List<Map<String, Object>> merged,
        List<Map<String, Object>> olderOnly,
        Set<String> olderSetIds,
        Set<String> removed
    ) {
        Set<String> remaining = new LinkedHashSet<>();
        for (Map<String, Object> set : merged) {
            remaining.add(idOf(set));
        }
        Set<String> result = new LinkedHashSet<>();
        for (String id : ids(newer.get(DUPLICATES))) {
            if (remaining.contains(id)) {
                result.add(id);
            }
        }
        List<String> newerOnly = new ArrayList<>();
        for (Map<String, Object> set : sets(newer)) {
            String id = idOf(set);
            if (!olderSetIds.contains(id) && !removed.contains(id)) {
                newerOnly.add(id);
            }
        }
        if (!olderOnly.isEmpty() && !newerOnly.isEmpty()) {
            for (Map<String, Object> set : merged) {
                String id = idOf(set);
                if (newerOnly.contains(id) || olderOnly.stream().anyMatch(other -> id.equals(idOf(other)))) {
                    result.add(id);
                }
            }
        }
        // Ein einzelner gekennzeichneter Satz hat kein Gegenüber mehr (der andere ist gelöscht)
        return result.size() < 2 ? List.of() : new ArrayList<>(result);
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
            String id = idOf(set);
            if (!removed.contains(id) && known.add(id)) {
                result.add(set);
            }
        }
        boolean added = false;
        for (Map<String, Object> set : older) {
            String id = idOf(set);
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

    private static Set<String> setIds(List<Map<String, Object>> exercises) {
        Set<String> result = new LinkedHashSet<>();
        for (Map<String, Object> exercise : exercises) {
            for (Map<String, Object> set : sets(exercise)) {
                result.add(idOf(set));
            }
        }
        return result;
    }

    private static String idOf(Map<String, Object> item) {
        return String.valueOf(item.get("id"));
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
