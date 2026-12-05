package app.gymprint.gym;

import static org.assertj.core.api.Assertions.assertThat;

import app.gymprint.gym.service.WeightSteps;
import java.math.BigDecimal;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Gewichtsschritte (#107, FR-17): dieselben Fälle wie {@code roundToStep} im Client ({@code weight-steps.spec.ts}). */
class WeightStepsTest {

    static List<JsonNode> cases() throws java.io.IOException {
        JsonNode root = JsonMapper.builder().build().readTree(Files.readString(Path.of("docs/formate/gewichtsschritte-fixtures.json")));
        List<JsonNode> list = new ArrayList<>();
        root.path("cases").forEach(list::add);
        return list;
    }

    @ParameterizedTest
    @MethodSource("cases")
    void roundsLikeTheClient(JsonNode fixture) {
        BigDecimal step = fixture.path("stepKg").isNull() ? null : fixture.path("stepKg").decimalValue();
        BigDecimal result = WeightSteps.round(fixture.path("valueKg").decimalValue(), step);
        assertThat(result).isEqualByComparingTo(fixture.path("expectedKg").decimalValue());
    }

    @Test
    void fitsIntoTheRangeOfTheDevice() {
        // Kurzhanteln 2 bis 30 kg in 2-kg-Schritten
        assertThat(WeightSteps.fit(new BigDecimal("33"), new BigDecimal("2"), new BigDecimal("2"), new BigDecimal("30"))).isEqualByComparingTo("30");
        assertThat(WeightSteps.fit(new BigDecimal("31"), new BigDecimal("2.5"), null, new BigDecimal("31"))).isEqualByComparingTo("30");
        assertThat(WeightSteps.fit(new BigDecimal("1"), new BigDecimal("2"), new BigDecimal("4"), new BigDecimal("30"))).isEqualByComparingTo("4");
        assertThat(WeightSteps.fit(new BigDecimal("17.1"), new BigDecimal("2"), new BigDecimal("2"), new BigDecimal("30"))).isEqualByComparingTo("18");
        assertThat(WeightSteps.fit(null, new BigDecimal("2"), null, null)).isNull();
    }
}
