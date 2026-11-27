package app.gymprint.ai.service;

import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import java.util.Map;
import java.util.UUID;
import org.springframework.http.HttpStatus;

/** „Der Trainer arbeitet noch“ (#98, FA-AI-16): Die Person hat schon einen aktiven Lauf. 409 mit dessen ID. */
public class CoachBusyException extends GymprintException {

    private final UUID runId;

    public CoachBusyException(UUID runId) {
        super(HttpStatus.CONFLICT, ProblemTypes.type("ai-busy"), "error.ai.busy");
        this.runId = runId;
    }

    @Override
    public Map<String, Object> getProperties() {
        return runId == null ? Map.of() : Map.of("runId", runId);
    }
}
