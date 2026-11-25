package app.gymprint.example.web.rest;

import app.gymprint.account.service.CurrentUserService;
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
 * Problem Details (ADR 0006). Der Eigentümer kommt immer aus {@link CurrentUserService}, nie aus Pfad oder Inhalt (#43).
 */
@RestController
@RequestMapping("/api/example-notes")
public class ExampleNoteResource {

    private final ExampleNoteService service;
    private final CurrentUserService currentUser;

    public ExampleNoteResource(ExampleNoteService service, CurrentUserService currentUser) {
        this.service = service;
        this.currentUser = currentUser;
    }

    public record CreateRequest(UUID id, @NotBlank @Size(max = 500) String text) {}

    public record ChangeRequest(@PositiveOrZero long version, @NotBlank @Size(max = 500) String text) {}

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public ExampleNoteDto create(@Valid @RequestBody CreateRequest request) {
        return service.create(currentUser.ownerId(), request.id(), request.text());
    }

    @GetMapping("/{id}")
    public ExampleNoteDto get(@PathVariable UUID id) {
        return service.find(currentUser.ownerId(), id).orElseThrow(NotFoundException::new);
    }

    @PutMapping("/{id}")
    public ExampleNoteDto change(@PathVariable UUID id, @Valid @RequestBody ChangeRequest request) {
        return service.changeText(currentUser.ownerId(), id, request.version(), request.text()).orElseThrow(NotFoundException::new);
    }

    /** Testroute für die Ratenbegrenzung (gymprint.rate-limits.example im Profil test). */
    @RateLimited(name = "example", key = RateLimitKey.USER)
    @GetMapping("/limited")
    public String limited() {
        return "ok";
    }
}
