package app.gymprint.profile.service;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.LocalDate;
import java.util.UUID;
import org.junit.jupiter.api.Test;

/** Abgeleitete IDs (#105); dieselben Werte prüft {@code core/profile/profile.spec.ts} im Client. */
class ProfileIdsTest {

    private static final UUID OWNER = UUID.fromString("11111111-1111-4111-8111-111111111111");

    @Test
    void measurementIdComesFromPersonAndDay() {
        assertThat(ProfileIds.bodyMeasurement(OWNER, LocalDate.of(2026, 11, 27))).hasToString("10eeed61-7825-8939-84cd-11f2bc8db231");
    }

    @Test
    void preferenceIdComesFromPersonAndExercise() {
        assertThat(ProfileIds.exercisePreference(OWNER, UUID.fromString("22222222-2222-4222-8222-222222222222"))).hasToString("e920ecf4-ea7a-82dd-b938-62bcb40b7e35");
    }
}
