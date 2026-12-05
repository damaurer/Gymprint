package app.gymprint.plan.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.plan.service.SharedPlanService;
import app.gymprint.plan.service.SharedPlanService.AcceptedDto;
import app.gymprint.plan.service.SharedPlanService.PreviewDto;
import app.gymprint.web.ratelimit.RateLimitKey;
import app.gymprint.web.ratelimit.RateLimited;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.util.UUID;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * Geteilte Pläne öffnen (#62, ADR 0036). Links legt das Gerät über {@code /api/sync} an (Entität {@code shared-plan});
 * hier gibt es nur Vorschau und Übernahme, beide nur online und angemeldet. Das Token steht im Rumpf, nicht im Pfad,
 * damit es in keinem Zugriffsprotokoll landet. Die gemeinsame Ratenbegrenzung bremst das Durchprobieren von Tokens.
 */
@RestController
@RequestMapping("/api/shared-plans")
public class SharedPlanResource {

    private final SharedPlanService shared;
    private final CurrentUserService currentUser;

    public SharedPlanResource(SharedPlanService shared, CurrentUserService currentUser) {
        this.shared = shared;
        this.currentUser = currentUser;
    }

    public record PreviewRequest(@NotNull @Size(max = 200) String token) {}

    /** {@code planId}: vom Gerät erzeugte ID der Kopie, damit eine Wiederholung nichts doppelt anlegt. */
    public record AcceptRequest(@NotNull @Size(max = 200) String token, @NotNull UUID planId) {}

    @RateLimited(name = "shared-plans", key = RateLimitKey.USER)
    @PostMapping("/preview")
    public PreviewDto preview(@Valid @RequestBody PreviewRequest request) {
        return shared.preview(request.token());
    }

    @RateLimited(name = "shared-plans", key = RateLimitKey.USER)
    @PostMapping("/accept")
    public AcceptedDto accept(@Valid @RequestBody AcceptRequest request) {
        return shared.accept(currentUser.ownerId(), request.token(), request.planId());
    }
}
