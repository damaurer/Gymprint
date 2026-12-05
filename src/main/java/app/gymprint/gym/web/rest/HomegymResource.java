package app.gymprint.gym.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.gym.service.HomegymSharing;
import app.gymprint.gym.service.HomegymSharing.JoinedDto;
import app.gymprint.gym.service.HomegymSharing.PreviewDto;
import app.gymprint.gym.service.HomegymSharing.SharingDto;
import app.gymprint.web.ratelimit.RateLimitKey;
import app.gymprint.web.ratelimit.RateLimited;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.util.UUID;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

/**
 * Homegyms teilen und mitnutzen (#89, docs/02 §3.4 „Gyms“, ADR 0062). Links legt das Gerät über {@code /api/sync} an
 * (Entität {@code gym-share}), „Nicht mehr mitnutzen“ ebenso ({@code gym-member} löschen). Hier gibt es Vorschau und
 * Mitnutzen eines Links (nur online und angemeldet; das Token steht im Rumpf, nicht im Pfad, damit es in keinem
 * Zugriffsprotokoll landet), die Anzahl der Mitnutzenden und „Zugriff für alle beenden“ für den Eigentümer.
 */
@RestController
public class HomegymResource {

    private final HomegymSharing sharing;
    private final CurrentUserService currentUser;

    public HomegymResource(HomegymSharing sharing, CurrentUserService currentUser) {
        this.sharing = sharing;
        this.currentUser = currentUser;
    }

    public record TokenRequest(@NotNull @Size(max = 200) String token) {}

    /** Vorschau des Gerätebestands; unbekannte, abgelaufene und widerrufene Links ergeben 404 {@code gym-share-unavailable}. */
    @RateLimited(name = "gym-shares", key = RateLimitKey.USER)
    @PostMapping("/api/gym-shares/preview")
    public PreviewDto preview(@Valid @RequestBody TokenRequest request) {
        return sharing.preview(currentUser.ownerId(), request.token());
    }

    /** Mitnutzen; eine Wiederholung ändert nichts. Das Homegym kommt danach über den Spiegel aufs Gerät. */
    @RateLimited(name = "gym-shares", key = RateLimitKey.USER)
    @PostMapping("/api/gym-shares/join")
    public JoinedDto join(@Valid @RequestBody TokenRequest request) {
        return sharing.join(currentUser.ownerId(), request.token());
    }

    /** Anzahl der Mitnutzenden, nur für den Eigentümer (sonst 404); nie Namen. */
    @GetMapping("/api/gyms/{id}/sharing")
    public SharingDto sharing(@PathVariable UUID id) {
        return sharing.sharing(currentUser.ownerId(), id);
    }

    /** „Zugriff für alle beenden“: alle Links widerrufen, alle Mitnutzenden entfernen. */
    @PostMapping("/api/gyms/{id}/sharing/end")
    public SharingDto end(@PathVariable UUID id) {
        return sharing.endAll(currentUser.ownerId(), id);
    }
}
