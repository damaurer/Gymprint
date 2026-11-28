package app.gymprint.rival.web.rest;

import app.gymprint.rival.service.RivalPairingNotice;
import app.gymprint.rival.service.RivalProperties;
import jakarta.annotation.PreDestroy;
import java.io.IOException;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionalEventListener;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;
import tools.jackson.databind.json.JsonMapper;

/**
 * Kurzer Ereignisstrom der Kopplung je Person (#116, docs/02 §3.8a Schritt 3, gleiche Technik wie #98): Die zeigende
 * Person erfährt hier, dass jemand eingelöst hat ({@code scanned} mit Name und Frist), beide erfahren
 * {@code confirmed}, {@code connected} und {@code not-connected}. Ein Kommentar alle 15 Sekunden hält Proxys offen.
 *
 * <p>Die Verbindungen leben im Speicher dieser Instanz (wie die Läufe des Trainers); Ereignisse kommen nach dem Commit.
 * Verpasst der Client eines, liest er den Stand über {@code GET /api/rivals/pairing/{id}}.
 */
@Component
class RivalPairingStream {

    private final Map<UUID, Set<SseEmitter>> emitters = new ConcurrentHashMap<>();
    private final JsonMapper json;
    private final RivalProperties properties;
    private final ScheduledExecutorService heartbeats = Executors.newSingleThreadScheduledExecutor(Thread.ofVirtual().name("gp-rival-pairing-sse").factory());

    RivalPairingStream(JsonMapper json, RivalProperties properties) {
        this.json = json;
        this.properties = properties;
        long period = properties.pairing().heartbeat().toMillis();
        heartbeats.scheduleAtFixedRate(this::heartbeat, period, period, TimeUnit.MILLISECONDS);
    }

    @PreDestroy
    void shutdown() {
        heartbeats.shutdownNow();
        emitters.values().forEach(set -> set.forEach(SseEmitter::complete));
        emitters.clear();
    }

    SseEmitter open(UUID person) {
        SseEmitter emitter = new SseEmitter(properties.pairing().streamTimeout().toMillis());
        Runnable remove = () -> remove(person, emitter);
        emitter.onCompletion(remove);
        emitter.onTimeout(() -> {
            remove.run();
            emitter.complete();
        });
        emitter.onError(error -> remove.run());
        emitters.computeIfAbsent(person, ignored -> ConcurrentHashMap.newKeySet()).add(emitter);
        send(person, emitter, SseEmitter.event().comment("open"));
        return emitter;
    }

    /** Wie viele Ströme die Person offen hat. */
    int count(UUID person) {
        return emitters.getOrDefault(person, Set.of()).size();
    }

    /** Innerhalb einer Transaktion (Widerruf, Kontolöschung) erst nach dem Commit, sonst sofort. */
    @TransactionalEventListener(fallbackExecution = true)
    void on(RivalPairingNotice notice) {
        Map<String, Object> data = new LinkedHashMap<>();
        data.put("pairingId", notice.pairingId());
        if (notice.name() != null) {
            data.put("name", notice.name());
        }
        if (notice.confirmDeadline() != null) {
            data.put("confirmDeadline", notice.confirmDeadline().toString());
        }
        String payload = json.writeValueAsString(data);
        for (SseEmitter emitter : emitters.getOrDefault(notice.recipient(), Set.of())) {
            send(notice.recipient(), emitter, SseEmitter.event().name(notice.type()).data(payload));
        }
    }

    private void heartbeat() {
        emitters.forEach((person, set) -> set.forEach(emitter -> send(person, emitter, SseEmitter.event().comment("heartbeat"))));
    }

    private void send(UUID person, SseEmitter emitter, SseEmitter.SseEventBuilder event) {
        try {
            synchronized (emitter) {
                emitter.send(event);
            }
        } catch (IOException | IllegalStateException e) {
            // Client getrennt
            remove(person, emitter);
        }
    }

    private void remove(UUID person, SseEmitter emitter) {
        emitters.computeIfPresent(person, (key, set) -> {
            set.remove(emitter);
            return set.isEmpty() ? null : set;
        });
    }
}
