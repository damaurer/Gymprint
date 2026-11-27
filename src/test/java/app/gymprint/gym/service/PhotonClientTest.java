package app.gymprint.gym.service;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Abbildung der Photon-Antwort (GeoJSON) auf das schlanke Adressformat (#81). */
class PhotonClientTest {

    private final JsonMapper json = JsonMapper.builder().build();

    @Test
    void aStreetUsesItsNameAsStreetAndAPlaceAsCity() {
        GeoAddress street = PhotonClient.address(feature(
            """
            {"geometry": {"coordinates": [13.4115, 52.5389]}, "properties": {"type": "street", "name": "Schönhauser Allee",
             "postcode": "10439", "city": "Berlin", "country": "Deutschland", "countrycode": "de"}}"""
        ));
        assertThat(street.street()).isEqualTo("Schönhauser Allee");
        assertThat(street.name()).isNull();
        assertThat(street.country()).isEqualTo("DE");
        assertThat(street.latitude()).isEqualTo(52.5389);
        assertThat(street.longitude()).isEqualTo(13.4115);
        assertThat(street.label()).isEqualTo("Schönhauser Allee, 10439 Berlin, Deutschland");
        assertThat(street.streetAddress()).isEqualTo("Schönhauser Allee");

        GeoAddress city = PhotonClient.address(feature(
            """
            {"geometry": {"coordinates": [16.37, 48.2]}, "properties": {"type": "city", "name": "Wien", "countrycode": "AT"}}"""
        ));
        assertThat(city.city()).isEqualTo("Wien");
        assertThat(city.name()).isNull();
        assertThat(city.label()).isEqualTo("Wien");
    }

    @Test
    void aNamedPlaceKeepsItsNameAndHouseNumber() {
        GeoAddress studio = PhotonClient.address(feature(
            """
            {"geometry": {"coordinates": [6.9395, 50.9381]}, "properties": {"type": "house", "name": "Kraftwerk Fitness",
             "street": "Hohenzollernring", "housenumber": "2", "postcode": "50672", "city": "Köln", "countrycode": "DE"}}"""
        ));
        assertThat(studio.name()).isEqualTo("Kraftwerk Fitness");
        assertThat(studio.streetAddress()).isEqualTo("Hohenzollernring 2");
        assertThat(studio.label()).isEqualTo("Kraftwerk Fitness, Hohenzollernring 2, 50672 Köln");
    }

    @Test
    void featuresWithoutPointCoordinatesAreDropped() {
        assertThat(PhotonClient.address(feature("{\"geometry\": {\"coordinates\": []}, \"properties\": {\"name\": \"x\"}}"))).isNull();
        assertThat(PhotonClient.address(feature("{\"properties\": {\"name\": \"x\"}}"))).isNull();
    }

    private JsonNode feature(String text) {
        return json.readTree(text);
    }
}
