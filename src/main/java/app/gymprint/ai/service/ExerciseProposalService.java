package app.gymprint.ai.service;

import app.gymprint.ai.domain.ExerciseProposal;
import app.gymprint.ai.domain.ExerciseProposalStatus;
import app.gymprint.ai.repository.ExerciseProposalRepository;
import app.gymprint.exercise.service.ExerciseService;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.web.rest.errors.NotFoundException;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.core.type.TypeReference;
import tools.jackson.databind.json.JsonMapper;

/**
 * Vorschauen des Trainers für recherchierte Übungen (#102, FA-EXER-12, docs/02 §3.7.7a Punkt 5): Das Werkzeug
 * {@code search_exercise_web} legt sie an, erst „Übernehmen“ legt die Übung über den Übungs-Service an (Herkunft
 * Agent, ungeprüft, für alle vorgeschlagen). Jede Änderung geht an die Änderungsfolge ({@code exercise-proposal}).
 * Entscheiden nur online über REST (Klärung #23 Punkt 5 sinngemäß); ansehen auch offline aus dem Spiegel.
 */
@Service
public class ExerciseProposalService {

    /** So lange bleibt eine Vorschau offen (Issue #102). */
    public static final Duration LIFETIME = Duration.ofDays(7);

    private final ExerciseProposalRepository proposals;
    private final ExerciseService exercises;
    private final SyncChangeRecorder changes;
    private final JsonMapper json;
    private final Clock clock;

    ExerciseProposalService(ExerciseProposalRepository proposals, ExerciseService exercises, SyncChangeRecorder changes, JsonMapper json, Clock clock) {
        this.proposals = proposals;
        this.exercises = exercises;
        this.changes = changes;
        this.json = json;
        this.clock = clock;
    }

    /** Neue offene Vorschau; {@code definition} enthält nur geprüfte Felder wie im Sync-Protokoll der Übungen. */
    @Transactional
    public UUID propose(UUID ownerId, UUID messageId, Map<String, Object> definition, List<String> sourceLinks) {
        Instant now = clock.instant();
        ExerciseProposal proposal = new ExerciseProposal(UUID.randomUUID(), ownerId, messageId, json.writeValueAsString(definition), json.writeValueAsString(sourceLinks), now.plus(LIFETIME));
        ExerciseProposal saved = proposals.saveAndFlush(proposal);
        changes.record(ownerId, ExerciseProposalSyncHandler.ENTITY, saved.getId(), SyncChangeKind.CREATED, saved.getVersion());
        return saved.getId();
    }

    /** Ergebnis von „Übernehmen“: die Übung und ob sie neu ist (sonst gab es inzwischen eine gleiche). */
    public record Accepted(UUID exerciseId, boolean created) {}

    /**
     * „Übernehmen“: legt die Übung an (Herkunft Agent, ungeprüft, für alle vorgeschlagen) und schließt die Vorschau.
     *
     * @throws NotFoundException fremde oder unbekannte Vorschau
     * @throws ExerciseProposalClosedException nicht mehr offen
     */
    @Transactional
    public Accepted accept(UUID ownerId, UUID id) {
        ExerciseProposal proposal = open(ownerId, id);
        ExerciseService.CoachExercise exercise = exercises.createFromCoachProposal(ownerId, definition(proposal), sourceLinks(proposal));
        proposal.accept(exercise.id(), clock.instant());
        save(ownerId, proposal);
        return new Accepted(exercise.id(), exercise.created());
    }

    /** „Verwerfen“: Es entsteht keine Übung. */
    @Transactional
    public void discard(UUID ownerId, UUID id) {
        ExerciseProposal proposal = open(ownerId, id);
        proposal.discard(clock.instant());
        save(ownerId, proposal);
    }

    Map<String, Object> definition(ExerciseProposal proposal) {
        return json.readValue(proposal.getDefinition(), new TypeReference<Map<String, Object>>() {});
    }

    List<String> sourceLinks(ExerciseProposal proposal) {
        return json.readValue(proposal.getSourceLinks(), new TypeReference<List<String>>() {});
    }

    private ExerciseProposal open(UUID ownerId, UUID id) {
        ExerciseProposal proposal = proposals.findByIdAndOwnerId(id, ownerId).orElseThrow(NotFoundException::new);
        ExerciseProposalStatus status = proposal.statusAt(clock.instant());
        if (status != ExerciseProposalStatus.OPEN) {
            throw new ExerciseProposalClosedException(status.wire());
        }
        return proposal;
    }

    private void save(UUID ownerId, ExerciseProposal proposal) {
        ExerciseProposal saved = proposals.saveAndFlush(proposal);
        changes.record(ownerId, ExerciseProposalSyncHandler.ENTITY, saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
    }
}
