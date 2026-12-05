package app.gymprint.gym;

import static org.assertj.core.api.Assertions.assertThat;

import app.gymprint.gym.domain.GymSearchText;
import org.junit.jupiter.api.Test;

/** Normalisierung für Suche und Dublettenprüfung der Gyms (#80); Beispiele auch aus den Entwicklungsdaten. */
class GymSearchTextTest {

    @Test
    void foldsCaseAccentsUmlautsAndPunctuation() {
        assertThat(GymSearchText.normalize("Kraftwerk Köln Südstadt")).isEqualTo("kraftwerk koeln suedstadt");
        assertThat(GymSearchText.normalize("Muskelschmiede Straße")).isEqualTo("muskelschmiede strasse");
        assertThat(GymSearchText.normalize("Café-Gym  Montréal")).isEqualTo("cafe gym montreal");
        assertThat(GymSearchText.normalize("  ")).isEmpty();
        assertThat(GymSearchText.normalize(null)).isEmpty();
    }

    @Test
    void dropsLegalForms() {
        assertThat(GymSearchText.normalize("Iron-Temple Koeln e.V.")).isEqualTo("iron temple koeln");
        assertThat(GymSearchText.normalize("Kraftwerk Fitness GmbH")).isEqualTo("kraftwerk fitness");
        assertThat(GymSearchText.normalize("Fit GmbH & Co. KG")).isEqualTo("fit");
        assertThat(GymSearchText.normalize("Sportpark UG (haftungsbeschränkt)")).isEqualTo("sportpark");
        // Teil eines Worts bleibt, eine reine Rechtsform auch
        assertThat(GymSearchText.normalize("Kagome Gym")).isEqualTo("kagome gym");
        assertThat(GymSearchText.normalize("AG")).isEqualTo("ag");
    }

    @Test
    void searchTextJoinsNameProviderAndCity() {
        assertThat(GymSearchText.of("Kraftwerk Köln Südstadt", "Kraftwerk Fitness GmbH", "Köln")).isEqualTo("kraftwerk koeln suedstadt kraftwerk fitness koeln");
        assertThat(GymSearchText.of("Eisenhalle", null, "Berlin")).isEqualTo("eisenhalle berlin");
    }
}
