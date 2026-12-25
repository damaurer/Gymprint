package app.gymprint.ai.service;

import app.gymprint.account.service.UserProfileService;
import app.gymprint.ai.domain.AgentRun;
import app.gymprint.ai.domain.AgentRunStatus;
import app.gymprint.ai.domain.AiModelConfig;
import app.gymprint.ai.domain.AiPurpose;
import app.gymprint.ai.domain.AiTask;
import app.gymprint.ai.domain.ChatMessage;
import app.gymprint.ai.domain.ChatMessageStatus;
import app.gymprint.ai.domain.ChatRole;
import app.gymprint.ai.domain.Conversation;
import app.gymprint.ai.repository.AgentRunRepository;
import app.gymprint.ai.repository.AgentRunStore;
import app.gymprint.ai.repository.AiModelConfigRepository;
import app.gymprint.ai.repository.AiUsageStore;
import app.gymprint.ai.repository.ChatMessageRepository;
import app.gymprint.ai.repository.ConversationRepository;
import app.gymprint.ai.repository.OnboardingConversationRepository;
import app.gymprint.notification.service.PushDispatcher;
import app.gymprint.notification.service.PushMessage;
import app.gymprint.notification.service.PushOccasion;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.web.rest.errors.NotFoundException;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.EnumSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.Consumer;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.MessageSource;
import org.springframework.context.event.EventListener;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.data.domain.PageRequest;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
import tools.jackson.databind.json.JsonMapper;

/**
 * Agentenläufe des KI-Trainers (#98, docs/02 §3.7.1, FA-AI-08 bis FA-AI-10, FA-AI-16, TNFA-03).
 *
 * <ol>
 *   <li>{@link #send}: Prüfung über {@link AiAccessGuard} (ist der Trainer aus, entsteht nichts), höchstens ein aktiver
 *       Lauf je Person (409), Tageskontingent ({@link AiUsageStore}, 429 mit Freigabezeitpunkt); dann Benutzernachricht,
 *       leere Assistentennachricht und Lauf „wartend“ in einer Transaktion, danach in die {@link AgentRunQueue}.
 *   <li>{@link #execute}: Modellaufruf als Strom über {@link AiGateway} (Anonymisierung und Ausfallschutz inklusive),
 *       Antwort als {@code token}-Ereignisse, gebündelt alle {@code flushInterval} in die Datenbank; Zeitlimit ab dem
 *       Start, Abbruch durch die Person. Werkzeuge, Iterationen und Kontextbudget regelt {@link AgentLoop} (#99).
 *   <li>Abschluss: Status, Kennzahlen und Endstand der Nachricht über die Änderungsfolge; ist niemand verbunden, Push
 *       „Antwort ist fertig“ ({@link PushOccasion#COACH_ANSWER}, Schalter in den Einstellungen).
 * </ol>
 *
 * Ein Lauf hängt nie an einer Verbindung. Ein Anbieterausfall beendet Läufe schnell mit Fehler; Anfrage-Threads warten
 * nie auf das Modell. Protokolliert werden nur IDs und Gründe, nie Inhalte (TNFA-05).
 */
@Service
public class AgentRunService {

    private static final Logger LOG = LoggerFactory.getLogger(AgentRunService.class);
    private static final Set<AgentRunStatus> ACTIVE = EnumSet.of(AgentRunStatus.QUEUED, AgentRunStatus.RUNNING);

    /** Gründe für {@code error_key} außerhalb von {@link AiUnavailableException.Reason}. */
    static final String TIMEOUT = "timeout";

    static final String PROVIDER_ERROR = "provider_error";
    static final String INTERRUPTED = "interrupted";
    static final String CANCELLED = "cancelled";

