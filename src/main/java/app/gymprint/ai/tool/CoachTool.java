package app.gymprint.ai.tool;

/**
 * Ein Werkzeug des KI-Trainers (#99). Ein neues Werkzeug ist eine weitere Bean mit {@code @Order}; {@link ToolRegistry}
 * nimmt es in Systemprompt, native Werkzeugliste und Ausführung auf.
 *
 * <p>Regeln (docs/02 §3.7.8): nur Daten der Person aus {@link ToolRequest#ownerId()}, nur über Dienste, keine löschenden
 * Werkzeuge und keine mit Wirkung nach außen; Zahlen klemmen, unbekannte Verweise sind ein Fehler; Ergebnisse ohne
 * UUIDs (Platzhalter über {@code run.ref}, Übungen für alle mit Slug-ID, {@link ExerciseRefs}).
 */
public interface CoachTool {
    /** Name wie im Modellaufruf, z. B. {@code get_workout_history}. */
    String name();

    /** Beschreibung für das Modell (englisch, für alle Sprachen gleich). */
    String description();

    /** JSON-Schema der Argumente (Objekt). */
    String inputSchema();

    /** Führt das Werkzeug aus; Fehler in den Argumenten als {@link ToolArgumentException}. */
    ToolResult call(ToolRequest request);
}
