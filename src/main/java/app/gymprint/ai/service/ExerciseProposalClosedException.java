package app.gymprint.ai.service;

import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import java.util.Map;
import org.springframework.http.HttpStatus;

/**
 * Die Vorschau ist nicht mehr offen (#102): schon übernommen, verworfen oder nach sieben Tagen abgelaufen. 409 mit dem
 * aktuellen {@code status}.
 */
public class ExerciseProposalClosedException extends GymprintException {

    private final String status;

    public ExerciseProposalClosedException(String status) {
        super(HttpStatus.CONFLICT, ProblemTypes.type("exercise-proposal-closed"), "error.ai.proposalClosed");
        this.status = status;
    }

    @Override
    public Map<String, Object> getProperties() {
        return Map.of("status", status);
    }
}
