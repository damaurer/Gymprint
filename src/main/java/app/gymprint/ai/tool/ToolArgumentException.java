package app.gymprint.ai.tool;

/** Argumente passen nicht zum Schema; die Meldung geht an das Modell und nennt nur den Parameter. */
public class ToolArgumentException extends RuntimeException {

    public ToolArgumentException(String message) {
        super(message);
    }
}
