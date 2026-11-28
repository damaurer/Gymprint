package app.gymprint.ai.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.ai.domain.ChatMessage;
import app.gymprint.ai.service.AgentRunProperties;
import app.gymprint.ai.service.AgentRunService;
import app.gymprint.ai.service.AgentRunService.StartedRun;
import app.gymprint.ai.service.ConversationService;
import app.gymprint.web.ratelimit.RateLimitKey;
import app.gymprint.web.ratelimit.RateLimited;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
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
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;
import tools.jackson.databind.json.JsonMapper;

/**
 * KI-Trainer (#98, docs/02 §3.4 „KI-Trainer“, §3.7.1): Nachricht senden (legt einen Lauf an), Ereignisstrom eines
 * Laufs als Server-Sent Events, Abbruch und „Verlauf leeren“. Lesen der Konversationen läuft über die Synchronisation
 * ({@code conversation}, {@code chat-message}). Nur online; Inhalte nie in Logs.
 */
@RestController
@RequestMapping("/api/ai")
public class CoachResource {

    private final AgentRunService runs;
    private final ConversationService conversations;
    private final CurrentUserService currentUser;
    private final AgentRunProperties properties;
    private final JsonMapper json;

    public CoachResource(AgentRunService runs, ConversationService conversations, CurrentUserService currentUser, AgentRunProperties properties, JsonMapper json) {
        this.runs = runs;
        this.conversations = conversations;
        this.currentUser = currentUser;
        this.properties = properties;
        this.json = json;
    }

    public record MessageRequest(@NotBlank @Size(max = ChatMessage.MAX_USER_TEXT) String text) {}

    /** Schritt 1: Nachricht, leere Antwort und Lauf „wartend“; die Antwort kommt über {@code /runs/{id}/events}. */
    @RateLimited(name = "ai-messages", key = RateLimitKey.USER)
    @PostMapping("/conversations/{conversationId}/messages")
    @ResponseStatus(HttpStatus.ACCEPTED)
    public StartedRun send(@PathVariable UUID conversationId, @Valid @RequestBody MessageRequest request, HttpServletRequest http) {
        return runs.send(currentUser.ownerId(), conversationId, request.text().strip(), http.isUserInRole("ADMIN"));
    }

    /** Ob der Chat Debug-Daten zeigen kann (#103): nur für Administratoren und nur bei Freigabe in der Konfiguration. */
    public record DebugStatus(boolean available) {}

    @GetMapping("/debug")
    public DebugStatus debugStatus(HttpServletRequest http) {
        return new DebugStatus(http.isUserInRole("ADMIN") && runs.debugAvailable());
    }

    /**
     * Debug-Daten einer eigenen Antwort (#103, FA-AI-17): anonymisierte Anfragen, rohe Ausgaben, Werkzeugaufrufe und
     * gekürzte Ergebnisse je Iteration. Ohne ROLE_ADMIN, ohne Freigabe, für fremde Antworten oder Läufe ohne Debug 404.
     */
    @GetMapping(path = "/messages/{messageId}/debug", produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<String> debug(@PathVariable UUID messageId, HttpServletRequest http) {
        String debug = runs.debug(currentUser.ownerId(), messageId, http.isUserInRole("ADMIN"));
        return ResponseEntity.ok().cacheControl(CacheControl.noStore()).contentType(MediaType.APPLICATION_JSON).body(debug);
    }

    /**
     * Ereignisstrom eines Laufs: {@code snapshot}, {@code queued}, {@code started}, {@code token}, {@code tool_started},
     * {@code tool_finished}, {@code debug} (nur Administratoren, wenn erlaubt), {@code done}, {@code error}. Nach einem
     * Abriss verbindet der Client mit {@code Last-Event-ID} neu; ein Kommentar alle 15 Sekunden hält Proxys offen.
     */
    @GetMapping(path = "/runs/{runId}/events", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public ResponseEntity<SseEmitter> events(
        @PathVariable UUID runId,
        @RequestHeader(name = "Last-Event-ID", required = false) String lastEventId,
        HttpServletRequest request
    ) {
        UUID ownerId = currentUser.ownerId();
        SseEmitter emitter = new SseEmitter(properties.streamTimeout().toMillis());
        SseRunSubscriber subscriber = new SseRunSubscriber(emitter, json, request.isUserInRole("ADMIN"));
        Runnable closed = () -> {
            subscriber.close();
            runs.unsubscribe(runId, subscriber);
        };
        emitter.onCompletion(closed);
        emitter.onTimeout(() -> {
            closed.run();
            emitter.complete();
        });
        emitter.onError(error -> closed.run());
        try {
            runs.subscribe(ownerId, runId, subscriber, parse(lastEventId));
        } catch (RuntimeException e) {
            // Fremder oder unbekannter Lauf (404): Schreib-Thread des Abonnenten nicht offen lassen
            subscriber.close();
            throw e;
        }
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noCache())
            .header("X-Accel-Buffering", "no")
            .contentType(MediaType.TEXT_EVENT_STREAM)
            .body(emitter);
    }

    @PostMapping("/runs/{runId}/cancel")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void cancel(@PathVariable UUID runId) {
        runs.cancel(currentUser.ownerId(), runId);
    }

    /** „Verlauf leeren“ für eine Konversation. */
    @DeleteMapping("/conversations/{conversationId}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void clear(@PathVariable UUID conversationId) {
        conversations.clear(currentUser.ownerId(), conversationId);
    }

    /** „Verlauf leeren“ für alle Konversationen. */
    @DeleteMapping("/conversations")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void clearAll() {
        conversations.clearAll(currentUser.ownerId());
    }

    private static Long parse(String lastEventId) {
        if (lastEventId == null || lastEventId.isBlank()) {
            return null;
        }
        try {
            return Long.parseLong(lastEventId.strip());
        } catch (NumberFormatException e) {
            return null;
        }
    }
}
