package app.gymprint.gym.catalog;

import static org.assertj.core.api.Assertions.assertThat;

import app.gymprint.gym.service.catalog.DeviceTypeMatcher;
import app.gymprint.gym.service.catalog.DeviceTypeMatcher.Candidate;
import java.util.List;
import org.junit.jupiter.api.Test;

/** Vorschlag eines feinen Gerätetyps für Datensätze der Mitglieder (#132, ADR 0104). */
class DeviceTypeMatcherTest {

    private final DeviceTypeMatcher matcher = new DeviceTypeMatcher(
        List.of(
            new Candidate("eq-leg-press", "eq-machine", List.of("Beinpresse", "Leg Press")),
            new Candidate("eq-leg-press-45", "eq-machine", List.of("45° Beinpresse", "Leg Press 45")),
            new Candidate("eq-curl-bench", "eq-free-weight", List.of("Curl", "Scottbank")),
            new Candidate("eq-leg-curl", "eq-machine", List.of("Leg Curl", "Beinbeuger")),
            new Candidate("eq-cable-row", "eq-cable", List.of("Rudern")),
            new Candidate("eq-row-machine", "eq-machine", List.of("Rudern"))
        )
    );

    @Test
    void wholeWordsOnlyAndTheLongestMatchWins() {
        assertThat(matcher.suggest("eq-machine", "Beinpresse Pro", null)).contains("eq-leg-press");
        assertThat(matcher.suggest("eq-machine", "Leg Press 45", "Selection 900")).contains("eq-leg-press-45");
        assertThat(matcher.suggest("eq-machine", "Leg Curl", null)).contains("eq-leg-curl");
        // Teilwort zählt nicht
        assertThat(matcher.suggest("eq-machine", "Beinpressenturm", null)).isEmpty();
        // Modelltext zählt mit
        assertThat(matcher.suggest("eq-machine", "Gerät 3", "Beinbeuger liegend")).contains("eq-leg-curl");
    }

    @Test
    void theSameKindWinsAndATieGivesNothing() {
        assertThat(matcher.suggest("eq-cable", "Rudern", null)).contains("eq-cable-row");
        assertThat(matcher.suggest("eq-machine", "Rudern", null)).contains("eq-row-machine");
        assertThat(matcher.suggest("eq-other", "Rudern", null)).isEmpty();
        assertThat(matcher.suggest("eq-machine", "", null)).isEmpty();
        assertThat(matcher.suggest("eq-machine", null, null)).isEmpty();
    }
}
