package app.gymprint.ai.service;

import app.gymprint.ai.domain.AiPurpose;
import java.time.Duration;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import org.springframework.ai.chat.metadata.Usage;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.core.Ordered;
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;
import reactor.core.scheduler.Schedulers;

/**
 * Jeder einzelne Modellaufruf eines {@code ChatClient} (#96): Ausfallschutz, begrenzte Parallelität
 * ({@code concurrency} der Konfiguration) und Metriken. Sitzt hinter dem Werkzeug-Advisor von Spring AI, gilt also für
 * jeden Schritt einer Werkzeugschleife; Wiederholungen bei 429 und 5xx macht das Modell selbst (RetryTemplate). Gilt
 * für {@code call()} und {@code stream()} gleich (#98): Ein Strom hält seinen Platz, bis er endet, abbricht oder
 * scheitert; ein Abbruch durch den Aufrufer zählt nicht als Fehler des Anbieters.
 */
final class AiResilienceAdvisor implements CallAdvisor, StreamAdvisor {

    /** Nach dem Werkzeug-Advisor ({@code HIGHEST_PRECEDENCE + 300}), vor der Anonymisierung (#97). */
    static final int ORDER = Ordered.HIGHEST_PRECEDENCE + 1_000;

    /** So lange wartet ein Aufruf höchstens auf einen freien Platz. */
    static final Duration PERMIT_WAIT = Duration.ofSeconds(30);

    private final AiPurpose purpose;
    private final AiCircuitBreaker breaker;
    private final Semaphore permits;
    private final AiUsage usage;
    /** Kosten je Person (#254); {@code null} = nur Metriken. */
    private final AiCostRecorder costs;
    /** Modellname für die Kosten (#124); {@code null} = ohne Kosten. */
    private final String model;

    AiResilienceAdvisor(AiPurpose purpose, AiCircuitBreaker breaker, int concurrency, AiUsage usage) {
        this(purpose, null, breaker, concurrency, usage, null);
    }

    AiResilienceAdvisor(AiPurpose purpose, String model, AiCircuitBreaker breaker, int concurrency, AiUsage usage, AiCostRecorder costs) {
        this.purpose = purpose;
        this.costs = costs;
        this.model = model;
        this.breaker = breaker;
        this.permits = new Semaphore(Math.max(1, concurrency), true);
        this.usage = usage;
    }

