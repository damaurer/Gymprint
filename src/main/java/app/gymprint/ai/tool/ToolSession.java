package app.gymprint.ai.tool;

/**
 * Rahmen eines Laufs für die Werkzeuge (#100): die Originalnachricht der Person (kleine Modelle lassen in Argumenten
 * Details weg, docs/02 §3.7.4) und ein {@link ToolModel} für Werkzeuge mit eigenem Modellaufruf. Beides kommt aus der
 * Agentenschleife, nie aus Argumenten des Modells.
 *
 * @param userMessage neue Nachricht der Person, leer ohne Lauf
 */
public record ToolSession(String userMessage, ToolModel model) {
    public static final ToolSession NONE = new ToolSession("", ToolModel.NONE);

    public ToolSession {
        userMessage = userMessage == null ? "" : userMessage;
        model = model == null ? ToolModel.NONE : model;
    }
}
