package app.gymprint.notification.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.notification.domain.PushSubscription;
import app.gymprint.notification.service.PushSubscriptionService;
import app.gymprint.notification.service.PushSubscriptionService.Registration;
import app.gymprint.notification.service.PushSubscriptionService.SubscriptionDto;
import app.gymprint.notification.service.PushSubscriptionService.TestDto;
import app.gymprint.web.ratelimit.RateLimitKey;
import app.gymprint.web.ratelimit.RateLimited;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import java.util.List;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

/**
 * Web Push (#91, docs/02 §3.4 „Push“, ADR 0064): öffentlicher VAPID-Schlüssel, Abonnements dieses und der anderen Geräte
 * der Person und „Test senden“. Nur online; der Endpoint steht im Rumpf, nie im Pfad.
 */
@RestController
@RequestMapping("/api/push")
public class PushResource {

    private final PushSubscriptionService push;
    private final CurrentUserService currentUser;

    public PushResource(PushSubscriptionService push, CurrentUserService currentUser) {
        this.push = push;
        this.currentUser = currentUser;
    }

    public record PublicKeyDto(String publicKey) {}

    public record Keys(@NotBlank @Size(max = 100) String p256dh, @NotBlank @Size(max = 50) String auth) {}

    public record SubscriptionRequest(
        UUID id,
        @NotBlank @Size(max = PushSubscription.ENDPOINT_LENGTH) String endpoint,
        @NotNull @Valid Keys keys,
        @Size(max = 200) String deviceLabel,
        @Pattern(regexp = "android|ios|windows|macos|linux|other") String platform,
        @Pattern(regexp = "de|en") String language,
        @Size(max = PushSubscription.ENDPOINT_LENGTH) String previousEndpoint
    ) {}

    public record TestRequest(UUID subscriptionId) {}

    @GetMapping("/vapid-public-key")
    public PublicKeyDto publicKey() {
        return new PublicKeyDto(push.publicKey());
    }

    /** Anlegen oder erneuern (beim Öffnen der App, nach {@code pushsubscriptionchange}); siehe {@link Registration}. */
    @RateLimited(name = "push-subscriptions", key = RateLimitKey.USER)
    @PostMapping("/subscriptions")
    public SubscriptionDto register(@Valid @RequestBody SubscriptionRequest request) {
        return push.register(
            currentUser.ownerId(),
            new Registration(
                request.id(),
                request.endpoint(),
                request.keys().p256dh(),
                request.keys().auth(),
                request.deviceLabel(),
                request.platform(),
                request.language(),
                request.previousEndpoint()
            )
        );
    }

    @GetMapping("/subscriptions")
    public List<SubscriptionDto> list() {
        return push.list(currentUser.ownerId());
    }

    @DeleteMapping("/subscriptions/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void remove(@PathVariable UUID id) {
        push.remove(currentUser.ownerId(), id);
    }

    /** Testbenachrichtigung an ein Gerät oder alle; 202, die Zustellung läuft im Hintergrund. */
    @RateLimited(name = "push-test", key = RateLimitKey.USER)
    @PostMapping("/test")
    @ResponseStatus(HttpStatus.ACCEPTED)
    public TestDto test(@RequestBody(required = false) TestRequest request) {
        return push.sendTest(currentUser.ownerId(), request == null ? null : request.subscriptionId());
    }
}
