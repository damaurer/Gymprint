package app.gymprint.ai.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.ai.service.ProgramProposals;
import app.gymprint.program.service.ProgramProposalService;
import app.gymprint.web.ratelimit.RateLimitKey;
import app.gymprint.web.ratelimit.RateLimited;
import app.gymprint.program.service.ProposalDecisions;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

/**
 * „Programm erstellen lassen“ (#107, docs/02 §3.7.9): startet die Erstellung im Hintergrund und antwortet sofort mit
 * 202 und dem Vorschlag „in Erstellung“; den Fortgang liest der Client aus dem Spiegel ({@code plan-proposal}). Nur
 * online; 503 ohne Trainer, 429 nach {@code ProgramProposalService.MANUAL_LIMIT} Anforderungen am Tag.
 */
@RestController
@RequestMapping("/api/program/proposals")
public class ProgramProposalRequestResource {

    private final ProgramProposals proposals;
    private final ProposalDecisions decisions;
    private final CurrentUserService currentUser;

    public ProgramProposalRequestResource(ProgramProposals proposals, ProposalDecisions decisions, CurrentUserService currentUser) {
        this.proposals = proposals;
        this.decisions = decisions;
        this.currentUser = currentUser;
    }

    /** Rückfrage oder Änderungswunsch (FA-PROG-13), z. B. „Bitte keine Beinpresse“. */
    public record FollowUpRequest(@NotBlank @Size(max = 500) String text) {}

    /**
     * Rückfrage zu einem offenen Vorschlag (#108, docs/02 §3.7.9): startet eine Erstellung mit Auslöser „Rückfrage“ im
     * Gym des Vorschlags; der Wunsch geht als Bedingung in Rahmen und Auswahl ein, das Ergebnis ersetzt den Vorschlag.
     */
    @RateLimited(name = "program-proposal", key = RateLimitKey.USER)
    @PostMapping("/{id}/follow-up")
    @ResponseStatus(HttpStatus.ACCEPTED)
    public ProgramProposalService.Started followUp(@PathVariable UUID id, @Valid @RequestBody FollowUpRequest request) {
        UUID owner = currentUser.ownerId();
        ProgramProposalService.GymRequest gym = decisions.followUpGym(owner, id);
        return proposals.request(owner, ProgramProposalService.Trigger.FOLLOW_UP, gym, request.text());
    }

    /**
     * @param gymId Gym des Programms; leer = Vorbelegung
     * @param withoutGym ausdrücklich ohne Gym (verbreitete Geräte, E-24)
     * @param source Auslöser {@code initial} (Programm-Bildschirm, Dashboard) oder {@code manual} („Neuen Vorschlag anfordern“)
     * @param feedback Wunsch der Person (z. B. nach einer Ablehnung, #108)
     */
    public record ProposalRequest(UUID gymId, Boolean withoutGym, @Pattern(regexp = "initial|manual|follow_up") String source, @Size(max = 500) String feedback) {}

    @RateLimited(name = "program-proposal", key = RateLimitKey.USER)
    @PostMapping
    @ResponseStatus(HttpStatus.ACCEPTED)
    public ProgramProposalService.Started request(@Valid @RequestBody(required = false) ProposalRequest request) {
        ProposalRequest body = request == null ? new ProposalRequest(null, null, null, null) : request;
        ProgramProposalService.Trigger trigger = switch (body.source() == null ? "initial" : body.source()) {
            case "manual" -> ProgramProposalService.Trigger.MANUAL;
            case "follow_up" -> ProgramProposalService.Trigger.FOLLOW_UP;
            default -> ProgramProposalService.Trigger.INITIAL;
        };
        ProgramProposalService.GymRequest gym = new ProgramProposalService.GymRequest(body.gymId(), Boolean.TRUE.equals(body.withoutGym()));
        return proposals.request(currentUser.ownerId(), trigger, gym, body.feedback());
    }
}
