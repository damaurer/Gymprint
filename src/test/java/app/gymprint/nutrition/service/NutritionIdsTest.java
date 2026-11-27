package app.gymprint.nutrition.service;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.LocalDate;
import java.util.UUID;
import org.junit.jupiter.api.Test;

/** Gleiche IDs wie im Client ({@code nutritionDayId} in {@code core/nutrition/nutrition.spec.ts}). */
class NutritionIdsTest {

    private static final UUID OWNER = UUID.fromString("11111111-1111-4111-8111-111111111111");

    @Test
    void derivesTheSameDayIdAsTheClient() {
        UUID id = NutritionIds.day(OWNER, LocalDate.of(2026, 11, 27));
        assertThat(id).isEqualTo(UUID.fromString("5159472c-b75e-8795-8b74-be2d3bdcd6e6"));
        assertThat(id.version()).isEqualTo(8);
        assertThat(NutritionIds.day(OWNER, LocalDate.of(2026, 11, 28))).isNotEqualTo(id);
    }
}
