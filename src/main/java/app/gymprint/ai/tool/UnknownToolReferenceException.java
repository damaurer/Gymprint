package app.gymprint.ai.tool;

/** Ein Verweis, den dieser Lauf nicht vergeben hat oder der der Person nicht gehört; nie mit Daten in der Meldung. */
public class UnknownToolReferenceException extends RuntimeException {

    public UnknownToolReferenceException() {
        super("Unknown reference");
    }
}
