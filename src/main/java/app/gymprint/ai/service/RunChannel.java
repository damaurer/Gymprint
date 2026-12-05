package app.gymprint.ai.service;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CopyOnWriteArrayList;
import reactor.core.publisher.Sinks;

/**
 * Zustand eines laufenden oder wartenden Laufs im Speicher (#98): bisheriger Antworttext, alle Ereignisse mit
 * fortlaufender ID und die verbundenen Clients. Ein Lauf hängt nie an einer Verbindung; Verbindungen kommen und gehen.
 * Wer sich verbindet, erhält atomar zuerst den Stand (Ereignisse nach {@code Last-Event-ID} oder einen
 * {@code snapshot}) und danach jedes weitere Ereignis.
 */
final class RunChannel implements AgentRunQueue.Queued {

    private final UUID ownerId;
    private final UUID runId;
    private final UUID conversationId;
    private final UUID messageId;
    private final int priority;
    private final long order;
    private final StringBuilder content = new StringBuilder();
    private final List<RunEvent> events = new ArrayList<>();
    private final List<RunSubscriber> subscribers = new CopyOnWriteArrayList<>();
    private final Sinks.Empty<Void> stop = Sinks.empty();
    private long seq;
    private String phase = "queued";
    private boolean closed;
    private volatile boolean cancelled;

    RunChannel(UUID ownerId, UUID runId, UUID conversationId, UUID messageId, int priority, long order) {
        this.ownerId = ownerId;
        this.runId = runId;
        this.conversationId = conversationId;
        this.messageId = messageId;
        this.priority = priority;
        this.order = order;
    }

    UUID ownerId() {
        return ownerId;
    }

    UUID runId() {
        return runId;
    }

    UUID conversationId() {
        return conversationId;
    }

    UUID messageId() {
        return messageId;
    }

    @Override
    public int priority() {
        return priority;
    }

    @Override
    public long order() {
        return order;
    }

    /** Hängt Antworttext an und meldet ihn als {@code token}. */
    synchronized void appendToken(String text) {
        if (text == null || text.isEmpty() || closed) {
            return;
        }
        content.append(text);
        emit(RunEvent.TOKEN, Map.of("text", text), false);
    }

    synchronized String content() {
        return content.toString();
    }

    synchronized void started() {
        phase = "running";
        emit(RunEvent.STARTED, Map.of(), false);
    }

    /** Neues Ereignis an alle Verbindungen; nach einem abschließenden Ereignis werden sie beendet. */
    synchronized void emit(String type, Map<String, Object> data, boolean adminOnly) {
        if (closed) {
            return;
        }
        RunEvent event = new RunEvent(++seq, type, data, adminOnly);
        if (!RunEvent.QUEUED.equals(type)) {
            // Warteplätze sind überholt, sobald ein neuer kommt; sie gehören nicht in die Wiederholung
            events.add(event);
        }
        for (RunSubscriber subscriber : subscribers) {
            if (!deliver(subscriber, event)) {
                subscribers.remove(subscriber);
            }
        }
        if (event.terminal()) {
            closed = true;
            subscribers.forEach(RunSubscriber::complete);
            subscribers.clear();
        }
    }

    /**
     * Verbindet einen Client: Mit bekannter {@code lastEventId} kommen die verpassten Ereignisse, sonst ein
     * {@code snapshot} mit dem bisherigen Text. Liefert {@code false}, wenn der Lauf schon beendet ist (dann gilt der
     * Stand aus der Datenbank).
     */
    synchronized boolean subscribe(RunSubscriber subscriber, Long lastEventId, Integer queuePosition) {
        if (closed) {
            return false;
        }
        // Alle Ereignisse außer Warteplätzen bleiben bis zum Ende im Speicher: danach fehlt nichts
        boolean replay = lastEventId != null && lastEventId >= 0 && lastEventId <= seq;
        if (replay) {
            for (RunEvent event : events) {
                if (event.id() > lastEventId && !deliver(subscriber, event)) {
                    return true;
                }
            }
        } else {
            Map<String, Object> snapshot = new LinkedHashMap<>();
            snapshot.put("content", content.toString());
            snapshot.put("status", phase);
            if (!deliver(subscriber, new RunEvent(seq, RunEvent.SNAPSHOT, snapshot, false))) {
                return true;
            }
        }
        if (queuePosition != null && "queued".equals(phase)) {
            deliver(subscriber, new RunEvent(seq, RunEvent.QUEUED, Map.of("position", queuePosition), false));
        }
        subscribers.add(subscriber);
        return true;
    }

    void unsubscribe(RunSubscriber subscriber) {
        subscribers.remove(subscriber);
    }

    /** Mindestens eine Verbindung, die noch besteht (getrennte ohne Abmeldung zählen nicht). */
    boolean hasSubscribers() {
        subscribers.removeIf(subscriber -> !subscriber.connected());
        return !subscribers.isEmpty();
    }

    void heartbeat() {
        for (RunSubscriber subscriber : subscribers) {
            if (!subscriber.heartbeat()) {
                subscribers.remove(subscriber);
            }
        }
    }

    /** Abbruch durch die Person: beendet den Strom des Modells. */
    void cancel() {
        cancelled = true;
        stop.tryEmitEmpty();
    }

    boolean cancelled() {
        return cancelled;
    }

    /** Signal, das den Modellstrom beendet (Abbruch). */
    reactor.core.publisher.Mono<Void> stopSignal() {
        return stop.asMono();
    }

    private static boolean deliver(RunSubscriber subscriber, RunEvent event) {
        if (event.adminOnly() && !subscriber.admin()) {
            return true;
        }
        try {
            return subscriber.offer(event);
        } catch (RuntimeException e) {
            return false;
        }
    }
}
