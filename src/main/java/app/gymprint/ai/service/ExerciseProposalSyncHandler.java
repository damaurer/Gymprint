package app.gymprint.ai.service;

import app.gymprint.ai.domain.ExerciseProposal;
import app.gymprint.ai.repository.ExerciseProposalRepository;
import app.gymprint.sync.service.ConflictRule;
import app.gymprint.sync.service.SyncErrors;
import app.gymprint.sync.service.SyncHandler;
import app.gymprint.sync.service.SyncOperation;
import app.gymprint.sync.service.SyncOutcome;
import java.time.Clock;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import java.util.function.Consumer;
import org.springframework.stereotype.Component;
import tools.jackson.core.type.TypeReference;
import tools.jackson.databind.json.JsonMapper;

/**
 * Spiegel der Vorschauen im Client (#102): Karte „VORSCHLAG DES TRAINERS“ im Chat ({@code messageId}) und an Ort und
 * Stelle, auch offline lesbar. Nur der Server schreibt; der Status rechnet den Ablauf nach sieben Tagen ein.
 */
@Component
public class ExerciseProposalSyncHandler implements SyncHandler {

    public static final String ENTITY = "exercise-proposal";

    private final ExerciseProposalRepository proposals;
    private final JsonMapper json;
    private final Clock clock;

    ExerciseProposalSyncHandler(ExerciseProposalRepository proposals, JsonMapper json, Clock clock) {
        this.proposals = proposals;
        this.json = json;
        this.clock = clock;
    }

    @Override
    public String entity() {
        return ENTITY;
    }

    @Override
    public ConflictRule conflictRule() {
        return ConflictRule.SERVER_ONLY;
    }

    @Override
    public SyncOutcome apply(UUID ownerId, SyncOperation operation) {
        throw SyncErrors.operationNotAllowed();
    }

    @Override
    public Optional<Map<String, Object>> read(UUID ownerId, UUID id) {
        return proposals.findByIdAndOwnerId(id, ownerId).map(this::state);
    }

    @Override
    public void snapshot(UUID ownerId, Consumer<Map<String, Object>> sink) {
        proposals.findAllByOwnerIdOrderByCreatedAtAscIdAsc(ownerId).forEach(proposal -> sink.accept(state(proposal)));
    }

    Map<String, Object> state(ExerciseProposal proposal) {
        Map<String, Object> state = new LinkedHashMap<>();
        state.put("id", proposal.getId());
        state.put("version", proposal.getVersion());
        state.put("messageId", proposal.getMessageId());
        state.put("status", proposal.statusAt(clock.instant()).wire());
        state.put("createdAt", proposal.getCreatedAt() == null ? null : proposal.getCreatedAt().toString());
        state.put("expiresAt", proposal.getExpiresAt().toString());
        state.put("decidedAt", proposal.getDecidedAt() == null ? null : proposal.getDecidedAt().toString());
        state.put("exerciseId", proposal.getExerciseId());
        state.put("exercise", json.readValue(proposal.getDefinition(), new TypeReference<Map<String, Object>>() {}));
        state.put("sourceLinks", json.readValue(proposal.getSourceLinks(), new TypeReference<List<String>>() {}));
        return state;
    }
}
