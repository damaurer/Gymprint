package app.gymprint.vitals.service;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

class WebVitalsServiceTest {

    @Test
    void reducesRoutesToTheirArea() {
        assertThat(WebVitalsService.area("/")).isEqualTo("/");
        assertThat(WebVitalsService.area("/workout")).isEqualTo("/workout");
        assertThat(WebVitalsService.area("/gyms/:id")).isEqualTo("/gyms/:id");
        assertThat(WebVitalsService.area("/plans/:id/edit")).isEqualTo("/plans/:id");
        assertThat(WebVitalsService.area("/plans/")).isEqualTo("/plans");
        assertThat(WebVitalsService.area("/unbekannt")).isEqualTo("other");
        assertThat(WebVitalsService.area("gyms")).isEqualTo("other");
        assertThat(WebVitalsService.area(null)).isEqualTo("other");
    }
}
