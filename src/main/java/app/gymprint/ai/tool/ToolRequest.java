package app.gymprint.ai.tool;

import app.gymprint.ai.anonymization.AiRun;
import java.util.UUID;

/**
 * Aufruf eines Werkzeugs: die Person des Laufs (fest beim Start übernommen), der Lauf für Platzhalter und Vergröbern
 * und die Argumente mit schon zurückgeführten Platzhaltern.
 */
public record ToolRequest(UUID ownerId, AiRun run, ToolArguments arguments) {
    /** {@code de} oder {@code en}. */
    public String language() {
        return run.language();
    }
}
