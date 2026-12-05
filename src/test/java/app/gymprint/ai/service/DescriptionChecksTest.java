package app.gymprint.ai.service;

import static org.assertj.core.api.Assertions.assertThat;

import app.gymprint.exercise.domain.DescriptionLanguage;
import org.junit.jupiter.api.Test;

/** Automatische Prüfungen erzeugter Beschreibungen (#104, ADR 0077). */
class DescriptionChecksTest {

    static final String GERMAN =
        "Stell dich schulterbreit hin und halte die Hantel vor der Brust. Beuge die Knie und schieb die Hüfte nach hinten, bis die Oberschenkel waagrecht sind. Drück dich danach wieder nach oben. Achte darauf, dass die Knie nicht nach innen fallen.";

    static final String ENGLISH =
        "Stand with your feet shoulder-width apart and hold the dumbbell at your chest. Bend your knees and push your hips back until your thighs are parallel. Drive back up. Avoid letting your knees cave in.";

    @Test
    void cleanTextsInTheRightLanguagePass() {
        assertThat(DescriptionChecks.failures(GERMAN, DescriptionLanguage.DE, "reps_weight")).isEmpty();
        assertThat(DescriptionChecks.failures(ENGLISH, DescriptionLanguage.EN, "reps_weight")).isEmpty();
    }

    @Test
    void wrongLanguageLengthLinksAndHtmlFail() {
        assertThat(DescriptionChecks.failures(ENGLISH, DescriptionLanguage.DE, "reps_weight")).contains("language");
        assertThat(DescriptionChecks.failures("Drück die Hantel.", DescriptionLanguage.DE, "reps_weight")).contains("length");
        assertThat(DescriptionChecks.failures(GERMAN.repeat(4), DescriptionLanguage.DE, "reps_weight")).contains("length");
        assertThat(DescriptionChecks.failures(GERMAN + " Mehr unter https://example.com.", DescriptionLanguage.DE, "reps_weight")).contains("link");
        assertThat(DescriptionChecks.failures(GERMAN + " Mehr auf gymvideos.com.", DescriptionLanguage.DE, "reps_weight")).contains("link");
        assertThat(DescriptionChecks.failures("<p>" + GERMAN + "</p>", DescriptionLanguage.DE, "reps_weight")).contains("html");
        assertThat(DescriptionChecks.failures("**Ausführung** " + GERMAN, DescriptionLanguage.DE, "reps_weight")).contains("html");
        assertThat(DescriptionChecks.failures("", DescriptionLanguage.DE, "reps_weight")).containsExactly("empty");
    }

    @Test
    void numbersMustNotContradictTheTrackingType() {
        assertThat(DescriptionChecks.failures(GERMAN + " Mach 3 Sätze mit 10 Wiederholungen.", DescriptionLanguage.DE, "reps_weight")).contains("numbers");
        assertThat(DescriptionChecks.failures(ENGLISH + " Use 20 kg.", DescriptionLanguage.EN, "reps_weight")).contains("numbers");
        assertThat(DescriptionChecks.failures(GERMAN + " Halte 30 Sekunden.", DescriptionLanguage.DE, "reps_weight")).contains("numbers");
        // Dauer passt zum Halten auf Zeit, Winkel sind keine Vorgabe
        assertThat(DescriptionChecks.failures(GERMAN.replace("Drück dich", "Halte 30 Sekunden, dann drück dich"), DescriptionLanguage.DE, "hold_time")).isEmpty();
        assertThat(DescriptionChecks.failures(GERMAN.replace("waagrecht", "im 90-Grad-Winkel"), DescriptionLanguage.DE, "reps_weight")).isEmpty();
    }
}
