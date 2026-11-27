package app.gymprint.ai.tool;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

/** Testtabelle der Weiche für Planwünsche (#100, docs/02 §3.7.3), Vorlage LOCALlift {@code agent.test.ts}. */
class PlanRequestsTest {

    @ParameterizedTest
    @ValueSource(
        strings = {
            "Erstelle mir einen Push-Tag für Muskelaufbau mit Kurzhanteln",
            "Erstelle mir einen Push-Trainingsplan für Muskelaufbau.",
            "Ich bin Anfänger und trainiere zu Hause ohne Geräte. Erstelle mir ein Ganzkörper-Workout.",
            "Mach mir einen Beintag für Kraft.",
            "Ich brauche einen Pull-Tag für Muskelaufbau.",
            "Gib mir einen Trainingsplan für 3 Tage.",
            "Bau mir ein Workout für den Rücken",
            "Kannst du mir bitte ein Oberkörper-Training zusammenstellen?",
            "Plane mir eine Trainingseinheit für Schultern",
            "Create a push workout for hypertrophy with dumbbells",
            "Make me a leg day for strength.",
            "I need a full body workout for beginners at home.",
            "Give me a training plan with 6 exercises.",
            "Build me a pull day",
            "Plan me a routine for my arms",
            "I'd like a chest workout",
            "Erstelle mir einen Rückentag für Kraft",
            "Kannst du mir einen Brust-Tag bauen?",
            "Can you make me a push day?",
        }
    )
    void detectsAPlanRequest(String message) {
        assertThat(PlanRequests.isPlanRequest(message)).as(message).isTrue();
    }

    @ParameterizedTest
    @ValueSource(
        strings = {
            "Wie oft pro Woche sollte ich als Anfänger trainieren?",
            "Gib mir einen Tipp für den Beintag.",
            "Was hältst du von meinem Trainingsplan?",
            "Wie schütze ich beim Kreuzheben meinen unteren Rücken?",
            "Warum sollte ich einen Push-Tag machen?",
            "Erstelle mir einen Push/Pull/Beine Split.",
            "Erstelle mir Push, Pull und Beine",
            "Ist mein Plan gut so?",
            "Kannst du meinen Plan anschauen?",
            "Pack Face Pulls in meinen Plan",
            "Wie lief mein letztes Training?",
            "Why does my bench press stall?",
            "How often should I train legs?",
            "What do you think of my plan?",
            "Give me a tip for leg day",
            "Create a push/pull/legs split",
            "Explain how to build a workout",
            "Mach Bankdrücken in meinen Plan",
            "Bau Kniebeugen in meinen Trainingsplan ein",
            "Ich möchte meinen Plan ändern",
            "Mach meinen Push-Plan leichter",
            "Füge Dips zu meinem Push-Tag hinzu",
            "Ersetze im Plan das Bankdrücken durch Dips",
            "Wie mache ich einen guten Push-Tag?",
            "Was macht einen guten Trainingsplan aus?",
            "Erklär mir, wie man einen Trainingsplan macht",
            "Add face pulls to my workout",
            "Make my workout harder",
            "I want to change my plan",
            "What makes a good leg day?",
            "Should I make a new plan?",
            "",
        }
    )
    void ignoresQuestionsTipsAndSeveralSplits(String message) {
        assertThat(PlanRequests.isPlanRequest(message)).as(message).isFalse();
    }
}
