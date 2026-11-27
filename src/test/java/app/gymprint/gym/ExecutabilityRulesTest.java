package app.gymprint.gym;

import static org.assertj.core.api.Assertions.assertThat;

import app.gymprint.gym.service.ExecutabilityRules;
import app.gymprint.gym.service.ExecutabilityRules.Candidate;
import app.gymprint.gym.service.ExecutabilityRules.EquipmentRef;
import app.gymprint.gym.service.ExecutabilityRules.Executable;
import app.gymprint.gym.service.ExecutabilityRules.ExerciseRef;
import app.gymprint.gym.service.ExecutabilityRules.OverrideRef;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.stream.IntStream;
import java.util.stream.Stream;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Ausführbarkeit (#85): dieselben Fälle wie der Client ({@code executability.spec.ts}). */
class ExecutabilityRulesTest {

    private static final JsonMapper JSON = JsonMapper.builder().build();
    private static final JsonNode FIXTURES = read();

    private static JsonNode read() {
        try {
            return JSON.readTree(Files.readString(Path.of("docs/formate/ausfuehrbarkeit-fixtures.json")));
        } catch (java.io.IOException e) {
            throw new IllegalStateException(e);
        }
    }

    record Named(String name, JsonNode node) {
        @Override
        public String toString() {
            return name;
        }
    }

    static Stream<Named> cases() {
        return named("cases");
    }

    static Stream<Named> replacementCases() {
        return named("replacementCases");
    }

    private static Stream<Named> named(String field) {
        List<Named> result = new ArrayList<>();
        FIXTURES.get(field).forEach(node -> result.add(new Named(node.get("name").asString(), node)));
        return result.stream();
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("cases")
    void matchesTheSharedCases(Named named) {
        JsonNode node = named.node();
        List<ExerciseRef> exercises = new ArrayList<>();
        node.get("exercises").forEach(item -> exercises.add(new ExerciseRef(item.get("id").asString(), item.get("equipment").asString())));
        List<EquipmentRef> equipment = new ArrayList<>();
        node.get("equipment").forEach(item -> equipment.add(new EquipmentRef(item.get("id").asString(), item.get("status").asString(), strings(item.get("exerciseIds")))));
        List<OverrideRef> overrides = new ArrayList<>();
        node
            .get("overrides")
            .forEach(item -> overrides.add(new OverrideRef(item.get("exerciseId").asString(), item.get("kind").asString(), item.get("equipmentId").isNull() ? null : item.get("equipmentId").asString())));
        Map<String, String> ownReports = new LinkedHashMap<>();
        node.get("ownReports").properties().forEach(entry -> ownReports.put(entry.getKey(), entry.getValue().asString()));

        List<Executable> result = ExecutabilityRules.compute(exercises, equipment, overrides);

        assertThat((JsonNode) JSON.valueToTree(result)).isEqualTo(node.get("expected"));
        assertThat((JsonNode) JSON.valueToTree(ExecutabilityRules.forViewer(result, ownReports))).isEqualTo(node.get("expectedForViewer"));
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("replacementCases")
    void ranksReplacementsLikeTheClient(Named named) {
        JsonNode node = named.node();
        List<Candidate> candidates = new ArrayList<>();
        node.get("candidates").forEach(item -> candidates.add(candidate(item)));
        List<String> result = ExecutabilityRules.replacements(
            candidate(node.get("original")),
            candidates,
            new HashSet<>(strings(node.get("executable"))),
            new HashSet<>(strings(node.get("exclude"))),
            node.get("limit").asInt(),
            Comparator.naturalOrder()
        );
        assertThat(result).isEqualTo(strings(node.get("expected")));
    }

    @Test
    void computesAGymWith150DevicesQuickly() {
        List<ExerciseRef> exercises = IntStream.range(0, 1500).mapToObj(i -> new ExerciseRef("e" + i, i % 10 == 0 ? "bodyweight" : "machine")).toList();
        List<EquipmentRef> equipment = IntStream.range(0, 150)
            .mapToObj(i -> new EquipmentRef(UUID.randomUUID().toString(), "available", IntStream.range(0, 12).mapToObj(j -> "e" + ((i * 7 + j) % 1500)).toList()))
            .toList();
        long start = System.nanoTime();
        List<Executable> result = ExecutabilityRules.compute(exercises, equipment, List.of(new OverrideRef("e1", "excluded", null)));
        long millis = (System.nanoTime() - start) / 1_000_000;
        assertThat(result).isNotEmpty().noneMatch(item -> item.exerciseId().equals("e1"));
        assertThat(millis).isLessThan(200);
    }

    private static Candidate candidate(JsonNode node) {
        return new Candidate(node.get("id").asString(), node.get("name").asString(), node.get("movementPattern").asString(), strings(node.get("muscleGroups")));
    }

    private static List<String> strings(JsonNode array) {
        List<String> values = new ArrayList<>();
        array.forEach(value -> values.add(value.asString()));
        return values;
    }
}
