package app.gymprint.billing.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.billing.service.BillingAdminService;
import java.time.LocalDate;
import java.util.UUID;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * Abrechnung in der Administration (#255, ADR 0112): Mitglieder mit Zahlungsstatus und „Kostenweitergabe“. Nur
 * {@code ROLE_ADMIN} (SecurityConfiguration).
 */
@RestController
@RequestMapping("/api/admin/billing")
public class BillingAdminResource {

    private final BillingAdminService admin;
    private final CurrentUserService currentUser;

    public BillingAdminResource(BillingAdminService admin, CurrentUserService currentUser) {
        this.admin = admin;
        this.currentUser = currentUser;
    }

    /**
     * @param passThrough Kosten weitergeben ({@code true}) oder aussetzen
     * @param effectiveFrom ab diesem Tag, leer = heute
     * @param discardPending beim Aussetzen: noch nicht gemeldeten Verbrauch verwerfen
     */
    public record PassThroughRequest(Boolean passThrough, LocalDate effectiveFrom, Boolean discardPending) {}

    @GetMapping
    public BillingAdminService.Overview overview() {
        return admin.overview();
    }

    @PutMapping("/members/{id}/pass-through")
    public BillingAdminService.Member passThrough(@PathVariable UUID id, @RequestBody PassThroughRequest request) {
        return admin.setPassThrough(currentUser.ownerId(), id, Boolean.TRUE.equals(request.passThrough()), request.effectiveFrom(), Boolean.TRUE.equals(request.discardPending()));
    }
}
