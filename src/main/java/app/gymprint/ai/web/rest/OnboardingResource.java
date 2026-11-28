package app.gymprint.ai.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.ai.domain.ChatMessage;
import app.gymprint.ai.service.OnboardingService;
import app.gymprint.ai.service.OnboardingStore.OnboardingDto;
import app.gymprint.web.ratelimit.RateLimitKey;
import app.gymprint.web.ratelimit.RateLimited;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import tools.jackson.databind.JsonNode;

/**
 * Erstgespräch (#111, docs/02 §3.7.14): starten oder fortsetzen, Antwort senden (Lauf wie im Chat, Antwort über
 * {@code /api/ai/runs/{id}/events}), Einwilligung für Gesundheitsangaben, „Reicht so“, Korrektur eines Felds,
 * Bestätigung und Abbruch. Nachrichten liest der Client über die Synchronisation ({@code chat-message}). Nur online.
 */
@RestController
@RequestMapping("/api/ai/onboarding")
public class OnboardingResource {

    private final OnboardingService onboarding;
    private final CurrentUserService currentUser;

    public OnboardingResource(OnboardingService onboarding, CurrentUserService currentUser) {
        this.onboarding = onboarding;
        this.currentUser = currentUser;
    }

    /** Startet ein Gespräch oder liefert das offene (auch von einem anderen Gerät). */
    @RateLimited(name = "ai-messages", key = RateLimitKey.USER)
    @PostMapping
    public OnboardingDto start() {
        return onboarding.start(currentUser.ownerId());
    }

    /** Offenes Gespräch; ohne eines 204. */
    @GetMapping("/current")
    public ResponseEntity<OnboardingDto> current() {
        return onboarding.current(currentUser.ownerId()).map(ResponseEntity::ok).orElseGet(() -> ResponseEntity.noContent().build());
    }

    @GetMapping("/{id}")
    public OnboardingDto get(@PathVariable UUID id) {
        return onboarding.get(currentUser.ownerId(), id);
    }

    /**
     * Antwort: {@code text} ist, was im Verlauf steht (bei einem Antwortvorschlag dessen Beschriftung), {@code chip} der
     * Wert des Vorschlags, {@code audio}, wenn die Antwort auf dem Gerät gesprochen wurde (nur für die Kennzahl).
     */
    public record MessageRequest(@NotBlank @Size(max = ChatMessage.MAX_USER_TEXT) String text, @Size(max = 64) String chip, Boolean audio) {}

    @RateLimited(name = "ai-messages", key = RateLimitKey.USER)
    @PostMapping("/{id}/messages")
    @ResponseStatus(HttpStatus.ACCEPTED)
    public OnboardingService.TurnResult send(@PathVariable UUID id, @Valid @RequestBody MessageRequest request, HttpServletRequest http) {
        return onboarding.send(currentUser.ownerId(), id, request.text().strip(), request.chip(), Boolean.TRUE.equals(request.audio()), http.isUserInRole("ADMIN"));
    }

    /** Einwilligung für Gesundheitsangaben aus dem Gespräch, mit der gezeigten Fassung der Erklärung. */
    public record ConsentRequest(@NotNull Boolean granted, @NotNull Integer version) {}

    @RateLimited(name = "ai-messages", key = RateLimitKey.USER)
    @PostMapping("/{id}/consent")
    @ResponseStatus(HttpStatus.ACCEPTED)
    public OnboardingService.TurnResult consent(@PathVariable UUID id, @Valid @RequestBody ConsentRequest request, HttpServletRequest http) {
        return onboarding.consent(currentUser.ownerId(), id, request.granted(), request.version(), http.isUserInRole("ADMIN"));
    }

    /** „Reicht so, erstell den Plan“: Zusammenfassung sofort. */
    @PostMapping("/{id}/enough")
    public OnboardingDto enough(@PathVariable UUID id) {
        return onboarding.enough(currentUser.ownerId(), id);
    }

    /** Korrektur eines Felds der Zusammenfassung (Wert wie in {@code fields[].value}; {@code null} leert optionale). */
    public record FieldRequest(JsonNode value) {}

    @PutMapping("/{id}/fields/{field}")
    public OnboardingDto correct(@PathVariable UUID id, @PathVariable String field, @RequestBody FieldRequest request) {
        return onboarding.correct(currentUser.ownerId(), id, field, request.value());
    }

    @PostMapping("/{id}/confirm")
    public OnboardingService.Confirmed confirm(@PathVariable UUID id) {
        return onboarding.confirm(currentUser.ownerId(), id);
    }

    @PostMapping("/{id}/cancel")
    public OnboardingDto cancel(@PathVariable UUID id) {
        return onboarding.cancel(currentUser.ownerId(), id);
    }
}
