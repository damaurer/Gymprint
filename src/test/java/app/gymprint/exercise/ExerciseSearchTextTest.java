package app.gymprint.exercise;

import static org.assertj.core.api.Assertions.assertThat;

import app.gymprint.exercise.domain.ExerciseSearchText;
import java.text.Normalizer;
import java.util.List;
import org.junit.jupiter.api.Test;

class ExerciseSearchTextTest {

    @Test
    void queriesAreFoldedLikeTheSearchText() {
        assertThat(ExerciseSearchText.normalize("Bankdrücken")).isEqualTo("bankdruecken");
        assertThat(ExerciseSearchText.normalize("  BANKDRUECKEN ")).isEqualTo("bankdruecken");
        assertThat(ExerciseSearchText.normalize("Kreuzheben (Rumänisch)")).isEqualTo("kreuzheben rumaenisch");
        assertThat(ExerciseSearchText.normalize("Fußheben")).isEqualTo("fussheben");
        assertThat(ExerciseSearchText.normalize("Développé couché")).isEqualTo("developpe couche");
        assertThat(ExerciseSearchText.normalize("3/4 Sit-Up")).isEqualTo("3 4 sit up");
        assertThat(ExerciseSearchText.normalize("%_*")).isEmpty();
    }

    @Test
    void decomposedUmlautsAreFoldedToo() {
        String decomposed = Normalizer.normalize("Bankdrücken", Normalizer.Form.NFD);
        assertThat(ExerciseSearchText.normalize(decomposed)).isEqualTo("bankdruecken");
    }

    @Test
    void searchTextHoldsBothSpellingsOfUmlautsAndEveryNameOnce() {
        String text = ExerciseSearchText.of("Bankdrücken LH", "Bench Press", List.of("Flachbankdrücken", "bench press"));
        assertThat(text).isEqualTo("bankdruecken lh bankdrucken lh bench press flachbankdruecken flachbankdrucken");
        assertThat(ExerciseSearchText.of("Plank", "Plank", List.of())).isEqualTo("plank");
    }
}
