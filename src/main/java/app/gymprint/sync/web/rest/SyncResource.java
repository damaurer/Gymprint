package app.gymprint.sync.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.sync.service.SyncFeedService;
import app.gymprint.sync.service.SyncOperation;
import app.gymprint.sync.service.SyncResult;
import app.gymprint.sync.service.SyncService;
import app.gymprint.web.ratelimit.RateLimited;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.PositiveOrZero;
import jakarta.validation.constraints.Size;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.UUID;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/**
 * Synchronisation der Offline-Kopie (#48, docs/02 §3.4, ADR 0023): Warteschlange senden, Änderungen seit einer
 * Folge-Nummer holen, Erstbefüllung. Der Eigentümer kommt immer aus der Anmeldung.
 */
@RestController
@RequestMapping("/api/sync")
public class SyncResource {

    private final SyncService sync;
    private final SyncFeedService feed;
    private final CurrentUserService currentUser;

    public SyncResource(SyncService sync, SyncFeedService feed, CurrentUserService currentUser) {
        this.sync = sync;
        this.feed = feed;
        this.currentUser = currentUser;
    }

    /** Stapel aus der Warteschlange, höchstens 200 Operationen (docs/02 §3.6). */
    public record PushRequest(@NotNull @Size(min = 1, max = 200) List<@Valid @NotNull SyncOperation> operations) {}

    public record PushResponse(List<SyncResult> results) {}

    @PostMapping("/push")
    @RateLimited(name = "sync-push")
    public PushResponse push(@Valid @RequestBody PushRequest request) {
        return new PushResponse(sync.push(currentUser.ownerId(), request.operations()));
    }

    /**
     * Änderungen der Person seit {@code since}; mit {@code scopeSince} zusätzlich die Änderungen gemeinsamer Daten
     * (Gyms) im Spiegelungsumfang der Person seit dieser Folge-Nummer (#80, ADR 0053).
     */
    @GetMapping("/changes")
    public SyncFeedService.ChangesDto changes(
        @RequestParam(defaultValue = "0") @PositiveOrZero long since,
        @RequestParam(required = false) @PositiveOrZero Long scopeSince,
        @RequestParam(required = false) @Min(1) @Max(1000) Integer limit
    ) {
        return feed.changes(currentUser.ownerId(), since, scopeSince, limit);
    }

    /**
     * Gestreamt, aber im Anfrage-Thread: Ein {@code StreamingResponseBody} liefe asynchron, und Spring Session
     * speicherte eine neue Sitzung dann aus zwei Threads zugleich (doppelter Schlüssel in {@code http_session}).
     */
    @GetMapping("/snapshot")
    @RateLimited(name = "sync-snapshot")
    public void snapshot(HttpServletResponse response) throws IOException {
        UUID ownerId = currentUser.ownerId();
        response.setStatus(HttpServletResponse.SC_OK);
        response.setContentType(MediaType.APPLICATION_JSON_VALUE);
        response.setCharacterEncoding(StandardCharsets.UTF_8.name());
        feed.snapshot(ownerId, response.getOutputStream());
    }
}
