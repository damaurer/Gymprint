package app.gymprint.ai.tool;

import app.gymprint.ai.anonymization.AiRun;
import java.util.UUID;

/**
 * Aufruf eines Werkzeugs: die Person des Laufs (fest beim Start übernommen), der Lauf für Platzhalter und Vergröbern,
 * die Argumente mit schon zurückgeführten Platzhaltern und der Rahmen des Laufs ({@link ToolSession}: Originalnachricht
 * der Person, Modell für Werkzeuge mit eigenem Aufruf).
 */
public record ToolRequest(UUID ownerId, AiRun run, ToolArguments arguments, ToolSession session) {
    public ToolRequest(UUID ownerId, AiRun run, ToolArguments arguments) {
        this(ownerId, run, arguments, ToolSession.NONE);
    }

    /** {@code de} oder {@code en}. */
    public String language() {
        return run.language();
    }
}
