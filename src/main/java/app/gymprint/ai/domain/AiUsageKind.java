package app.gymprint.ai.domain;

import app.gymprint.exercise.domain.WireValue;

/**
 * Wofür eine Person KI-Kosten verursacht hat (#254, ADR 0110): die Aufteilung in „Verbrauch“ und in der
 * Administration. Ergibt sich aus der {@link AiTask} des Laufs ({@link #of}); ein Aufruf kann sie über den Kontext der
 * Anfrage ({@link #CONTEXT_KEY}) genauer angeben, etwa die Auswertung der Websuche im Chat ({@link #WEB_SEARCH}) oder
 * automatisch angestoßene Programmvorschläge ({@link #BACKGROUND}).
 */
public enum AiUsageKind implements WireValue {
    /** Trainer, Erstgespräch, Übungssuche und -beschreibung. */
    CHAT,
    /** Plan- und Programmerzeugung auf Wunsch der Person, auch Pläne vom Foto. */
    PLAN,
    /** Befehlsauswertung der Sprachsteuerung. */
    VOICE,
    /** Geräteerkennung per Foto. */
    EQUIPMENT_PHOTO,
    /** Essen per Foto in der Ernährung. */
    FOOD_PHOTO,
    /** Auswertung einer Websuche nach Übungen. */
    WEB_SEARCH,
    /** Hintergrundaufgaben ohne Anstoß der Person (automatische Programmvorschläge). */
    BACKGROUND,
    /** Läufe ohne Person (Verbindungstest, Stapellauf der Bibliothek); nur in den Metriken. */
    ADMIN;

    /** Schlüssel im Kontext der {@code ChatClientRequest}, Wert eine {@link AiUsageKind}. */
    public static final String CONTEXT_KEY = "gymprint.ai.usage-kind";

    /** Art einer Aufgabe, wenn der Aufruf nichts Genaueres angibt. */
    public static AiUsageKind of(AiTask task) {
        if (task == null) {
            return ADMIN;
        }
        return switch (task) {
            case CHAT, ONBOARDING, EXERCISE_SEARCH, EXERCISE_DESCRIPTION -> CHAT;
            case PLAN_GENERATION, PLAN_PHOTO -> PLAN;
            case VOICE_COMMAND -> VOICE;
            case EQUIPMENT_PHOTO, EQUIPMENT_SURVEY -> EQUIPMENT_PHOTO;
            case FOOD_PHOTO -> FOOD_PHOTO;
            case LIBRARY_DESCRIPTION, CONNECTION_TEST -> ADMIN;
        };
    }
}
