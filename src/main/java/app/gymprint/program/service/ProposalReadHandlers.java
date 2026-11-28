package app.gymprint.program.service;

import app.gymprint.program.domain.PlanProposal;
import app.gymprint.program.domain.ProposalChange;
import app.gymprint.program.repository.PlanProposalRepository;
import app.gymprint.program.repository.ProposalChangeRepository;
import app.gymprint.sync.service.ConflictRule;
import app.gymprint.sync.service.SyncErrors;
import app.gymprint.sync.service.SyncHandler;
import app.gymprint.sync.service.SyncOperation;
import app.gymprint.sync.service.SyncOutcome;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import java.util.function.Consumer;
import org.springframework.stereotype.Component;
import tools.jackson.databind.json.JsonMapper;

/**
 * Spiegel der Planvorschläge (#107, {@link ConflictRule#SERVER_ONLY}): Zustand, Erklärung, vorgeschlagene Version und
 * Änderungen, damit Geräte einen Vorschlag auch offline ansehen (Klärung #23 Punkt 5). Die Momentaufnahme bleibt auf
 * dem Server. Jede Operation wird abgewiesen.
 */
final class ProposalReadHandlers {

    private ProposalReadHandlers() {}

    static Map<String, Object> proposalState(PlanProposal proposal, JsonMapper json) {
        Map<String, Object> state = new LinkedHashMap<>();
        state.put("id", proposal.getId());
        state.put("version", proposal.getVersion());
        state.put("programId", proposal.getProgramId());
        state.put("previousProposalId", proposal.getPreviousProposalId());
        state.put("status", proposal.getStatus());
        state.put("trigger", proposal.getTrigger());
        state.put("triggerRule", proposal.getTriggerRule());
        state.put("kind", proposal.getKind());
        state.put("gymId", proposal.getGymId());
        state.put("validUntil", proposal.getValidUntil() == null ? null : proposal.getValidUntil().toString());
        state.put("explanation", proposal.getExplanation());
        state.put("proposedVersion", json.readTree(proposal.getProposedVersion()));
        state.put("failureReason", proposal.getFailureReason());
        state.put("startedAt", proposal.getStartedAt().toString());
        state.put("finishedAt", proposal.getFinishedAt() == null ? null : proposal.getFinishedAt().toString());
        state.put("decidedAt", proposal.getDecidedAt() == null ? null : proposal.getDecidedAt().toString());
        return state;
    }

    static Map<String, Object> changeState(ProposalChange change, JsonMapper json) {
        Map<String, Object> state = new LinkedHashMap<>();
        state.put("id", change.getId());
        state.put("version", change.getVersion());
        state.put("proposalId", change.getProposalId());
        state.put("position", change.getPosition());
        state.put("kind", change.getKind());
        state.put("dayIndex", change.getDayIndex());
        state.put("dayLabel", change.getDayLabel());
        state.put("slotKey", change.getSlotKey());
        state.put("oldExerciseId", change.getOldExerciseId());
        state.put("newExerciseId", change.getNewExerciseId());
        state.put("reason", change.getReason());
        state.put("explanation", change.getExplanation());
        state.put("facts", json.readTree(change.getFacts()));
        state.put("decision", change.getDecision());
        return state;
    }

    @Component
    static class PlanProposalSyncHandler implements SyncHandler {

        private final PlanProposalRepository proposals;
        private final JsonMapper json;

        PlanProposalSyncHandler(PlanProposalRepository proposals, JsonMapper json) {
            this.proposals = proposals;
            this.json = json;
        }

        @Override
        public String entity() {
            return ProgramProposalService.ENTITY;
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
            return proposals.findByIdAndOwnerId(id, ownerId).map(p -> proposalState(p, json));
        }

        @Override
        public void snapshot(UUID ownerId, Consumer<Map<String, Object>> sink) {
            proposals.findAllByOwnerIdOrderByStartedAtAscIdAsc(ownerId).forEach(p -> sink.accept(proposalState(p, json)));
        }
    }

    @Component
    static class ProposalChangeSyncHandler implements SyncHandler {

        private final ProposalChangeRepository changes;
        private final JsonMapper json;

        ProposalChangeSyncHandler(ProposalChangeRepository changes, JsonMapper json) {
            this.changes = changes;
            this.json = json;
        }

        @Override
        public String entity() {
            return ProgramProposalService.CHANGE_ENTITY;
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
            return changes.findByIdAndOwnerId(id, ownerId).map(c -> changeState(c, json));
        }

        @Override
        public void snapshot(UUID ownerId, Consumer<Map<String, Object>> sink) {
            changes.findAllByOwnerIdOrderByProposalIdAscPositionAsc(ownerId).forEach(c -> sink.accept(changeState(c, json)));
        }
    }
}
