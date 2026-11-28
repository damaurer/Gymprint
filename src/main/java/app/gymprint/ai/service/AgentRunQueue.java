package app.gymprint.ai.service;

import jakarta.annotation.PreDestroy;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.PriorityQueue;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import java.util.function.Consumer;
import java.util.function.IntSupplier;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

/**
 * Executor der Agentenläufe (#98, docs/02 §3.7.1, TNFA-03): eigener Pool auf virtuellen Threads, höchstens so viele
 * gleichzeitige Läufe wie die aktive Konfiguration erlaubt ({@code concurrency}, abgestimmt auf die Ratenlimits des
 * Anbieters), dahinter eine Prioritätswarteschlange (Chat vor Hintergrundaufgaben, sonst in Eingangsreihenfolge).
 * Wartende erfahren ihre Position über {@code queued}. Anfrage-Threads warten nie auf einen Lauf.
 *
 * <p>Läufe leben nur im Speicher dieser Instanz (im MVP genügt eine, docs/02 §3.7.1); mehrere Instanzen verteilen die
 * Ereignisse später über PostgreSQL {@code LISTEN/NOTIFY}.
 */
@Component
class AgentRunQueue {

    private static final Logger LOG = LoggerFactory.getLogger(AgentRunQueue.class);

    private final Map<UUID, RunChannel> live = new ConcurrentHashMap<>();
    private final PriorityQueue<Queued> waiting = new PriorityQueue<>(Comparator.comparingInt(Queued::priority).thenComparingLong(Queued::order));
    private final AtomicLong order = new AtomicLong();
    private final ExecutorService workers = Executors.newThreadPerTaskExecutor(Thread.ofVirtual().name("gp-agent-run-", 0).factory());
    private final ScheduledExecutorService heartbeats = Executors.newSingleThreadScheduledExecutor(Thread.ofPlatform().name("gp-agent-run-heartbeat").daemon().factory());
    private int running;
    private volatile Consumer<RunChannel> runner;
    private volatile IntSupplier limit = () -> 1;

    AgentRunQueue(AgentRunProperties properties) {
        long every = Math.max(1, properties.heartbeat().toMillis());
        heartbeats.scheduleAtFixedRate(() -> live.values().forEach(RunChannel::heartbeat), every, every, TimeUnit.MILLISECONDS);
    }

    /** Wer einen Lauf ausführt und wie viele gleichzeitig laufen dürfen (setzt {@link AgentRunService}). */
    void configure(Consumer<RunChannel> runner, IntSupplier limit) {
        this.runner = runner;
        this.limit = limit;
    }

    /** Eintrag der Warteschlange: ein Agentenlauf ({@link RunChannel}) oder eine Hintergrundaufgabe. */
    interface Queued {
        int priority();

        long order();
    }

    /**
     * Hintergrundaufgabe ohne Konversation (#107, Programmvorschlag): teilt Plätze und Warteschlange mit den Läufen, mit
     * niedrigerer Priorität, damit der Chat Vorrang hat (docs/02 §3.7.9).
     */
    record BackgroundJob(UUID ownerId, int priority, long order, Runnable task) implements Queued {}

    /** Reiht eine Hintergrundaufgabe ein. */
    void submit(UUID ownerId, int priority, Runnable task) {
        BackgroundJob job = new BackgroundJob(ownerId, priority, order.incrementAndGet(), task);
        synchronized (this) {
            waiting.add(job);
        }
        drain();
    }

    /** Reiht einen Lauf ein; er ist sofort für Verbindungen sichtbar. */
    RunChannel enqueue(UUID ownerId, UUID runId, UUID conversationId, UUID messageId, int priority) {
        RunChannel channel = new RunChannel(ownerId, runId, conversationId, messageId, priority, order.incrementAndGet());
        live.put(runId, channel);
        synchronized (this) {
            waiting.add(channel);
        }
        drain();
        return channel;
    }

    /** Nimmt einen wartenden Lauf heraus (Abbruch); {@code false}, wenn er schon läuft oder fertig ist. */
    boolean removeWaiting(UUID runId) {
        boolean removed;
        synchronized (this) {
            removed = waiting.removeIf(entry -> entry instanceof RunChannel channel && channel.runId().equals(runId));
        }
        if (removed) {
            publishPositions();
        }
        return removed;
    }

    Optional<RunChannel> live(UUID runId) {
        return Optional.ofNullable(live.get(runId));
    }

    /** Lauf ist beendet: aus dem Speicher (spätere Verbindungen lesen die Datenbank). */
    void forget(UUID runId) {
        live.remove(runId);
    }

    /** Position in der Warteschlange ab 1; {@code null}, wenn der Lauf nicht wartet. */
    synchronized Integer position(UUID runId) {
        List<Queued> sorted = sortedWaiting();
        for (int i = 0; i < sorted.size(); i++) {
            if (sorted.get(i) instanceof RunChannel channel && channel.runId().equals(runId)) {
                return i + 1;
            }
        }
        return null;
    }

    synchronized int waitingCount() {
        return waiting.size();
    }

    synchronized int runningCount() {
        return running;
    }

    /** Startet wartende Läufe, solange Plätze frei sind. */
    void drain() {
        int max;
        try {
            max = Math.max(1, limit.getAsInt());
        } catch (RuntimeException e) {
            LOG.warn("Parallelität der Agentenläufe nicht lesbar, nutze 1 ({})", e.getClass().getSimpleName());
            max = 1;
        }
        List<Queued> start = new ArrayList<>();
        synchronized (this) {
            while (running < max && !waiting.isEmpty()) {
                start.add(waiting.poll());
                running++;
            }
        }
        for (Queued entry : start) {
            workers.submit(() -> run(entry));
        }
        publishPositions();
    }

    private void run(Queued entry) {
        try {
            if (entry instanceof RunChannel channel) {
                Consumer<RunChannel> current = runner;
                if (current != null) {
                    current.accept(channel);
                }
            } else if (entry instanceof BackgroundJob job) {
                job.task().run();
            }
        } catch (RuntimeException | Error e) {
            LOG.error("Agentenlauf {} unerwartet beendet ({})", entry instanceof RunChannel channel ? channel.runId() : "background", e.getClass().getSimpleName());
        } finally {
            synchronized (this) {
                running--;
            }
            drain();
        }
    }

    private void publishPositions() {
        List<Queued> sorted;
        synchronized (this) {
            sorted = sortedWaiting();
        }
        for (int i = 0; i < sorted.size(); i++) {
            if (sorted.get(i) instanceof RunChannel channel) {
                channel.emit(RunEvent.QUEUED, Map.of("position", i + 1), false);
            }
        }
    }

    private List<Queued> sortedWaiting() {
        List<Queued> sorted = new ArrayList<>(waiting);
        sorted.sort(waiting.comparator());
        return sorted;
    }

    @PreDestroy
    void shutdown() {
        heartbeats.shutdownNow();
        live.values().forEach(RunChannel::cancel);
        workers.shutdown();
    }
}