    private final AiAccessGuard guard;
    private final AiGateway gateway;
    private final AgentLoop loop;
    private final AgentRunQueue queue;
    private final AgentRunMetrics metrics;
    private final AgentRunProperties properties;
    private final ConversationRepository conversations;
    private final ChatMessageRepository messages;
    private final AgentRunRepository runs;
    private final AgentRunStore runStore;
    private final AiUsageStore usage;
    private final AiModelConfigRepository configs;
    private final OnboardingConversationRepository onboardings;
    private final OnboardingRunner onboarding;
    private final UserProfileService profiles;
    private final SyncChangeRecorder changes;
    private final PushDispatcher push;
    private final MessageSource texts;
    private final JsonMapper json;
    private final Clock clock;
    private final TransactionTemplate tx;
    private final TransactionTemplate readOnly;

    AgentRunService(
        AiAccessGuard guard,
        AiGateway gateway,
        AgentLoop loop,
        AgentRunQueue queue,
        AgentRunMetrics metrics,
        AgentRunProperties properties,
        ConversationRepository conversations,
        ChatMessageRepository messages,
        AgentRunRepository runs,
        AgentRunStore runStore,
        AiUsageStore usage,
        AiModelConfigRepository configs,
        OnboardingConversationRepository onboardings,
        OnboardingRunner onboarding,
        UserProfileService profiles,
        SyncChangeRecorder changes,
        PushDispatcher push,
        MessageSource texts,
        JsonMapper json,
        Clock clock,
        PlatformTransactionManager transactions
    ) {
        this.guard = guard;
        this.gateway = gateway;
        this.loop = loop;
        this.queue = queue;
        this.metrics = metrics;
        this.properties = properties;
        this.conversations = conversations;
        this.messages = messages;
        this.runs = runs;
        this.runStore = runStore;
        this.usage = usage;
        this.configs = configs;
        this.onboardings = onboardings;
        this.onboarding = onboarding;
        this.profiles = profiles;
        this.changes = changes;
        this.push = push;
        this.texts = texts;
        this.json = json;
        this.clock = clock;
        this.tx = new TransactionTemplate(transactions);
        this.readOnly = new TransactionTemplate(transactions);
        this.readOnly.setReadOnly(true);
        queue.configure(this::execute, this::concurrency);
    }

    /** IDs nach dem Absenden (docs/02 §3.7.1 Schritt 1). */
    public record StartedRun(UUID conversationId, UUID userMessageId, UUID assistantMessageId, UUID runId) {}

    /**
     * Neue Nachricht der Person in der Konversation {@code conversationId}; gibt es sie noch nicht, entsteht sie (die ID
     * darf der Client wählen). Eine fremde Konversation ergibt 404.
     *
     * @throws AiUnavailableException Trainer für die Person oder global aus, nicht eingerichtet (503, nichts angelegt)
     * @throws CoachBusyException ein Lauf der Person ist noch aktiv (409)
     * @throws CoachQuotaExceededException Tageskontingent aufgebraucht (429)
     */
    public StartedRun send(UUID ownerId, UUID conversationId, String text) {
        return send(ownerId, conversationId, text, false);
    }

    /**
     * Wie {@link #send(UUID, UUID, String)}; {@code admin}: die Person hat ROLE_ADMIN (aus dem Sicherheitskontext). Nur
     * dann und nur, wenn die aktive Konfiguration Debug erlaubt, schreibt der Lauf Debug-Daten (#103, FA-AI-17).
     */
    public StartedRun send(UUID ownerId, UUID conversationId, String text, boolean admin) {
        return start(ownerId, conversationId, text, admin, AiTask.CHAT, started -> {});
    }

    /**
     * Antwort im Erstgespräch (#111): wie {@link #send}, aber als Lauf {@link AiTask#ONBOARDING} in der Konversation
     * des Gesprächs (die es schon gibt) und ausgeführt von {@link OnboardingRunner}. {@code inTransaction} läuft in der
     * Transaktion, die Nachricht und Lauf anlegt (Feldstand vormerken).
     */
    StartedRun sendOnboarding(UUID ownerId, UUID conversationId, String text, boolean admin, Consumer<StartedRun> inTransaction) {
        return start(ownerId, conversationId, text, admin, AiTask.ONBOARDING, inTransaction);
    }

