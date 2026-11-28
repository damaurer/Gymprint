package app.gymprint.program.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.program.service.ProgramProposalService;
import app.gymprint.program.service.ProposalDecisions;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Size;
import java.util.List;
import java.util.Set;
import java.util.UUID;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * Gym für einen Programmvorschlag (#107, FR-23): Auswahl und Vorbelegung für das Bottom Sheet „Programm erstellen
 * lassen“. Vorschläge selbst liest der Client aus dem Spiegel ({@code plan-proposal}, {@code proposal-change});
 * angefordert wird über {@code POST /api/program/proposals} (Modul {@code ai}), ebenso die Rückfrage. Annehmen und
 * Ablehnen (#108) gehen nur online, weil gegen den aktuellen Stand auf dem Server geprüft wird (Klärung #23 Punkt 5).
 */
@RestController
@RequestMapping("/api/program/proposals")
public class ProgramProposalResource {

    private final ProgramProposalService proposals;
    private final ProposalDecisions decisions;
    private final CurrentUserService currentUser;

    public ProgramProposalResource(ProgramProposalService proposals, ProposalDecisions decisions, CurrentUserService currentUser) {
        this.proposals = proposals;
        this.decisions = decisions;
        this.currentUser = currentUser;
    }

    /**
     * @param keptChangeIds Änderungen, bei denen „Behalten“ gewählt ist (leer = ganz annehmen)
     * @param acknowledgeManualChanges Hinweis auf eigene Änderungen nach dem Vorschlag bestätigt
     */
    public record AcceptRequest(@Size(max = 200) Set<UUID> keptChangeIds, Boolean acknowledgeManualChanges) {}

    /** @param reasons Gründe aus {@link ProposalDecisions#REJECTION_REASONS}, @param text Freitext (beides freiwillig) */
    public record RejectRequest(@Size(max = 10) List<String> reasons, @Size(max = ProposalDecisions.MAX_REJECTION_TEXT) String text) {}

    /** Annehmen, ganz oder teilweise (FA-PROG-12, FA-PROG-17). */
    @PostMapping("/{id}/accept")
    public ProposalDecisions.DecisionResult accept(@PathVariable UUID id, @Valid @RequestBody(required = false) AcceptRequest request) {
        AcceptRequest body = request == null ? new AcceptRequest(null, null) : request;
        return decisions.accept(currentUser.ownerId(), id, body.keptChangeIds(), Boolean.TRUE.equals(body.acknowledgeManualChanges()));
    }

    /** Ablehnen; die bisherige Version bleibt aktiv. */
    @PostMapping("/{id}/reject")
    public ProposalDecisions.DecisionResult reject(@PathVariable UUID id, @Valid @RequestBody(required = false) RejectRequest request) {
        RejectRequest body = request == null ? new RejectRequest(null, null) : request;
        return decisions.reject(currentUser.ownerId(), id, body.reasons(), body.text());
    }

    /** Festes Gym, Standorte des Anbieters (meistgenutzter vorbelegt) und mitgenutzte Homegyms. */
    @GetMapping("/gyms")
    public ProgramProposalService.GymOptions gyms() {
        return proposals.gymOptions(currentUser.ownerId());
    }
}
