package app.gymprint.workout.service;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

/** Zusammenführen je Satz beim Fortsetzen auf einem anderen Gerät (#72, ADR 0045). */
@SuppressWarnings("unchecked")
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

    @Test
    void setsLoggedOnBothDevicesAreKeptAndMarkedAsPossibleDuplicates() {
        // Telefon (älter, offline) und Tablet (jünger) erfassen beide „Satz 2“, ohne voneinander zu wissen
        Map<String, Object> phone = state(0, List.of(exercise("a", set("s1", "10:00"), set("p2", "10:03"))));
        Map<String, Object> tablet = state(0, List.of(exercise("a", set("s1", "10:00"), set("t2", "10:05"))));

        Map<String, Object> merged = ActiveWorkoutStateMerge.merge(phone, tablet);

        assertThat(setIds(merged, 0)).containsExactly("s1", "p2", "t2");
        assertThat(exercise(merged, 0).get("possibleDuplicateSetIds")).isEqualTo(List.of("p2", "t2"));
        // Erneut übertragen ändert nichts; „Beide behalten“ (Kennzeichen weg) bleibt so
        assertThat(ActiveWorkoutStateMerge.merge(phone, merged)).isSameAs(merged);
        Map<String, Object> kept = state(0, List.of(exercise("a", set("s1", "10:00"), set("p2", "10:03"), set("t2", "10:05"))));
        assertThat(ActiveWorkoutStateMerge.merge(phone, kept)).isSameAs(kept);
        // Löscht die Person einen, fällt er auch aus dem Kennzeichen
        Map<String, Object> deleted = state(0, List.of(exercise("a", set("s1", "10:00"), set("t2", "10:05"))));
        ((Map<String, Object>) ((List<?>) deleted.get("exercises")).get(0)).put("possibleDuplicateSetIds", List.of("p2", "t2"));
        deleted.put("removedSetIds", List.of("p2"));
        Map<String, Object> afterDelete = ActiveWorkoutStateMerge.merge(phone, deleted);
        assertThat(setIds(afterDelete, 0)).containsExactly("s1", "t2");
        assertThat(exercise(afterDelete, 0)).doesNotContainKey("possibleDuplicateSetIds");
    }

    @Test
    void setsOnlyOneDeviceAddedAreNoDuplicates() {
        // Das Tablet kannte alle Sätze des Telefons: nichts zu prüfen
        Map<String, Object> phone = state(0, List.of(exercise("a", set("s1", "10:00"))));
        Map<String, Object> tablet = state(0, List.of(exercise("a", set("s1", "10:00"), set("t2", "10:05"))));
        assertThat(ActiveWorkoutStateMerge.merge(phone, tablet)).isSameAs(tablet);
        // Nur das Telefon hat Neues: kommt dazu, ohne Kennzeichen
        Map<String, Object> ahead = state(0, List.of(exercise("a", set("s1", "10:00"), set("p2", "10:03"))));
        Map<String, Object> behind = state(0, List.of(exercise("a", set("s1", "10:00"))));
        Map<String, Object> merged = ActiveWorkoutStateMerge.merge(ahead, behind);
        assertThat(setIds(merged, 0)).containsExactly("s1", "p2");
        assertThat(exercise(merged, 0)).doesNotContainKey("possibleDuplicateSetIds");
    }

    @Test
    void setsOfAnExerciseReplacedOnTheOtherDeviceStayWithTheirExercise() {
        // Telefon erfasst offline Kniebeuge; das Tablet ersetzt sie ohne erfasste Sätze (gleiche ID) durch Beinpresse
        Map<String, Object> phone = state(1, List.of(exercise("warmup"), exercise("a", "squat", set("p1", "10:00")), exercise("b")));
        Map<String, Object> tablet = state(1, List.of(exercise("warmup"), exercise("a", "legpress", set("t1", "10:04")), exercise("b")));

        Map<String, Object> merged = ActiveWorkoutStateMerge.merge(phone, tablet);

        List<Map<String, Object>> exercises = exercises(merged);
        assertThat(exercises).hasSize(4);
        assertThat(exercises.get(1).get("exerciseId")).isEqualTo("squat");
        assertThat(exercises.get(1).get("id")).isNotEqualTo("a");
        assertThat(setIds(merged, 1)).containsExactly("p1");
        assertThat(exercises.get(1).get("targets")).isEqualTo(List.of(Map.of("reps", 8)));
        assertThat(exercises.get(2).get("exerciseId")).isEqualTo("legpress");
        assertThat(setIds(merged, 2)).containsExactly("t1");
        assertThat(exercises.get(2)).doesNotContainKey("possibleDuplicateSetIds");
        assertThat(merged.get("currentIndex")).as("weiter die Beinpresse").isEqualTo(2);

        // Erneut zusammenführen findet die abgetrennte Übung wieder; ein weiterer Satz des Telefons kommt zu ihr
        Map<String, Object> later = state(1, List.of(exercise("warmup"), exercise("a", "squat", set("p1", "10:00"), set("p2", "10:02")), exercise("b")));
        Map<String, Object> again = ActiveWorkoutStateMerge.merge(later, merged);
        assertThat(exercises(again)).hasSize(4);
        assertThat(setIds(again, 1)).containsExactly("p1", "p2");
        assertThat(setIds(again, 2)).containsExactly("t1");

        // Ohne Sätze des Telefons ist die alte Übung einfach abgelöst
        Map<String, Object> idle = state(1, List.of(exercise("warmup"), exercise("a", "squat"), exercise("b")));
        assertThat(ActiveWorkoutStateMerge.merge(idle, tablet)).isSameAs(tablet);
    }

    @Test
    void theCurrentExerciseStaysCurrentWhenExercisesAreInserted() {
        Map<String, Object> older = state(0, List.of(exercise("added", set("s1", "10:00")), exercise("a"), exercise("b")));
        Map<String, Object> newer = state(1, List.of(exercise("a"), exercise("b")));

        Map<String, Object> merged = ActiveWorkoutStateMerge.merge(older, newer);

        assertThat(exerciseIds(merged)).containsExactly("added", "a", "b");
        assertThat(merged.get("currentIndex")).isEqualTo(2);
    }

    private static Map<String, Object> state(int current, List<Map<String, Object>> exercises) {
        Map<String, Object> state = new LinkedHashMap<>();
        state.put("exercises", exercises);
        state.put("currentIndex", current);
        return state;
    }

    @SafeVarargs
    private static Map<String, Object> exercise(String id, Map<String, Object>... sets) {
        return exercise(id, "x-" + id, sets);
    }

    @SafeVarargs
    private static Map<String, Object> exercise(String id, String exerciseId, Map<String, Object>... sets) {
        Map<String, Object> exercise = new LinkedHashMap<>();
        exercise.put("id", id);
        exercise.put("exerciseId", exerciseId);
        exercise.put("trackingType", "reps_weight");
        exercise.put("targets", List.of(Map.of("reps", 8), Map.of("reps", 8), Map.of("reps", 8)));
        exercise.put("loggedSets", List.of(sets));
        return exercise;
    }

    @SuppressWarnings("unchecked")
    private static List<Map<String, Object>> exercises(Map<String, Object> state) {
        return (List<Map<String, Object>>) state.get("exercises");
    }

    private static Map<String, Object> exercise(Map<String, Object> state, int index) {
        return exercises(state).get(index);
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