    private StartedRun start(UUID ownerId, UUID conversationId, String text, boolean admin, AiTask task, Consumer<StartedRun> inTransaction) {
        AiModelConfig config;
        try {
            config = guard.check(ownerId, AiPurpose.CHAT);
        } catch (AiUnavailableException e) {
            metrics.rejected("unavailable");
            throw e;
        }
        Instant now = clock.instant();
        ZoneId zone = zone(ownerId);
        LocalDate today = LocalDate.ofInstant(now, zone);
        StartedRun started;
        try {
            started = tx.execute(status -> {
                Optional<AgentRun> active = runs.findFirstByOwnerIdAndStatusIn(ownerId, ACTIVE);
                if (active.isPresent()) {
                    throw new CoachBusyException(active.get().getId());
                }
                if (!usage.reserve(ownerId, today, config.getDailyQuota(), now)) {
                    Instant reset = today.plusDays(1).atStartOfDay(zone).toInstant();
                    throw new CoachQuotaExceededException(reset, Duration.between(now, reset).toSeconds());
                }
                Conversation conversation = conversations.findByIdAndOwnerId(conversationId, ownerId).orElse(null);
                boolean created = conversation == null;
                // Das Erstgespräch hat eigene Endpunkte (#111); der Chat schreibt nicht hinein und umgekehrt
                boolean onboardingConversation = conversation != null && onboardings.existsByOwnerIdAndConversationId(ownerId, conversationId);
                if ((task == AiTask.ONBOARDING) != onboardingConversation) {
                    throw new NotFoundException();
                }
                if (created) {
                    if (conversations.existsById(conversationId)) {
                        throw new NotFoundException();
                    }
                    conversation = new Conversation(conversationId, ownerId, now);
                }
                conversation.touch(now);
                conversation = conversations.saveAndFlush(conversation);
                ChatMessage user = new ChatMessage(UUID.randomUUID(), ownerId, conversationId, ChatRole.USER, now);
                user.changeContent(text);
                // Eine Millisekunde später, damit die Reihenfolge im Verlauf eindeutig ist
                ChatMessage answer = new ChatMessage(UUID.randomUUID(), ownerId, conversationId, ChatRole.ASSISTANT, now.plusMillis(1));
                UUID runId = UUID.randomUUID();
                answer.assignRun(runId);
                user = messages.saveAndFlush(user);
                answer = messages.saveAndFlush(answer);
                AgentRun run = new AgentRun(runId, ownerId, conversationId, answer.getId(), task, AgentRun.PRIORITY_CHAT, now);
                if (admin && config.isDebugAllowed()) {
                    run.enableDebug();
                }
                runs.saveAndFlush(run);
                changes.record(ownerId, ConversationSyncHandler.ENTITY, conversationId, created ? SyncChangeKind.CREATED : SyncChangeKind.UPDATED, conversation.getVersion());
                changes.record(ownerId, ChatMessageSyncHandler.ENTITY, user.getId(), SyncChangeKind.CREATED, user.getVersion());
                changes.record(ownerId, ChatMessageSyncHandler.ENTITY, answer.getId(), SyncChangeKind.CREATED, answer.getVersion());
                StartedRun result = new StartedRun(conversationId, user.getId(), answer.getId(), runId);
                inTransaction.accept(result);
                return result;
            });
        } catch (CoachBusyException e) {
            metrics.rejected("busy");
            throw e;
        } catch (CoachQuotaExceededException e) {
            metrics.rejected("quota");
            throw e;
        } catch (DataIntegrityViolationException e) {
            // Zwei Anfragen gleichzeitig: der eindeutige Index ux_agent_run_owner_id_active entscheidet
            metrics.rejected("busy");
            throw new CoachBusyException(null);
        }
        queue.enqueue(ownerId, started.runId(), started.conversationId(), started.assistantMessageId(), AgentRun.PRIORITY_CHAT);
        return started;
    }

