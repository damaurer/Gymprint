package app.gymprint.ai.domain;

import app.gymprint.exercise.domain.WireValue;

/**
 * Wofür ein Lauf das Sprachmodell nutzt (#97): bestimmt die Modellkonfiguration ({@link #purpose()}) und markiert die
 * Kennzahlen der Anonymisierung. Jede Aufgabe läuft durch dieselbe Anonymisierung (docs/02 §3.7.16).
 */
public enum AiTask implements WireValue {
    /** Chat mit dem Trainer (#98 ff.). */
    CHAT(AiPurpose.CHAT),
    /** Programm- und Planerzeugung (docs/02 §3.7.9). */
    PLAN_GENERATION(AiPurpose.CHAT),
    /** Erstgespräch. */
    ONBOARDING(AiPurpose.CHAT),
    /** Übungssuche in Alltagssprache. */
    EXERCISE_SEARCH(AiPurpose.CHAT),
    /** „Beschreibung generieren“ für eine eigene Übung (#102, FA-EXER-08): kurzer Aufruf ohne Werkzeuge. */
    EXERCISE_DESCRIPTION(AiPurpose.CHAT),
    /**
     * Fehlende Beschreibungen des Grundbestands übersetzen bzw. verfassen (#104, E-56): Stapellauf ohne Person und ohne
     * Werkzeuge, Prompt wie {@link #EXERCISE_DESCRIPTION}.
     */
    LIBRARY_DESCRIPTION(AiPurpose.CHAT),
    /** Befehlsauswertung der Sprachsteuerung (docs/02 §3.10), nur bestätigter Text. */
    VOICE_COMMAND(AiPurpose.VOICE),
    /**
     * Trainingsgerät auf einem Foto erkennen (#253, ADR 0109): ein Aufruf mit genau einem vom Server neu kodierten Bild
     * ohne Metadaten; neben {@link #EQUIPMENT_SURVEY}, {@link #PLAN_PHOTO} und {@link #FOOD_PHOTO} die einzigen Aufgaben, die Bilder senden dürfen.
     */
    EQUIPMENT_PHOTO(AiPurpose.EQUIPMENT_PHOTO),
    /**
     * Alle Geräte eines Studios aus mehreren Fotos in einem Aufruf erfassen (ADR 0125): bis zu
     * {@code AiRun.MAX_SURVEY_IMAGES} vom Server neu kodierte Bilder ohne Metadaten, Modell wie {@link #EQUIPMENT_PHOTO}.
     */
    EQUIPMENT_SURVEY(AiPurpose.EQUIPMENT_PHOTO),
    /**
     * Trainingsplan auf einem Foto lesen (ADR 0122): ein Aufruf mit genau einem vom Server neu kodierten Bild ohne
     * Metadaten über das Modell des Chats (Tabellen und Handschrift brauchen das stärkere Modell).
     */
    PLAN_PHOTO(AiPurpose.CHAT),
    /**
     * Essen auf einem Foto erkennen (ADR 0128): ein Aufruf mit genau einem vom Server neu kodierten Bild ohne Metadaten
     * über das Modell des Chats (Mengen schätzen braucht das stärkere Modell).
     */
    FOOD_PHOTO(AiPurpose.CHAT),
    /** „Verbindung testen“ in der Administration, ohne Person. */
    CONNECTION_TEST(AiPurpose.CHAT);

    private final AiPurpose purpose;

    AiTask(AiPurpose purpose) {
        this.purpose = purpose;
    }

    /** Zweck der Modellkonfiguration, die diese Aufgabe verwendet. */
    public AiPurpose purpose() {
        return purpose;
    }
}
