package app.gymprint.example.web.rest;

import app.gymprint.example.service.ExampleNoteDto;
import app.gymprint.example.service.ExampleNoteService;
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.oidc.user.OidcUser;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * Fachlicher Endpunkt von Hand. Fremde oder unbekannte IDs ergeben 404, nie 403 (docs/02 §3.2).
 * Der Eigentümer ist das {@code sub} der Anmeldung; ab #43 liefert ihn eine gemeinsame Hilfe.
 */
@RestController
@RequestMapping("/api/example-notes")
public class ExampleNoteResource {

    private final ExampleNoteService service;

    public ExampleNoteResource(ExampleNoteService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    public ResponseEntity<ExampleNoteDto> get(@AuthenticationPrincipal OidcUser user, @PathVariable UUID id) {
        return ResponseEntity.of(service.find(UUID.fromString(user.getSubject()), id));
    }
}