    /** Bricht einen eigenen Lauf ab; ein beendeter bleibt, wie er ist. Fremde Läufe ergeben 404. */
    public void cancel(UUID ownerId, UUID runId) {
        AgentRun run = readOnly.execute(status -> runs.requireOwned(runId, ownerId));
        if (!run.isActive()) {
            return;
        }
        Optional<RunChannel> channel = queue.live(runId);
        if (queue.removeWaiting(runId) || channel.isEmpty()) {
            // Noch nicht gestartet: es ging nichts an den Anbieter
            Outcome outcome = new Outcome(AgentRunStatus.CANCELLED, null, null, 0, 0, 0, null, true);
            finish(ownerId, runId, channel.orElse(null), outcome);
            return;
        }
        channel.get().cancel();
    }

    /**
     * Verbindet einen Client mit dem Ereignisstrom eines eigenen Laufs (fremde: 404). Läuft er noch, kommt zuerst der
     * Stand (verpasste Ereignisse nach {@code lastEventId} oder ein {@code snapshot}), dann der weitere Strom; ist er
     * beendet, der gespeicherte Stand und das abschließende Ereignis.
     */
    public void subscribe(UUID ownerId, UUID runId, RunSubscriber subscriber, Long lastEventId) {
        readOnly.execute(status -> runs.requireOwned(runId, ownerId));
        Optional<RunChannel> channel = queue.live(runId);
        if (channel.isPresent() && channel.get().subscribe(subscriber, lastEventId, queue.position(runId))) {
            return;
        }
        readOnly.executeWithoutResult(status -> {
            AgentRun run = runs.requireOwned(runId, ownerId);
            String content = messages.findByIdAndOwnerId(run.getMessageId(), ownerId).map(ChatMessage::getContent).orElse("");
            Map<String, Object> snapshot = new LinkedHashMap<>();
            snapshot.put("content", content);
            snapshot.put("status", run.getStatus().wire());
            subscriber.offer(new RunEvent(1, RunEvent.SNAPSHOT, snapshot, false));
            terminal(run.getStatus(), run.getErrorKey()).ifPresent(event -> subscriber.offer(new RunEvent(2, event.type(), event.data(), false)));
        });
        subscriber.complete();
    }

    /** Verbindung beendet (Client getrennt). */
    public void unsubscribe(UUID runId, RunSubscriber subscriber) {
        queue.live(runId).ifPresent(channel -> channel.unsubscribe(subscriber));
    }

    // --- Ausführung -------------------------------------------------------------------------------------------------

    /** Ergebnis eines Laufs. {@code nothingSent}: beim Anbieter ist nichts verbraucht, das Kontingent zählt nicht. */
    record Outcome(AgentRunStatus status, String errorKey, Integer firstTokenMs, int iterations, long promptTokens, long completionTokens, String debug, boolean nothingSent) {}

    /** Führt einen Lauf aus (Worker der {@link AgentRunQueue}). */
    void execute(RunChannel channel) {
        Instant start = clock.instant();
        AtomicReference<AgentRun> gone = new AtomicReference<>();
        AgentRun run = tx.execute(status -> {
            AgentRun current = runs.findByIdAndOwnerId(channel.runId(), channel.ownerId()).orElse(null);
            if (current == null || current.getStatus() != AgentRunStatus.QUEUED) {
                gone.set(current);
                return null;
            }
            current.start(start);
            return runs.saveAndFlush(current);
        });
        if (run == null) {
            // Schon beendet (z. B. abgebrochen, bevor er eingereiht war) oder gelöscht: wer schon verbunden ist, erfährt
            // den Endstand, statt bis zum Zeitlimit der Verbindung zu warten
            AgentRun ended = gone.get();
            RunEvent last = ended == null
                ? new RunEvent(0, RunEvent.DONE, Map.of("status", "cancelled"), false)
                : terminal(ended.getStatus(), ended.getErrorKey()).orElse(new RunEvent(0, RunEvent.ERROR, Map.of("reason", INTERRUPTED), false));
            channel.emit(last.type(), last.data(), false);
            queue.forget(channel.runId());
            return;
        }
        metrics.queueWait(Duration.between(run.getQueuedAt(), start));
        channel.started();
        Outcome outcome;
        try {
            outcome = stream(channel, run.getQueuedAt(), start, run.isDebugEnabled(), run.getTask());
        } catch (RuntimeException e) {
            LOG.warn("Agentenlauf {} fehlgeschlagen ({})", channel.runId(), e.getClass().getSimpleName());
            outcome = new Outcome(AgentRunStatus.ERROR, PROVIDER_ERROR, null, 1, 0, 0, null, false);
        }
        finish(channel.ownerId(), channel.runId(), channel, outcome);
    }

