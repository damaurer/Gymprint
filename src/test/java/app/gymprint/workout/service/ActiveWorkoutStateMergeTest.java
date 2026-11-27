package app.gymprint.workout.service;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

/** Zusammenführen je Satz beim Fortsetzen auf einem anderen Gerät (#72, ADR 0045). */
class ActiveWorkoutStateMergeTest {

    @Test
    void theNewerStateWinsButKeepsSetsOnlyTheOlderKnows() {
        Map<String, Object> older = state(0, List.of(exercise("a", set("s1", "10:00"), set("s2", "10:03"))));
        Map<String, Object> newer = state(1, List.of(exercise("a", set("s1", "10:00"), set("s3", "10:06"))));

        Map<String, Object> merged = ActiveWorkoutStateMerge.merge(older, newer);

        assertThat(merged.get("currentIndex")).isEqualTo(1);
        assertThat(setIds(merged, 0)).containsExactly("s1", "s2", "s3");
    }

    @Test
    void removedSetsStayRemovedOnBothSides() {
        Map<String, Object> older = state(0, List.of(exercise("a", set("s1", "10:00"), set("s2", "10:03"))));
        Map<String, Object> newer = state(0, List.of(exercise("a", set("s1", "10:00"))));
        newer.put("removedSetIds", List.of("s2"));
        assertThat(ActiveWorkoutStateMerge.merge(older, newer)).isSameAs(newer);

        // Zurückgenommen im älteren Stand: auch aus dem jüngeren entfernt
        Map<String, Object> undone = state(0, List.of(exercise("a", set("s1", "10:00"))));
        undone.put("removedSetIds", List.of("s9"));
        Map<String, Object> current = state(0, List.of(exercise("a", set("s1", "10:00"), set("s9", "10:09"))));
        Map<String, Object> merged = ActiveWorkoutStateMerge.merge(undone, current);
        assertThat(setIds(merged, 0)).containsExactly("s1");
        assertThat(merged.get("removedSetIds")).isEqualTo(List.of("s9"));
    }

    @Test
    void exercisesOnlyInTheOlderStateAreInsertedAfterTheirPredecessor() {
        Map<String, Object> older = state(0, List.of(exercise("a"), exercise("added", set("s1", "10:00")), exercise("b")));
        Map<String, Object> newer = state(0, List.of(exercise("a"), exercise("b")));

        Map<String, Object> merged = ActiveWorkoutStateMerge.merge(older, newer);

        assertThat(exerciseIds(merged)).containsExactly("a", "added", "b");
        assertThat(setIds(merged, 1)).containsExactly("s1");
    }

    @Test
    void identicalStatesAreReturnedUnchanged() {
        Map<String, Object> older = state(0, List.of(exercise("a", set("s1", "10:00"))));
        Map<String, Object> newer = state(2, List.of(exercise("a", set("s1", "10:00"))));
        assertThat(ActiveWorkoutStateMerge.merge(older, newer)).isSameAs(newer);
        assertThat(ActiveWorkoutStateMerge.merge(Map.of(), newer)).isSameAs(newer);
    }

    private static Map<String, Object> state(int current, List<Map<String, Object>> exercises) {
        Map<String, Object> state = new LinkedHashMap<>();
        state.put("exercises", exercises);
        state.put("currentIndex", current);
        return state;
    }

    @SafeVarargs
    private static Map<String, Object> exercise(String id, Map<String, Object>... sets) {
        Map<String, Object> exercise = new LinkedHashMap<>();
        exercise.put("id", id);
        exercise.put("exerciseId", "x-" + id);
        exercise.put("loggedSets", List.of(sets));
        return exercise;
    }

    private static Map<String, Object> set(String id, String time) {
        return Map.of("id", id, "completedAt", "2026-11-27T" + time + ":00Z", "reps", 8);
    }

    @SuppressWarnings("unchecked")
    private static List<String> exerciseIds(Map<String, Object> state) {
        return ((List<Map<String, Object>>) state.get("exercises")).stream().map(exercise -> (String) exercise.get("id")).toList();
    }

    @SuppressWarnings("unchecked")
    private static List<String> setIds(Map<String, Object> state, int index) {
        Map<String, Object> exercise = ((List<Map<String, Object>>) state.get("exercises")).get(index);
        return ((List<Map<String, Object>>) exercise.get("loggedSets")).stream().map(set -> (String) set.get("id")).toList();
    }
}
