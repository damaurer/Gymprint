package app.gymprint.plan;

import static org.assertj.core.api.Assertions.assertThat;

import app.gymprint.plan.service.PlanCodec;
import app.gymprint.plan.service.PlanMerge;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import tools.jackson.databind.json.JsonMapper;

/** Drei-Wege-Zusammenführung (E-45, ADR 0033) ohne Datenbank. */
class PlanMergeTest {

    private static final PlanCodec CODEC = new PlanCodec(JsonMapper.builder().build());
    private static final UUID BENCH = UUID.randomUUID();
    private static final UUID SQUAT = UUID.randomUUID();

    private final UUID one = UUID.randomUUID();
    private final UUID two = UUID.randomUUID();
    private final UUID three = UUID.randomUUID();

    @Test
    void separateChangesToFieldsAndExercisesAreCombined() {
        Map<String, Object> base = state("Push", ex(one, BENCH, 3, 90), ex(two, SQUAT, 3, 120));
        Map<String, Object> server = state("Push A", ex(one, BENCH, 3, 90), ex(two, SQUAT, 5, 120));
        Map<String, Object> patch = patch(Map.of("exercises", List.of(ex(one, BENCH, 4, 60), ex(two, SQUAT, 3, 120))));

        Map<String, Object> merged = PlanMerge.merge(base, server, patch).orElseThrow();

        assertThat(merged.get("name")).isEqualTo("Push A");
        assertThat(merged.get("exercises")).isEqualTo(CODEC.parse("exercises", List.of(ex(one, BENCH, 4, 60), ex(two, SQUAT, 5, 120))));
    }

    @Test
    void differentChangesToTheSameExerciseOrFieldConflict() {
        Map<String, Object> base = state("Push", ex(one, BENCH, 3, 90));
        Map<String, Object> server = state("Push", ex(one, BENCH, 5, 90));
        assertThat(PlanMerge.merge(base, server, patch(Map.of("exercises", List.of(ex(one, BENCH, 4, 90)))))).isEmpty();
        assertThat(PlanMerge.merge(base, state("Push A", ex(one, BENCH, 3, 90)), patch(Map.of("name", "Push B")))).isEmpty();
        // Gleiche Änderung auf beiden Seiten ist kein Konflikt
        assertThat(PlanMerge.merge(base, server, patch(Map.of("exercises", List.of(ex(one, BENCH, 5, 90)))))).isPresent();
    }

    @Test
    void deletingWinsAgainstChanging() {
        Map<String, Object> base = state("Push", ex(one, BENCH, 3, 90), ex(two, SQUAT, 3, 90));
        Map<String, Object> server = state("Push", ex(two, SQUAT, 3, 90));
        Map<String, Object> merged = PlanMerge.merge(base, server, patch(Map.of("exercises", List.of(ex(one, BENCH, 6, 90), ex(two, SQUAT, 3, 90)))))
            .orElseThrow();
        assertThat(ids(merged)).containsExactly(two);

        Map<String, Object> changedOnServer = state("Push", ex(one, BENCH, 6, 90), ex(two, SQUAT, 3, 90));
        Map<String, Object> deletedHere = PlanMerge.merge(base, changedOnServer, patch(Map.of("exercises", List.of(ex(two, SQUAT, 3, 90)))))
            .orElseThrow();
        assertThat(ids(deletedHere)).containsExactly(two);
    }

    @Test
    void addedExercisesOfBothSidesStayBehindTheirPredecessor() {
        Map<String, Object> base = state("Push", ex(one, BENCH, 3, 90), ex(two, SQUAT, 3, 90));
        UUID serverAdded = UUID.randomUUID();
        Map<String, Object> server = state("Push", ex(one, BENCH, 3, 90), ex(serverAdded, SQUAT, 2, 60), ex(two, SQUAT, 3, 90));
        Map<String, Object> patch = patch(Map.of("exercises", List.of(ex(one, BENCH, 3, 90), ex(two, SQUAT, 3, 90), ex(three, BENCH, 1, 30))));

        Map<String, Object> merged = PlanMerge.merge(base, server, patch).orElseThrow();

        assertThat(ids(merged)).containsExactly(one, serverAdded, two, three);
    }

    @Test
    void reorderingFollowsTheSideThatReorderedAndConflictsWhenBothDid() {
        Map<String, Object> base = state("Push", ex(one, BENCH, 3, 90), ex(two, SQUAT, 3, 90), ex(three, BENCH, 3, 90));
        Map<String, Object> server = state("Push", ex(one, BENCH, 5, 90), ex(two, SQUAT, 3, 90), ex(three, BENCH, 3, 90));
        Map<String, Object> reordered = patch(Map.of("exercises", List.of(ex(three, BENCH, 3, 90), ex(one, BENCH, 3, 90), ex(two, SQUAT, 3, 90))));

        Map<String, Object> merged = PlanMerge.merge(base, server, reordered).orElseThrow();
        assertThat(ids(merged)).containsExactly(three, one, two);

        Map<String, Object> serverReordered = state("Push", ex(two, SQUAT, 3, 90), ex(one, BENCH, 3, 90), ex(three, BENCH, 3, 90));
        assertThat(PlanMerge.merge(base, serverReordered, reordered)).isEmpty();
    }