    private Outcome stream(RunChannel channel, Instant queuedAt, Instant start, boolean debugRequested, AiTask task) {
        if (channel.cancelled()) {
            return new Outcome(AgentRunStatus.CANCELLED, null, null, 0, 0, 0, null, true);
        }
        long flushNanos = properties.flushInterval().toNanos();
        long[] lastFlush = { System.nanoTime() };
        String[] flushed = { "" };
        Integer[] firstTokenMs = { null };
        AgentLoop.Result result = null;
        // Auch ein gescheiterter Lauf behält seine Debug-Daten (#103): gerade dann braucht sie der Administrator
        String[] debugHolder = { null };
        Consumer<String> tokens = text -> {
            if (text.isEmpty()) {
                return;
            }
            if (firstTokenMs[0] == null) {
                firstTokenMs[0] = firstToken(queuedAt, start);
            }
            channel.appendToken(text);
            if (System.nanoTime() - lastFlush[0] >= flushNanos) {
                String content = channel.content();
                if (!content.equals(flushed[0])) {
                    saveDraft(channel, content);
                    flushed[0] = content;
                }
                lastFlush[0] = System.nanoTime();
            }
        };
        try (AiGateway.Client client = gateway.client(channel.ownerId(), task == AiTask.ONBOARDING ? AiTask.ONBOARDING : AiTask.CHAT, debugRequested)) {
            if (task == AiTask.ONBOARDING) {
                // Erstgespräch (#111): fester Ablauf statt Agentenschleife, ohne Werkzeuge und ohne Debug-Spur
                OnboardingRunner.Outcome turn = onboarding.run(channel, client, tokens);
                AgentRunStatus status = channel.cancelled() ? AgentRunStatus.CANCELLED : AgentRunStatus.DONE;
                return new Outcome(status, null, firstTokenMs[0], turn.calls(), turn.promptTokens(), turn.completionTokens(), null, false);
            }
            List<Message> history = readOnly.execute(status -> history(channel));
            Instant deadline = start.plus(properties.timeout());
            String debug;
            try {
                result = loop.run(channel, client, history, deadline, clock, tokens::accept);
            } finally {
                debug = client.debugAllowed() ? debug(client, result) : null;
                debugHolder[0] = debug;
            }
            return switch (result.stop()) {
                case CANCELLED -> new Outcome(AgentRunStatus.CANCELLED, null, firstTokenMs[0], result.iterations(), result.promptTokens(), result.completionTokens(), debug, false);
                case TIMEOUT -> new Outcome(AgentRunStatus.ERROR, TIMEOUT, firstTokenMs[0], result.iterations(), result.promptTokens(), result.completionTokens(), debug, false);
                case DONE -> new Outcome(AgentRunStatus.DONE, null, firstTokenMs[0], result.iterations(), result.promptTokens(), result.completionTokens(), debug, false);
            };
        } catch (RuntimeException e) {
            AiUnavailableException unavailable = unavailable(e);
            int iterations = result == null ? 1 : result.iterations();
            boolean nothingSent = unavailable != null && channel.content().isEmpty();
            if (channel.cancelled()) {
                return new Outcome(AgentRunStatus.CANCELLED, null, firstTokenMs[0], iterations, 0, 0, debugHolder[0], nothingSent);
            }
            if (unavailable != null) {
                // Prüfung, Ausfallschutz oder Anonymisierung haben abgelehnt; ging im Lauf noch nichts hinaus, zählt er nicht
                return new Outcome(AgentRunStatus.ERROR, unavailable.reason().wire(), firstTokenMs[0], nothingSent ? 0 : iterations, 0, 0, debugHolder[0], nothingSent);
            }
            // Mit Status (nie mit dem Antworttext), damit sich eine Ablehnung von einem Ausfall unterscheiden lässt
            LOG.warn("Agentenlauf {}: Anbieter fehlgeschlagen ({}, Status {})", channel.runId(), e.getClass().getSimpleName(), AiHttpErrors.rejectedStatus(e));
            return new Outcome(AgentRunStatus.ERROR, PROVIDER_ERROR, firstTokenMs[0], iterations, 0, 0, debugHolder[0], false);
        }
    }

