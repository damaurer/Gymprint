package app.gymprint.ai.service;

import static org.assertj.core.api.Assertions.assertThat;

import app.gymprint.program.service.ProgramRules;
import java.time.LocalTime;
import java.util.UUID;
import org.junit.jupiter.api.Test;

/**
 * Platz einer Person im Zeitfenster der Nacht (#109, #110): aus den Regeln der Administration, und jeder Platz liegt so
 * weit vor dem Ende, dass ihn ein Takt von zehn Minuten noch trifft.
 */
class ProgramAutomationSlotTest {

    @Test
    void everySlotIsReachedByATenMinuteTick() {
        for (LocalTime[] window : new LocalTime[][] { { LocalTime.of(1, 0), LocalTime.of(5, 0) }, { LocalTime.of(3, 0), LocalTime.of(3, 30) } }) {
            ProgramRules rules = rules(window[0], window[1]);
            for (int i = 0; i < 2_000; i++) {
                UUID owner = UUID.randomUUID();
                boolean reached = false;
                for (LocalTime tick = window[0]; tick.isBefore(window[1]); tick = tick.plusMinutes(10)) {
                    reached |= ProgramAutomation.due(owner, tick, rules);
                }
                assertThat(reached).as("%s in %s-%s", owner, window[0], window[1]).isTrue();
            }
        }
    }

    @Test
    void theWindowFromTheAdministrationApplies() {
        UUID owner = UUID.randomUUID();
        assertThat(ProgramAutomation.due(owner, LocalTime.of(4, 50), rules(LocalTime.of(1, 0), LocalTime.of(5, 0)))).isTrue();
        // anderes Fenster: vorher nie, danach nicht mehr
        ProgramRules later = rules(LocalTime.of(5, 0), LocalTime.of(6, 0));
        assertThat(ProgramAutomation.due(owner, LocalTime.of(4, 50), later)).isFalse();
        assertThat(ProgramAutomation.due(owner, LocalTime.of(5, 50), later)).isTrue();
        assertThat(ProgramAutomation.due(owner, LocalTime.of(6, 0), later)).isFalse();
    }

    private static ProgramRules rules(LocalTime start, LocalTime end) {
        ProgramRules d = ProgramRules.DEFAULTS;
        return new ProgramRules(start, end, d.manualLimit(), d.validityDays(), d.maxExchangePercent(), d.acceptancePercent(), d.signals(), d.thresholds());
    }
}
