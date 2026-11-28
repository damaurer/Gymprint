package app.gymprint.ai.tool;

import java.util.UUID;

/**
 * Rahmen eines Laufs für die Werkzeuge (#100, #102): die Originalnachricht der Person (kleine Modelle lassen in
 * Argumenten Details weg, docs/02 §3.7.4), ein {@link ToolModel} für Werkzeuge mit eigenem Modellaufruf, die Antwort des
 * Laufs (für Vorschau-Karten im Chat), der Verlauf der Werkzeuge im Lauf ({@link ToolRunState}), ob es ein
 * Hintergrundlauf ist und das Tageskontingent für zusätzliche Aufrufe (Websuche). Alles kommt aus der Agentenschleife,
 * nie aus Argumenten des Modells.
 *
 * @param userMessage neue Nachricht der Person, leer ohne Lauf
 * @param messageId Antwort des Trainers in diesem Lauf; {@code null} ohne Lauf
 * @param background Hintergrundlauf (Programmerstellung, #107): keine Websuche
 * @param quota zählt eine weitere Anfrage zum Tageskontingent der Person
 */
public record ToolSession(String userMessage, ToolModel model, UUID messageId, ToolRunState state, boolean background, Quota quota) {
    /** Zählt eine Anfrage zum Tageskontingent; {@code false}, wenn es aufgebraucht ist. */
    @FunctionalInterface
    public interface Quota {
        Quota NONE = () -> false;

        boolean reserve();

        /** Gibt eine gezählte Anfrage zurück, die nichts beim Anbieter verbraucht hat. */
        default void release() {}
    }

    public static final ToolSession NONE = new ToolSession("", ToolModel.NONE);

    public ToolSession {
        userMessage = userMessage == null ? "" : userMessage;
        model = model == null ? ToolModel.NONE : model;
        state = state == null ? ToolRunState.NONE : state;
        quota = quota == null ? Quota.NONE : quota;
    }

    public ToolSession(String userMessage, ToolModel model) {
        this(userMessage, model, null, ToolRunState.NONE, false, Quota.NONE);
    }
}