    /**
     * Debug-Daten des Laufs (#103, nur Administrator und Freigabe): Prompt-Version, Modus, Abbruchgrund, Summen und die
     * Spur der Schleife je Iteration (anonymisierte Anfrage, rohe Ausgabe, Aufrufe, gekürzte Ergebnisse, Tokens, Dauer).
     * Alles ist durch {@code AiRun#scrub} gegangen; Originale und die Zuordnung der Platzhalter stehen nie darin.
     */
    private String debug(AiGateway.Client client, AgentLoop.Result result) {
        Map<String, Object> debug = new LinkedHashMap<>();
        debug.put("format", DEBUG_FORMAT);
        debug.put("promptVersion", CoachPrompt.VERSION);
        if (result != null) {
            debug.put("toolMode", result.mode().name().toLowerCase(java.util.Locale.ROOT));
            debug.put("stop", result.stop().name().toLowerCase(java.util.Locale.ROOT));
            debug.put("ending", result.ending());
            debug.put("iterations", result.iterations());
            debug.put("promptTokens", result.promptTokens());
            debug.put("completionTokens", result.completionTokens());
            debug.put("trace", result.trace());
        } else {
            // Der Lauf ist vor dem Ende der Schleife gescheitert: wenigstens die gesendeten Fassungen
            debug.put("trace", AgentLoop.requests(client.run()));
        }
        return json.writeValueAsString(debug);
    }

    /** Fassung der Debug-Daten (Client liest {@code format}). */
    static final int DEBUG_FORMAT = 2;

    /**
     * Debug-Daten der Antwort {@code messageId} (#103): nur für die Person, die den Lauf gestartet hat, nur mit
     * ROLE_ADMIN und nur, solange die aktive Konfiguration Debug erlaubt; sonst 404 wie bei fremden Daten.
     */
    public String debug(UUID ownerId, UUID messageId, boolean admin) {
        if (!admin || !debugAvailable()) {
            throw new NotFoundException();
        }
        return readOnly.execute(status ->
            runs.findFirstByOwnerIdAndMessageId(ownerId, messageId).map(AgentRun::getDebug).filter(debug -> !debug.isBlank()).orElseThrow(NotFoundException::new)
        );
    }

    /** Erlaubt die aktive Chat-Konfiguration Debug (#103)? Ob die Person Administrator ist, prüft der Aufrufer. */
    public boolean debugAvailable() {
        return Boolean.TRUE.equals(readOnly.execute(status -> configs.findByPurposeAndActiveTrue(AiPurpose.CHAT).map(AiModelConfig::isDebugAllowed).orElse(false)));
    }

    private int firstToken(Instant queuedAt, Instant start) {
        Duration since = Duration.between(queuedAt, clock.instant());
        metrics.firstToken(since, Duration.between(queuedAt, start));
        return (int) Math.min(Integer.MAX_VALUE, Math.max(0, since.toMillis()));
    }

    private static AiUnavailableException unavailable(Throwable error) {
        for (Throwable cause = error; cause != null; cause = cause.getCause()) {
            if (cause instanceof AiUnavailableException unavailable) {
                return unavailable;
            }
            if (cause.getCause() == cause) {
                break;
            }
        }
        return null;
    }