    @Override
    public ChatClientResponse adviseCall(ChatClientRequest request, CallAdvisorChain chain) {
        acquire();
        long start = System.nanoTime();
        try {
            ChatClientResponse response = chain.nextCall(request);
            breaker.onSuccess();
            success(request, Duration.ofNanos(System.nanoTime() - start), tokens(response));
            return response;
        } catch (RuntimeException | Error e) {
            // Auch bei Error: sonst bliebe eine Probeanfrage im halb offenen Zustand für immer hängen
            breaker.onFailure();
            usage.record(purpose, AiCostRecorder.kind(request.context()), model, AiUsage.Outcome.FAILURE, Duration.ofNanos(System.nanoTime() - start), AiTokens.NONE);
            throw e;
        } finally {
            permits.release();
        }
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(ChatClientRequest request, StreamAdvisorChain chain) {
        // Das Warten auf einen Platz blockiert: nicht auf einem Reactor-Thread
        return Flux.defer(() -> {
            acquire();
            long start = System.nanoTime();
            java.util.concurrent.atomic.AtomicReference<Usage> last = new java.util.concurrent.atomic.AtomicReference<>();
            java.util.concurrent.atomic.AtomicBoolean released = new java.util.concurrent.atomic.AtomicBoolean();
            Flux<ChatClientResponse> stream;
            try {
                stream = chain.nextStream(request);
            } catch (RuntimeException | Error e) {
                breaker.onFailure();
                usage.record(purpose, AiCostRecorder.kind(request.context()), model, AiUsage.Outcome.FAILURE, Duration.ofNanos(System.nanoTime() - start), AiTokens.NONE);
                permits.release();
                throw e;
            }
            return stream
                .doOnNext(response -> {
                    Usage tokens = tokens(response);
                    if (tokens != null && (prompt(tokens) > 0 || completion(tokens) > 0)) {
                        last.set(tokens);
                    }
                })
                // Vor dem Weiterreichen an den Aufrufer zählen (nicht doFinally): sonst kann der nächste Lauf starten,
                // bevor der Fehlschlag im Ausfallschutz steht
                .doOnComplete(() -> finish(request, released, SignalType.ON_COMPLETE, start, last))
                .doOnError(error -> finish(request, released, SignalType.ON_ERROR, start, last))
                .doFinally(signal -> finish(request, released, signal, start, last));
        }).subscribeOn(Schedulers.boundedElastic());
    }

    /** Ergebnis eines Stroms genau einmal an Ausfallschutz und Zähler melden und den Platz freigeben. */
    private void finish(ChatClientRequest request, java.util.concurrent.atomic.AtomicBoolean released, SignalType signal, long start, java.util.concurrent.atomic.AtomicReference<Usage> last) {
        if (!released.compareAndSet(false, true)) {
            return;
        }
        Duration took = Duration.ofNanos(System.nanoTime() - start);
        if (signal == SignalType.ON_COMPLETE) {
            breaker.onSuccess();
            success(request, took, last.get());
        } else if (signal == SignalType.ON_ERROR) {
            breaker.onFailure();
            usage.record(purpose, AiCostRecorder.kind(request.context()), model, AiUsage.Outcome.FAILURE, took, AiTokens.NONE);
        } else {
            // Abbruch durch den Aufrufer (Person, Zeitlimit): kein Fehler des Anbieters
            breaker.cancel();
            success(request, took, last.get());
        }
        permits.release();
    }

    /** Metriken und Kosten je Person für einen Aufruf, der beim Anbieter angekommen ist. */
    private void success(ChatClientRequest request, Duration took, Usage usageOfCall) {
        AiTokens tokens = AiTokens.of(usageOfCall);
        usage.record(purpose, AiCostRecorder.kind(request.context()), model, AiUsage.Outcome.SUCCESS, took, tokens);
        if (costs != null) {
            costs.record(request.context(), model, tokens);
        }
    }

    /** Ausfallschutz und freier Platz, sonst {@link AiUnavailableException}; danach muss der Platz freigegeben werden. */
    private void acquire() {
        if (!breaker.tryAcquire()) {
            usage.record(purpose, null, model, AiUsage.Outcome.REJECTED, Duration.ZERO, AiTokens.NONE);
            throw new AiUnavailableException(AiUnavailableException.Reason.PROVIDER_FAILING);
        }
        boolean acquired;
        try {
            acquired = permits.tryAcquire(PERMIT_WAIT.toMillis(), TimeUnit.MILLISECONDS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            acquired = false;
        }
        if (!acquired) {
            // Kein Fehler des Anbieters: der Ausfallschutz bleibt, wie er ist
            breaker.cancel();
            usage.record(purpose, null, model, AiUsage.Outcome.REJECTED, Duration.ZERO, AiTokens.NONE);
            throw new AiUnavailableException(AiUnavailableException.Reason.PROVIDER_FAILING);
        }
    }

    private static Usage tokens(ChatClientResponse response) {
        ChatResponse chat = response == null ? null : response.chatResponse();
        return chat == null || chat.getMetadata() == null ? null : chat.getMetadata().getUsage();
    }

    private static long prompt(Usage tokens) {
        return tokens == null || tokens.getPromptTokens() == null ? 0 : tokens.getPromptTokens();
    }

    private static long completion(Usage tokens) {
        return tokens == null || tokens.getCompletionTokens() == null ? 0 : tokens.getCompletionTokens();
    }

    @Override
    public String getName() {
        return "gymprint-resilience";
    }

    @Override
    public int getOrder() {
        return ORDER;
    }
}
