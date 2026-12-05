package app.gymprint.admin.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.account.service.InvitationDto;
import app.gymprint.account.service.InvitationService;
import app.gymprint.web.ratelimit.RateLimited;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.util.List;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

/**
 * Einladungen verwalten (FA-AUTH-02, FA-AUTH-09, #46): einladen, Liste, widerrufen, erneut senden, Kontingent für
 * Mitglieder (FA-AUTH-10). Nur ROLE_ADMIN. Einladen und erneut senden lösen E-Mails aus und sind begrenzt.
 */
@RestController
@RequestMapping("/api/admin/invitations")
public class InvitationAdminResource {

    private final InvitationService invitations;
    private final CurrentUserService currentUser;

    public InvitationAdminResource(InvitationService invitations, CurrentUserService currentUser) {
        this.invitations = invitations;
        this.currentUser = currentUser;
    }

    @GetMapping
    public List<InvitationDto> list() {
        return invitations.list();
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    @RateLimited(name = "invitations")
    public InvitationDto invite(@Valid @RequestBody InviteRequest request) {
        return invitations.inviteAsAdmin(currentUser.ownerId(), request.email());
    }

    @PostMapping("/{id}/resend")
    @RateLimited(name = "invitations")
    public InvitationDto resend(@PathVariable UUID id) {
        return invitations.resend(id, null);
    }

    @PostMapping("/{id}/revoke")
    public InvitationDto revoke(@PathVariable UUID id) {
        return invitations.revoke(id, null);
    }

    @GetMapping("/policy")
    public PolicyDto policy() {
        return new PolicyDto(invitations.memberQuota());
    }

    @PutMapping("/policy")
    public PolicyDto changePolicy(@Valid @RequestBody PolicyDto policy) {
        return new PolicyDto(invitations.changeMemberQuota(policy.memberQuota()));
    }

    public record InviteRequest(@NotBlank @Email @Size(max = 254) String email) {}

    /** @param memberQuota offene und angenommene Einladungen je Mitglied; 0 schaltet Einladungen durch Mitglieder ab */
    public record PolicyDto(@NotNull @Min(0) @Max(100) Integer memberQuota) {}
}