    /** Frühere Nachrichten der Konversation bis zur neuen Benutzernachricht, älteste zuerst. */
    private List<Message> history(RunChannel channel) {
        List<ChatMessage> recent = messages.findByOwnerIdAndConversationIdOrderBySentAtDescIdDesc(
            channel.ownerId(),
            channel.conversationId(),
            PageRequest.of(0, Math.max(1, properties.historyMessages()) + 1)
        );
        List<Message> history = new ArrayList<>();
        for (ChatMessage message : recent.reversed()) {
            if (message.getId().equals(channel.messageId()) || message.getContent().isBlank()) {
                continue;
            }
            if (message.getRole() == ChatRole.USER) {
                history.add(new UserMessage(message.getContent()));
            } else if (message.getStatus() == ChatMessageStatus.DONE) {
                history.add(new AssistantMessage(message.getContent()));
            }
        }
        while (history.size() > properties.historyMessages()) {
            history.removeFirst();
        }
        return history;
    }

    private void saveDraft(RunChannel channel, String content) {
        try {
            tx.executeWithoutResult(status -> messages.saveDraft(channel.ownerId(), channel.messageId(), content));
        } catch (RuntimeException e) {
            // Der Lauf geht weiter; der Endstand wird am Schluss geschrieben
            LOG.warn("Zwischenstand von Lauf {} nicht gespeichert ({})", channel.runId(), e.getClass().getSimpleName());
        }
    }

