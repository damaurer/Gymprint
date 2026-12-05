package app.gymprint.ai.service;

import static org.assertj.core.api.Assertions.assertThat;

import app.gymprint.ai.service.OnboardingExtraction.Extraction;
import java.util.List;
import org.junit.jupiter.api.Test;
import tools.jackson.databind.json.JsonMapper;

/** Erkennung ohne Modell, Prüfung der Modellantwort und Gesundheitsstellen im Erstgespräch (#111). */
class OnboardingExtractionTest {

    private final JsonMapper json = JsonMapper.builder().build();

    @Test
    void readsDaysAndDurationWithoutModel() {
        Extraction found = OnboardingExtraction.fallback("Dreimal die Woche nach der Arbeit, etwa eine Stunde");
        assertThat(found.findings().get(OnboardingField.DAYS_PER_WEEK).value()).isEqualTo(3);
        assertThat(found.findings().get(OnboardingField.DAYS_PER_WEEK).quote()).isEqualTo("Dreimal die Woche");
        assertThat(found.findings().get(OnboardingField.SESSION_MINUTES).value()).isEqualTo(60);
        assertThat(OnboardingExtraction.fallback("3x pro Woche je 45 min").findings().get(OnboardingField.SESSION_MINUTES).value()).isEqualTo(45);
        assertThat(OnboardingExtraction.fallback("three times a week, an hour and a half").findings().get(OnboardingField.SESSION_MINUTES).value()).isEqualTo(90);
    }

    @Test
    void readsWeeklyTimeGoalsAndAnswers() {
        Extraction found = OnboardingExtraction.fallback("Dreimal die Woche je 90 Minuten, aber nur zwei Stunden pro Woche");
        assertThat(found.weeklyMinutes()).isEqualTo(120);
        assertThat(found.findings().get(OnboardingField.DAYS_PER_WEEK).value()).isEqualTo(3);
        assertThat(found.findings().get(OnboardingField.SESSION_MINUTES).value()).isEqualTo(90);
        assertThat(OnboardingExtraction.fallback("Ich will abnehmen und Maximalkraft aufbauen").goals()).containsExactly("fat_loss", "strength");
        assertThat(OnboardingExtraction.fallback("Ich bin Anfänger").findings().get(OnboardingField.EXPERIENCE).value()).isEqualTo("beginner");
        assertThat(OnboardingExtraction.fallback("Ja, gerne!").answer()).isEqualTo("yes");
        assertThat(OnboardingExtraction.fallback("Nein danke").answer()).isEqualTo("no");
        assertThat(OnboardingExtraction.enough("Reicht so, erstell den Plan")).isTrue();
        assertThat(OnboardingExtraction.enough("That's enough, make my plan")).isTrue();
    }

    @Test
    void findsHealthPassagesButNotNegations() {
        String answer = "Ich will Muskeln aufbauen und habe Probleme mit der linken Schulter";
        List<int[]> passages = OnboardingExtraction.healthPassages(answer);
        assertThat(passages).hasSize(1);
        String passage = answer.substring(passages.getFirst()[0], passages.getFirst()[1]);
        assertThat(passage).isEqualTo("habe Probleme mit der linken Schulter");
        assertThat(OnboardingExtraction.withoutPassages(answer, passages)).isEqualTo("Ich will Muskeln aufbauen und […]");
        assertThat(OnboardingExtraction.bodyAreas(passage)).containsExactly("shoulder_left");
        assertThat(OnboardingExtraction.bodyAreas("Knieschmerzen")).containsExactly("knee_left", "knee_right");
        assertThat(OnboardingExtraction.healthPassages("Ich habe keine Beschwerden")).isEmpty();
        assertThat(OnboardingExtraction.healthPassages("Ich will einen breiten Rücken")).isEmpty();
    }

    @Test
    void dropsInvalidValuesAndQuotesThatAreNotVerbatim() {
        String original = "Fünfmal die Woche, zwei Stunden";
        String output = "{\"days_per_week\":{\"value\":9,\"quote\":\"Fünfmal\",\"confidence\":0.9},"
            + "\"session_minutes\":{\"value\":120,\"quote\":\"etwa zwei Stunden\",\"confidence\":0.9},"
            + "\"goal\":{\"value\":\"world_domination\",\"quote\":null,\"confidence\":1},"
            + "\"answer\":\"maybe\",\"notes\":[\"  Halbmarathon im Mai \"]}";
        Extraction parsed = OnboardingExtraction.parse(output, original, json);
        assertThat(parsed.findings()).doesNotContainKeys(OnboardingField.DAYS_PER_WEEK, OnboardingField.GOAL);
        assertThat(parsed.findings().get(OnboardingField.SESSION_MINUTES).value()).isEqualTo(120);
        assertThat(parsed.findings().get(OnboardingField.SESSION_MINUTES).quote()).isNull();
        assertThat(parsed.answer()).isNull();
        assertThat(parsed.notes()).containsExactly("Halbmarathon im Mai");
        assertThat(OnboardingExtraction.parse("kein JSON", original, json)).isEqualTo(Extraction.NONE);
    }

    @Test
    void keepsBodyDataWithDecimalsTogetherAndSeparatesBackAreas() {
        String answer = "Ich bin 1,80 m groß und wiege 82,5 kg. Ich will abnehmen";
        List<int[]> passages = OnboardingExtraction.healthPassages(answer);
        assertThat(OnboardingExtraction.withoutPassages(answer, passages)).doesNotContain("1,80").doesNotContain("82,5").contains("abnehmen");
        assertThat(OnboardingExtraction.healthPassages("Ich bin 1.85 m")).hasSize(1);
        assertThat(OnboardingExtraction.bodyAreas("oberer Rücken tut weh")).containsExactly("upper_back");
        assertThat(OnboardingExtraction.bodyAreas("Rückenschmerzen")).containsExactly("lower_back");
        assertThat(OnboardingExtraction.healthPassages("I need more discipline")).isEmpty();
    }

    @Test
    void emptyLimitationFromTheModelIsNoStatement() {
        String output = "{\"limitations\":{\"value\":{\"bodyAreas\":[],\"avoidedMovements\":[]},\"quote\":null,\"confidence\":0.9}}";
        assertThat(OnboardingExtraction.parse(output, "Dreimal die Woche", json).findings()).doesNotContainKey(OnboardingField.LIMITATIONS);
        String named = "{\"limitations\":{\"value\":{\"bodyAreas\":[\"knee_left\"],\"avoidedMovements\":[]},\"quote\":null,\"confidence\":0.9}}";
        assertThat(OnboardingExtraction.parse(named, "linkes Knie", json).findings()).containsKey(OnboardingField.LIMITATIONS);
    }
}
