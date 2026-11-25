package app.gymprint.account.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.account.service.InvitationDto;
import app.gymprint.account.service.InvitationService;
import app.gymprint.account.service.MemberInvitationsDto;
import app.gymprint.web.ratelimit.RateLimited;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

/**
 * Einladungen durch Mitglieder (FA-AUTH-10, #46), nur bei einem Kontingent größer 0. Jede Person sieht und ändert nur
 * ihre eigenen; fremde IDs ergeben 404.
 */
@RestController
@RequestMapping("/api/invitations")
public class InvitationResource {

    private final InvitationService invitations;
    private final CurrentUserService currentUser;

    public InvitationResource(InvitationService invitations, CurrentUserService currentUser) {
        this.invitations = invitations;
        this.currentUser = currentUser;
    }

    @GetMapping
    public MemberInvitationsDto list() {
        return invitations.listOwn(currentUser.ownerId());
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    @RateLimited(name = "member-invitations")
    public InvitationDto invite(@Valid @RequestBody InviteRequest request) {
        return invitations.inviteAsMember(currentUser.ownerId(), request.email());
    }

    @PostMapping("/{id}/resend")
    @RateLimited(name = "member-invitations")
    public InvitationDto resend(@PathVariable UUID id) {
        return invitations.resend(id, currentUser.ownerId());
    }

    @PostMapping("/{id}/revoke")
    public InvitationDto revoke(@PathVariable UUID id) {
        return invitations.revoke(id, currentUser.ownerId());
    }

    public record InviteRequest(@NotBlank @Email @Size(max = 254) String email) {}
}
