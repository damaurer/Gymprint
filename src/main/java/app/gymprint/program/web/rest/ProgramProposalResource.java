package app.gymprint.program.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.program.service.ProgramProposalService;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * Gym für einen Programmvorschlag (#107, FR-23): Auswahl und Vorbelegung für das Bottom Sheet „Programm erstellen
 * lassen“. Vorschläge selbst liest der Client aus dem Spiegel ({@code plan-proposal}, {@code proposal-change});
 * angefordert wird über {@code POST /api/program/proposals} (Modul {@code ai}).
 */
@RestController
@RequestMapping("/api/program/proposals")
public class ProgramProposalResource {

    private final ProgramProposalService proposals;
    private final CurrentUserService currentUser;

    public ProgramProposalResource(ProgramProposalService proposals, CurrentUserService currentUser) {
        this.proposals = proposals;
        this.currentUser = currentUser;
    }

    /** Festes Gym, Standorte des Anbieters (meistgenutzter vorbelegt) und mitgenutzte Homegyms. */
    @GetMapping("/gyms")
    public ProgramProposalService.GymOptions gyms() {
        return proposals.gymOptions(currentUser.ownerId());
    }
}
