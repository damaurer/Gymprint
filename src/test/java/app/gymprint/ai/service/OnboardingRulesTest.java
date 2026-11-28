package app.gymprint.ai.service;

import static org.assertj.core.api.Assertions.assertThat;

import app.gymprint.ai.service.OnboardingExtraction.Extraction;
import org.junit.jupiter.api.Test;

/** Wahl der nächsten Frage, Widersprüche und Annahmen im Erstgespräch (#111, FA-ONB-03 bis FA-ONB-07). */
class OnboardingRulesTest {

    private static OnboardingRules.Step turn(OnboardingState state, String answer) {
        boolean enough = OnboardingRules.apply(state, OnboardingExtraction.fallback(answer), null, false);
        return OnboardingRules.next(state, enough, false, false);
    }

    @Test
    void asksMissingRequiredFieldsFirstAndNeverKnownOnes() {
        OnboardingState state = new OnboardingState();
        OnboardingRules.Step step = turn(state, "Ich will Muskeln aufbauen, dreimal die Woche eine Stunde");
        assertThat(step.kind()).isEqualTo(OnboardingState.ASK_FIELD);
        assertThat(step.field()).isEqualTo(OnboardingField.EXPERIENCE);
        step = turn(state, "Fortgeschritten");
        assertThat(step.field()).isEqualTo(OnboardingField.GYM);
        assertThat(state.questions).isEqualTo(2);
    }

    @Test
    void assumesAfterSecondFollowUp() {
        OnboardingState state = new OnboardingState();
        turn(state, "Ich will Muskeln aufbauen, dreimal die Woche eine Stunde");
        assertThat(turn(state, "Hm").field()).isEqualTo(OnboardingField.EXPERIENCE);
        OnboardingRules.Step step = turn(state, "Hm");
        assertThat(step.field()).isEqualTo(OnboardingField.GYM);
        assertThat(state.field(OnboardingField.EXPERIENCE).status).isEqualTo(OnboardingState.ASSUMED);
        assertThat(state.field(OnboardingField.EXPERIENCE).value).isEqualTo("beginner");
        assertThat(state.assumptions).contains("experience");
        assertThat(step.assumed()).containsExactly(OnboardingField.EXPERIENCE);
    }

    @Test
    void exclusiveGoalsAndAvailabilityAreContradictions() {
        OnboardingState state = new OnboardingState();
        OnboardingRules.Step step = turn(state, "Abnehmen und Maximalkraft");
        assertThat(step.kind()).isEqualTo(OnboardingState.ASK_CONTRADICTION);
        assertThat(step.contradiction().kind).isEqualTo(OnboardingState.Contradiction.GOALS);
        assertThat(OnboardingRules.exclusive("hypertrophy", "fat_loss")).isFalse();

        OnboardingState time = new OnboardingState();
        step = turn(time, "Muskelaufbau, Anfänger, viermal die Woche je 90 Minuten, aber nur zwei Stunden pro Woche");
        assertThat(step.kind()).isEqualTo(OnboardingState.ASK_CONTRADICTION);
        assertThat(step.contradiction().kind).isEqualTo(OnboardingState.Contradiction.AVAILABILITY);
        // Dauer fehlt: sie folgt aus Wochenzeit und Tagen
        OnboardingState derived = new OnboardingState();
        turn(derived, "Muskelaufbau, dreimal die Woche, drei Stunden pro Woche");
        assertThat(derived.field(OnboardingField.SESSION_MINUTES).value).isEqualTo(60);
    }

    @Test
    void enoughOrTenQuestionsLeadToTheSummary() {
        OnboardingState state = new OnboardingState();
        OnboardingRules.Step step = turn(state, "Reicht so, erstell den Plan");
        assertThat(step.summary()).isTrue();
        assertThat(step.assumed()).containsExactlyElementsOf(OnboardingField.REQUIRED);
        assertThat(state.field(OnboardingField.DAYS_PER_WEEK).value).isEqualTo(3);

        OnboardingState many = new OnboardingState();
        many.questions = OnboardingRules.MAX_QUESTIONS;
        assertThat(OnboardingRules.next(many, false, false, false).summary()).isTrue();
        assertThat(OnboardingRules.apply(new OnboardingState(), Extraction.NONE, OnboardingRules.ENOUGH, false)).isTrue();
    }
}
