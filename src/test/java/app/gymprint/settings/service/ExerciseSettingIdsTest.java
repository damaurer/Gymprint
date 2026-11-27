package app.gymprint.settings.service;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;

/** Gleiche Werte wie {@code exercise-settings.spec.ts} im Client: Beide Seiten leiten dieselbe ID ab. */
class ExerciseSettingIdsTest {

    private static final UUID OWNER = UUID.fromString("11111111-1111-4111-8111-111111111111");
    private static final UUID EXERCISE = UUID.fromString("22222222-2222-4222-8222-222222222222");

    @Test
    void derivesTheSameIdsAsTheClient() {
        assertThat(ExerciseSettingIds.exerciseSetting(OWNER, EXERCISE)).hasToString("e8a191fc-bfbc-88bb-8dbe-310c050e778c");
        assertThat(ExerciseSettingIds.equipmentSetting(OWNER, EXERCISE, null)).hasToString("f9c571c0-6263-8e20-8abd-776d3472a40c");
        assertThat(ExerciseSettingIds.exerciseSetting(OWNER, EXERCISE).version()).isEqualTo(8);
        assertThat(ExerciseSettingIds.exerciseSetting(OWNER, EXERCISE).variant()).isEqualTo(2);
    }
}
