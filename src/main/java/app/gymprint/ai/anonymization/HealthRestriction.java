package app.gymprint.ai.anonymization;

import java.util.Locale;

/**
 * Normierte Kategorien für Gesundheitsangaben (#97, docs/02 §3.7.16 „Vergröbern“): Nur diese gehen an das Modell, nie
 * Freitext, und nur mit Einwilligung ({@link AiRun#health}).
 */
public enum HealthRestriction {
    NECK("Nacken", "neck"),
    SHOULDER("Schulter", "shoulder"),
    ELBOW("Ellenbogen", "elbow"),
    WRIST("Handgelenk", "wrist"),
    UPPER_BACK("oberer Rücken", "upper back"),
    LOWER_BACK("unterer Rücken", "lower back"),
    HIP("Hüfte", "hip"),
    KNEE("Knie", "knee"),
    ANKLE("Sprunggelenk", "ankle"),
    CARDIOVASCULAR("Herz-Kreislauf", "cardiovascular");

    private final String german;
    private final String english;

    HealthRestriction(String german, String english) {
        this.german = german;
        this.english = english;
    }

    /** „Schulter eingeschränkt“ bzw. „shoulder restricted“. */
    String label(String language) {
        return "de".equals(language) ? german + " eingeschränkt" : english + " restricted";
    }

    @Override
    public String toString() {
        return name().toLowerCase(Locale.ROOT);
    }
}
