package app.gymprint.rival.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.rival.service.RivalAccessPolicy;
import app.gymprint.rival.service.RivalPairingService;
import app.gymprint.rival.service.RivalPairingService.DisplayDto;
import app.gymprint.rival.service.RivalPairingService.PairingDto;
import app.gymprint.rival.service.RivalPairingService.RedeemCommand;
import app.gymprint.web.ratelimit.RateLimitKey;
import app.gymprint.web.ratelimit.RateLimited;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Size;
import java.util.UUID;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

/**
 * Verbinden per QR-Code und Zahlencode (#116, docs/02 §3.8a, ADR 0089). Alles nur online und nur mit gültiger
 * Einwilligung bei eingeschaltetem Modus. Token und Code reisen nur im Body, nie in der URL; Antworten werden nicht
 * gecacht.
 */
@RestController
@RequestMapping("/api/rivals/pairing")
public class RivalPairingResource {

    private final CurrentUserService currentUser;
    private final RivalPairingService pairing;
    private final RivalAccessPolicy access;
    private final RivalPairingStream stream;

    RivalPairingResource(CurrentUserService currentUser, RivalPairingService pairing, RivalAccessPolicy access, RivalPairingStream stream) {
        this.currentUser = currentUser;
        this.pairing = pairing;
        this.access = access;
        this.stream = stream;
    }

    /** QR-Token ({@code token}, aus dem Fragment der URL) oder Zahlencode ({@code code}), genau eines. */
    public record RedeemRequest(@Size(max = 64) String token, @Size(max = 16) String code) {}

    /** „Meinen Code zeigen“: neue Anzeige (höchstens 10 je Stunde, sonst 429 mit {@code Retry-After}). */
    @PostMapping("/displays")
    public ResponseEntity<DisplayDto> start() {
        return noStore(pairing.start(currentUser.ownerId()));
    }

    /** Nächster QR-Token der Anzeige; nach 5 Minuten oder nach dem Einlösen 409 {@code rival-pairing-display-ended}. */
    @PostMapping("/displays/{displayId}/token")
    @RateLimited(name = "rival-pairing-refresh", key = RateLimitKey.USER)
    public ResponseEntity<DisplayDto> refresh(@PathVariable UUID displayId) {
        return noStore(pairing.refresh(currentUser.ownerId(), displayId));
    }

    /** Code ausgeblendet oder Bildschirm verlassen: Token sofort ungültig. */
    @DeleteMapping("/displays/{displayId}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void stop(@PathVariable UUID displayId) {
        pairing.stop(currentUser.ownerId(), displayId);
    }

    /** Code einlösen; Antwort mit Vorgang, Name der zeigenden Person und Frist. */
    @PostMapping("/redeem")
    @RateLimited(name = "rival-pairing-redeem", key = RateLimitKey.USER)
    public ResponseEntity<PairingDto> redeem(@Valid @RequestBody RedeemRequest request) {
        return noStore(pairing.redeem(currentUser.ownerId(), new RedeemCommand(request.token(), request.code())));
    }

    /** Stand eines Vorgangs, nur für die beiden Beteiligten (sonst 404). */
    @GetMapping("/{pairingId}")
    public ResponseEntity<PairingDto> get(@PathVariable UUID pairingId) {
        return noStore(pairing.get(currentUser.ownerId(), pairingId));
    }

    /** „Verbinden“; haben beide bestätigt, besteht die Verbindung ({@code state = connected}). */
    @PostMapping("/{pairingId}/confirm")
    public ResponseEntity<PairingDto> confirm(@PathVariable UUID pairingId) {
        return noStore(pairing.confirm(currentUser.ownerId(), pairingId));
    }

    /** „Abbrechen“: der Vorgang ist verworfen, die Gegenseite erfährt nur „nicht verbunden“. */
    @PostMapping("/{pairingId}/decline")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void decline(@PathVariable UUID pairingId) {
        pairing.decline(currentUser.ownerId(), pairingId);
    }

    /** Ereignisstrom der Kopplung ({@code scanned}, {@code confirmed}, {@code connected}, {@code not-connected}). */
    @GetMapping(path = "/events", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public ResponseEntity<SseEmitter> events() {
        UUID ownerId = currentUser.ownerId();
        access.requireActive(ownerId);
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noCache())
            .header("X-Accel-Buffering", "no")
            .contentType(MediaType.TEXT_EVENT_STREAM)
            .body(stream.open(ownerId));
    }

    private static <T> ResponseEntity<T> noStore(T body) {
        return ResponseEntity.ok().cacheControl(CacheControl.noStore()).body(body);
    }
}
