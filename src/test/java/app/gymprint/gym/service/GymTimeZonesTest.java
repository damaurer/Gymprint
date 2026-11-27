package app.gymprint.gym.service;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

/** Zeitzone neuer Gyms aus Land und Koordinaten (#80). */
class GymTimeZonesTest {

    @Test
    void oneZonePerCountry() {
        assertThat(GymTimeZones.of("DE", null, null, null)).isEqualTo("Europe/Berlin");
        assertThat(GymTimeZones.of("at", 47.1, 11.4, "America/New_York")).isEqualTo("Europe/Vienna");
    }

    @Test
    void severalZonesUseTheNearestReferencePoint() {
        assertThat(GymTimeZones.of("US", 37.77, -122.42, null)).isEqualTo("America/Los_Angeles");
        assertThat(GymTimeZones.of("US", 42.36, -71.06, null)).isEqualTo("America/New_York");
        assertThat(GymTimeZones.of("ES", 28.1, -15.4, null)).isEqualTo("Atlantic/Canary");
        assertThat(GymTimeZones.of("ES", null, null, null)).as("ohne Koordinaten die Hauptstadt").isEqualTo("Europe/Madrid");
    }

    @Test
    void unknownCountriesUseTheDeviceZoneOrUtc() {
        assertThat(GymTimeZones.of("JM", 18.0, -76.8, "America/Jamaica")).isEqualTo("America/Jamaica");
        assertThat(GymTimeZones.of("JM", null, null, "Mars/Olympus")).isEqualTo("UTC");
        assertThat(GymTimeZones.of("JM", null, null, null)).isEqualTo("UTC");
    }

    @Test
    void everyZoneInTheTableExists() {
        for (String country : java.util.Locale.getISOCountries()) {
            assertThat(GymTimeZones.valid(GymTimeZones.of(country, 0.0, 0.0, null))).as(country).isTrue();
        }
    }
}
