package app.gymprint.ai.service;

import app.gymprint.ai.domain.AiPurpose;
import java.time.Duration;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.metadata.Usage;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.core.Ordered;

/**
 * Jeder einzelne Modellaufruf eines {@code ChatClient} (#96): Ausfallschutz, begrenzte Parallelität
 * ({@code concurrency} der Konfiguration) und Metriken. Sitzt hinter dem Werkzeug-Advisor von Spring AI, gilt also für
 * jeden Schritt einer Werkzeugschleife; Wiederholungen bei 429 und 5xx macht das Modell selbst (RetryTemplate).
 */
final class AiResilienceAdvisor implements CallAdvisor {

    /** Nach dem Werkzeug-Advisor ({@code HIGHEST_PRECEDENCE + 300}), vor der Anonymisierung (#97). */
    static final int ORDER = Ordered.HIGHEST_PRECEDENCE + 1_000;

    /** So lange wartet ein Aufruf höchstens auf einen freien Platz. */
    static final Duration PERMIT_WAIT = Duration.ofSeconds(30);

    private final AiPurpose purpose;
    private final AiCircuitBreaker breaker;
    private final Semaphore permits;
    private final AiUsage usage;

    AiResilienceAdvisor(AiPurpose purpose, AiCircuitBreaker breaker, int concurrency, AiUsage usage) {
        this.purpose = purpose;
        this.breaker = breaker;
        this.permits = new Semaphore(Math.max(1, concurrency), true);
        this.usage = usage;
    }

    @Override
    public ChatClientResponse adviseCall(ChatClientRequest request, CallAdvisorChain chain) {
        if (!breaker.tryAcquire()) {
            usage.record(purpose, AiUsage.Outcome.REJECTED, Duration.ZERO, 0, 0);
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
            usage.record(purpose, AiUsage.Outcome.REJECTED, Duration.ZERO, 0, 0);
            throw new AiUnavailableException(AiUnavailableException.Reason.PROVIDER_FAILING);
        }
        long start = System.nanoTime();
        try {
            ChatClientResponse response = chain.nextCall(request);
            breaker.onSuccess();
            ChatResponse chat = response.chatResponse();
            Usage tokens = chat == null || chat.getMetadata() == null ? null : chat.getMetadata().getUsage();
            usage.record(
                purpose,
                AiUsage.Outcome.SUCCESS,
                Duration.ofNanos(System.nanoTime() - start),
                tokens == null || tokens.getPromptTokens() == null ? 0 : tokens.getPromptTokens(),
                tokens == null || tokens.getCompletionTokens() == null ? 0 : tokens.getCompletionTokens()
            );
            return response;
        } catch (RuntimeException | Error e) {
            // Auch bei Error: sonst bliebe eine Probeanfrage im halb offenen Zustand für immer hängen
            breaker.onFailure();
            usage.record(purpose, AiUsage.Outcome.FAILURE, Duration.ofNanos(System.nanoTime() - start), 0, 0);
            throw e;
        } finally {
            permits.release();
        }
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