    @Test
    void unchangedPatchKeepsTheServerState() {
        Map<String, Object> base = state("Push", ex(one, BENCH, 3, 90));
        Map<String, Object> server = state("Push A", ex(one, BENCH, 5, 90));
        Optional<Map<String, Object>> merged = PlanMerge.merge(base, server, patch(Map.of("name", "Push", "exercises", List.of(ex(one, BENCH, 3, 90)))));
        assertThat(merged).contains(server);
    }

    @Test
    void groupChangesCountAsChangesOfAllMembers() {
        UUID group = UUID.randomUUID();
        Map<String, Object> base = state("Push", ex(one, BENCH, 3, 90), ex(two, SQUAT, 3, 90), ex(three, BENCH, 3, 90));
        Map<String, Object> grouped = patch(
            Map.of("exercises", List.of(superset(ex(one, BENCH, 3, 90), group, 3), superset(ex(two, SQUAT, 3, 90), group, 3), ex(three, BENCH, 3, 90)))
        );

        // Anderes Gerät ändert eine Übung der neuen Gruppe: Konflikt
        Map<String, Object> memberChanged = state("Push", ex(one, BENCH, 3, 90), ex(two, SQUAT, 5, 90), ex(three, BENCH, 3, 90));
        assertThat(PlanMerge.merge(base, memberChanged, grouped)).isEmpty();

        // Änderung außerhalb der Gruppe wird zusammengeführt
        Map<String, Object> otherChanged = state("Push", ex(one, BENCH, 3, 90), ex(two, SQUAT, 3, 90), ex(three, BENCH, 1, 30));
        Map<String, Object> merged = PlanMerge.merge(base, otherChanged, grouped).orElseThrow();
        assertThat(merged.get("exercises")).isEqualTo(
            CODEC.parse("exercises", List.of(superset(ex(one, BENCH, 3, 90), group, 3), superset(ex(two, SQUAT, 3, 90), group, 3), ex(three, BENCH, 1, 30)))
        );

        // Runden ändern (alle Mitglieder) gegen geänderte Sätze eines Mitglieds: Konflikt
        Map<String, Object> groupedBase = state("Push", superset(ex(one, BENCH, 3, 90), group, 3), superset(ex(two, SQUAT, 3, 90), group, 3));
        Map<String, Object> rounds = patch(Map.of("exercises", List.of(superset(ex(one, BENCH, 3, 90), group, 4), superset(ex(two, SQUAT, 3, 90), group, 4))));
        Map<String, Object> setsChanged = state("Push", superset(ex(one, BENCH, 3, 90), group, 3), superset(ex(two, SQUAT, 2, 90), group, 3));
        assertThat(PlanMerge.merge(groupedBase, setsChanged, rounds)).isEmpty();
    }

    @Test
    void aMergeThatSplitsAGroupIsAConflict() {
        UUID group = UUID.randomUUID();
        Map<String, Object> base = state("Push", ex(one, BENCH, 3, 90), ex(two, SQUAT, 3, 90), ex(three, BENCH, 3, 90));
        Map<String, Object> grouped = patch(
            Map.of("exercises", List.of(superset(ex(one, BENCH, 3, 90), group, 3), superset(ex(two, SQUAT, 3, 90), group, 3), ex(three, BENCH, 3, 90)))
        );
        // Anderes Gerät hat nur umsortiert: three zwischen one und two würde die Gruppe trennen
        Map<String, Object> reordered = state("Push", ex(one, BENCH, 3, 90), ex(three, BENCH, 3, 90), ex(two, SQUAT, 3, 90));
        assertThat(PlanMerge.merge(base, reordered, grouped)).isEmpty();
    }

    private static Map<String, Object> state(String name, Map<?, ?>... exercises) {
        Map<String, Object> raw = new LinkedHashMap<>();
        raw.put("name", name);
        raw.put("description", null);
        raw.put("tags", List.of("push"));
        raw.put("origin", "own");
        raw.put("archived", false);
        raw.put("exercises", List.of(exercises));
        return CODEC.parsePatch(raw);
    }

    private static Map<String, Object> patch(Map<String, Object> raw) {
        return CODEC.parsePatch(raw);
    }

    private static Map<String, Object> ex(UUID id, UUID exerciseId, int sets, int rest) {
        List<Map<String, Object>> list = new ArrayList<>();
        for (int i = 0; i < sets; i++) {
            list.add(Map.of("weightKg", 60, "reps", 8, "restSeconds", rest));
        }
        return Map.of("id", id.toString(), "exerciseId", exerciseId.toString(), "sets", list);
    }

    private static Map<String, Object> superset(Map<String, Object> exercise, UUID group, int rounds) {
        Map<String, Object> copy = new LinkedHashMap<>(exercise);
        copy.put("groupId", group.toString());
        copy.put("groupType", "superset");
        copy.put("groupParams", Map.of("rounds", rounds, "restAfterSeconds", 90));
        return copy;
    }

    private static List<UUID> ids(Map<String, Object> state) {
        return ((List<?>) state.get("exercises")).stream().map(item -> ((app.gymprint.plan.service.PlanExerciseData) item).id()).toList();
    }
}