    private void finish(UUID ownerId, UUID runId, RunChannel channel, Outcome outcome) {
        Instant now = clock.instant();
        String streamed = channel == null ? null : channel.content();
        AgentRun run = tx.execute(status -> {
            AgentRun current = runs.findByIdAndOwnerId(runId, ownerId).orElse(null);
            if (current == null || !current.isActive()) {
                return null;
            }
            current.finish(outcome.status(), now, outcome.errorKey(), outcome.firstTokenMs(), outcome.iterations(), outcome.promptTokens(), outcome.completionTokens(), outcome.debug());
            current = runs.saveAndFlush(current);
            ChatMessage message = messages.findByIdAndOwnerId(current.getMessageId(), ownerId).orElse(null);
            if (message != null) {
                String content = streamed == null ? message.getContent() : streamed;
                switch (outcome.status()) {
                    case DONE -> message.finish(content);
                    case CANCELLED -> {
                        if (content.isBlank()) {
                            message.fail(content, CANCELLED);
                        } else {
                            message.finish(content);
                        }
                    }
                    default -> message.fail(content, outcome.errorKey());
                }
                message = messages.saveAndFlush(message);
                changes.record(ownerId, ChatMessageSyncHandler.ENTITY, message.getId(), SyncChangeKind.UPDATED, message.getVersion());
            }
            conversations.findByIdAndOwnerId(current.getConversationId(), ownerId).ifPresent(conversation -> {
                conversation.touch(now);
                Conversation saved = conversations.saveAndFlush(conversation);
                changes.record(ownerId, ConversationSyncHandler.ENTITY, saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
            });
            LocalDate day = LocalDate.ofInstant(current.getQueuedAt(), zone(ownerId));
            if (outcome.nothingSent()) {
                usage.release(ownerId, day, now);
            } else if (outcome.promptTokens() > 0 || outcome.completionTokens() > 0) {
                usage.addTokens(ownerId, day, outcome.promptTokens(), outcome.completionTokens(), now);
            }
            return current;
        });
        if (run == null) {
            if (channel != null) {
                // Schon anderswo beendet oder gelöscht: verbundene Clients nicht hängen lassen
                terminal(outcome.status(), outcome.errorKey()).ifPresent(last -> channel.emit(last.type(), last.data(), false));
                queue.forget(runId);
            }
            return;
        }
        boolean listening = channel != null && channel.hasSubscribers();
        if (channel != null) {
            if (outcome.debug() != null) {
                // Nur der Hinweis; die Daten holt der Client bei Bedarf über GET /api/ai/messages/{id}/debug
                channel.emit(RunEvent.DEBUG, Map.of("available", true), true);
            }
            RunEvent last = terminal(outcome.status(), outcome.errorKey()).orElseThrow();
            channel.emit(last.type(), last.data(), false);
            queue.forget(runId);
        }
        Duration duration = Duration.between(run.getStartedAt() == null ? run.getQueuedAt() : run.getStartedAt(), now);
        metrics.finished(outcome.status().wire(), outcome.status() == AgentRunStatus.ERROR ? outcome.errorKey() : null, duration, outcome.iterations(), outcome.promptTokens(), outcome.completionTokens());
        if (outcome.status() == AgentRunStatus.DONE && !listening) {
            notifyFinished(ownerId, run.getConversationId());
        }
    }

    /** Push „Antwort ist fertig“, wenn kein Client mehr verbunden ist (FA-AI-09); Antippen öffnet den Chat. */
    private void notifyFinished(UUID ownerId, UUID conversationId) {
        try {
            push.send(
                ownerId,
                PushOccasion.COACH_ANSWER,
                locale -> new PushMessage(
                    texts.getMessage("coach.answer.title", null, locale),
                    texts.getMessage("coach.answer.body", null, locale),
                    "/coach?conversation=" + conversationId,
                    "gp-coach-answer",
                    List.of()
                )
            );
        } catch (RuntimeException e) {
            LOG.warn("Push nach Lauf nicht versendet ({})", e.getClass().getSimpleName());
        }
    }

    /** Abschließendes Ereignis zu einem Status; leer für aktive Läufe. */
    static Optional<RunEvent> terminal(AgentRunStatus status, String errorKey) {
        return switch (status) {
            case DONE -> Optional.of(new RunEvent(0, RunEvent.DONE, Map.of("status", "done"), false));
            case CANCELLED -> Optional.of(new RunEvent(0, RunEvent.DONE, Map.of("status", "cancelled"), false));
            case ERROR -> Optional.of(new RunEvent(0, RunEvent.ERROR, Map.of("reason", errorKey == null ? PROVIDER_ERROR : errorKey), false));
            case QUEUED, RUNNING -> Optional.empty();
        };
    }

    /** Tagesgrenze des Kontingents: Zeitzone der Person, ohne gemeldete Zeitzone UTC. */
    private ZoneId zone(UUID ownerId) {
        ZoneId zone = profiles.timeZone(ownerId);
        return zone == null ? ZoneOffset.UTC : zone;
    }

    /** Parallelität der Läufe: {@code concurrency} der aktiven Chat-Konfiguration. */
    private int concurrency() {
        return readOnly.execute(status -> configs.findByPurposeAndActiveTrue(AiPurpose.CHAT).map(AiModelConfig::getConcurrency).orElse(properties.defaultConcurrency()));
    }

    /**
     * Beim Start: Läufe, die ein Neustart unterbrochen hat, enden mit {@code interrupted}; sonst bliebe die Person für
     * immer „beschäftigt“ (im MVP eine Instanz, docs/02 §3.7.1).
     */
    @EventListener(ApplicationReadyEvent.class)
    void recoverInterrupted() {
        for (AgentRunStore.Interrupted interrupted : runStore.active()) {
            if (queue.live(interrupted.runId()).isPresent()) {
                continue;
            }
            try {
                // Ein noch wartender Lauf hat beim Anbieter nichts verbraucht: Kontingent zurück
                finish(interrupted.ownerId(), interrupted.runId(), null, new Outcome(AgentRunStatus.ERROR, INTERRUPTED, null, 0, 0, 0, null, interrupted.queued()));
            } catch (RuntimeException e) {
                LOG.warn("Unterbrochener Lauf {} nicht beendet ({})", interrupted.runId(), e.getClass().getSimpleName());
            }
        }
    }
}
