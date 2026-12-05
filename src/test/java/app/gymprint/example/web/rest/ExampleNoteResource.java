package app.gymprint.example.web.rest;

import app.gymprint.example.service.ExampleNoteDto;
import app.gymprint.example.service.ExampleNoteService;
import app.gymprint.web.ratelimit.RateLimitKey;
import app.gymprint.web.ratelimit.RateLimited;
import app.gymprint.web.rest.errors.NotFoundException;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.PositiveOrZero;
import jakarta.validation.constraints.Size;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.oidc.user.OidcUser;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

/**
 * Fachlicher Endpunkt von Hand. Fremde oder unbekannte IDs ergeben 404, nie 403 (docs/02 §3.2); Fehler als
 * Problem Details (ADR 0006). Der Eigentümer ist das {@code sub} der Anmeldung; ab #43 liefert ihn eine gemeinsame Hilfe.
 */
@RestController
@RequestMapping("/api/example-notes")
public class ExampleNoteResource {

    private final ExampleNoteService service;

    public ExampleNoteResource(ExampleNoteService service) {
        this.service = service;
    }

    public record CreateRequest(UUID id, @NotBlank @Size(max = 500) String text) {}

    public record ChangeRequest(@PositiveOrZero long version, @NotBlank @Size(max = 500) String text) {}

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public ExampleNoteDto create(@AuthenticationPrincipal OidcUser user, @Valid @RequestBody CreateRequest request) {
        return service.create(owner(user), request.id(), request.text());
    }

    @GetMapping("/{id}")
    public ExampleNoteDto get(@AuthenticationPrincipal OidcUser user, @PathVariable UUID id) {
        return service.find(owner(user), id).orElseThrow(NotFoundException::new);
    }

    @PutMapping("/{id}")
    public ExampleNoteDto change(@AuthenticationPrincipal OidcUser user, @PathVariable UUID id, @Valid @RequestBody ChangeRequest request) {
        return service.changeText(owner(user), id, request.version(), request.text()).orElseThrow(NotFoundException::new);
    }

    /** Testroute für die Ratenbegrenzung (gymprint.rate-limits.example im Profil test). */
    @RateLimited(name = "example", key = RateLimitKey.USER)
    @GetMapping("/limited")
    public String limited() {
        return "ok";
    }

    private static UUID owner(OidcUser user) {
        return UUID.fromString(user.getSubject());
    }
}
