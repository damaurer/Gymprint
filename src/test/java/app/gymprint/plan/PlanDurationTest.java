package app.gymprint.plan;

import static org.assertj.core.api.Assertions.assertThat;

import app.gymprint.plan.service.PlanCodec;
import app.gymprint.plan.service.PlanDuration;
import app.gymprint.plan.service.PlanExerciseData;
import java.io.InputStream;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;
import tools.jackson.core.type.TypeReference;
import tools.jackson.databind.json.JsonMapper;

/**
 * Geschätzte Dauer (FR-04) mit denselben Fällen wie der Client ({@code plan-duration.spec.ts}): Ändert sich die
 * Rechnung, müssen beide Seiten und {@code plan/duration-cases.json} gemeinsam geändert werden.
 */
class PlanDurationTest {

    private static final JsonMapper JSON = JsonMapper.builder().build();
    private static final PlanCodec CODEC = new PlanCodec(JSON);

    record Case(String name, int secondsPerSet, List<Map<String, Object>> exercises, int expected) {
        @Override
        public String toString() {
            return name;
        }
    }

    record Cases(String description, List<Case> cases) {}

    static Stream<Case> cases() throws Exception {
        try (InputStream in = PlanDurationTest.class.getResourceAsStream("/plan/duration-cases.json")) {
            return JSON.readValue(in, new TypeReference<Cases>() {}).cases().stream();
        }
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("cases")
    void estimatedDurationMatchesTheSharedCases(Case testCase) {
        List<Map<String, Object>> withIds = testCase
            .exercises()
            .stream()
            .map(exercise -> {
                Map<String, Object> copy = new LinkedHashMap<>(exercise);
                copy.put("id", UUID.randomUUID().toString());
                copy.put("exerciseId", UUID.randomUUID().toString());
                return copy;
            })
            .toList();
        @SuppressWarnings("unchecked")
        List<PlanExerciseData> exercises = (List<PlanExerciseData>) CODEC.parse("exercises", withIds);
        assertThat(PlanDuration.estimate(exercises, testCase.secondsPerSet())).isEqualTo(testCase.expected());
    }
}
