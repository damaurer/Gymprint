package app.gymprint.ai.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.ai.service.ExerciseDescriptionService;
import app.gymprint.ai.service.ExerciseProposalService;
import app.gymprint.web.ratelimit.RateLimitKey;
import app.gymprint.web.ratelimit.RateLimited;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import java.util.List;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

/**
 * Übungen mit dem KI-Trainer (#102): Vorschau einer recherchierten Übung übernehmen oder verwerfen (FA-EXER-12) und
 * „Beschreibung generieren“ (FA-EXER-08). Nur online; die Vorschauen liest der Client aus dem Spiegel
 * ({@code exercise-proposal}). Inhalte nie in Logs.
 */
@RestController
@RequestMapping("/api/ai")
public class ExerciseCoachResource {

    private final ExerciseProposalService proposals;
    private final ExerciseDescriptionService descriptions;
    private final CurrentUserService currentUser;

    public ExerciseCoachResource(ExerciseProposalService proposals, ExerciseDescriptionService descriptions, CurrentUserService currentUser) {
        this.proposals = proposals;
        this.descriptions = descriptions;
        this.currentUser = currentUser;
    }

    /** „Übernehmen“: legt die Übung an (Herkunft Agent, ungeprüft, für alle vorgeschlagen); 409, wenn nicht mehr offen. */
    @PostMapping("/exercise-proposals/{id}/accept")
    public ExerciseProposalService.Accepted accept(@PathVariable UUID id) {
        return proposals.accept(currentUser.ownerId(), id);
    }

    /** „Verwerfen“: Es entsteht keine Übung. */
    @PostMapping("/exercise-proposals/{id}/discard")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void discard(@PathVariable UUID id) {
        proposals.discard(currentUser.ownerId(), id);
    }

    public record DescriptionRequest(
        @NotBlank @Size(max = 120) String name,
        @Size(max = 8) List<@Size(max = 40) String> muscleGroups,
        @Size(max = 40) String equipment,
        @Pattern(regexp = "de|en") String language
    ) {}

    public record DescriptionDto(String description) {}

    /** Vorschlag für eine Beschreibung; zählt zum Tageskontingent (429), 503 ohne Trainer. */
    @RateLimited(name = "ai-exercise-description", key = RateLimitKey.USER)
    @PostMapping("/exercise-description")
    public DescriptionDto describe(@Valid @RequestBody DescriptionRequest request) {
        String language = request.language() == null ? "de" : request.language();
        return new DescriptionDto(
            descriptions.describe(currentUser.ownerId(), new ExerciseDescriptionService.Request(request.name().strip(), request.muscleGroups(), request.equipment(), language))
        );
    }
}
