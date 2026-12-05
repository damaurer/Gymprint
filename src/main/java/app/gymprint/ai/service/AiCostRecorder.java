package app.gymprint.ai.service;

import app.gymprint.ai.anonymization.AiRun;
import app.gymprint.ai.domain.AiUsageKind;
import app.gymprint.ai.repository.AiUsageCostStore;
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.Map;
import java.util.Optional;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.support.TransactionTemplate;

/**
 * Erfasst jeden Modellaufruf der Person des Laufs (#254, ADR 0110): Art aus dem Kontext der Anfrage
 * ({@link AiUsageKind#CONTEXT_KEY}) oder aus der Aufgabe, Modell, die vier Token-Arten und die Kosten mit dem am Tag
 * gültigen Preis ({@link AiCostProperties}). Aufgerufen von {@link AiResilienceAdvisor} nach jedem einzelnen Aufruf,
 * also auch für jede Runde einer Agentenschleife; Läufe ohne Person zählen nur in den Metriken.
 *
 * <p>Geschrieben wird in einer eigenen Transaktion: Ein Aufruf kostet auch, wenn die umgebende Arbeit zurückgerollt
 * wird (z. B. ein Probelauf). Ein Fehler beim Schreiben bricht den Aufruf nicht ab; im Log steht nur die Art des Fehlers.
 */
@Component
public class AiCostRecorder {

    private static final Logger LOG = LoggerFactory.getLogger(AiCostRecorder.class);

    private final AiUsageCostStore store;
    private final AiCostProperties costs;
    private final Clock clock;
    private final TransactionTemplate tx;

    AiCostRecorder(AiUsageCostStore store, AiCostProperties costs, Clock clock, PlatformTransactionManager transactions) {
        this.store = store;
        this.costs = costs;
        this.clock = clock;
        this.tx = new TransactionTemplate(transactions);
        this.tx.setPropagationBehavior(TransactionDefinition.PROPAGATION_REQUIRES_NEW);
    }

    /** Art eines Aufrufs: angegeben im Kontext, sonst aus der Aufgabe des Laufs. */
    static AiUsageKind kind(Map<String, Object> context) {
        if (context != null && context.get(AiUsageKind.CONTEXT_KEY) instanceof AiUsageKind kind) {
            return kind;
        }
        return AiUsageKind.of(AiRun.from(context).map(AiRun::task).orElse(null));
    }

    /** Erfasst einen erfolgreichen (oder abgebrochenen) Aufruf, wenn der Lauf eine Person hat und Tokens anfielen. */
    void record(Map<String, Object> context, String model, AiTokens tokens) {
        if (model == null || tokens == null || tokens.isEmpty()) {
            return;
        }
        Optional<AiRun> run = AiRun.from(context);
        if (run.isEmpty() || run.get().ownerId() == null) {
            return;
        }
        Instant now = clock.instant();
        LocalDate day = LocalDate.ofInstant(now, run.get().zone());
        Long micros = costs.price(model, LocalDate.ofInstant(now, ZoneOffset.UTC)).map(price -> price.costMicros(tokens)).orElse(null);
        try {
            tx.executeWithoutResult(status ->
                store.add(
                    run.get().ownerId(),
                    day,
                    kind(context).wire(),
                    model,
                    new AiUsageCostStore.Tokens(tokens.input(), tokens.cacheWrite(), tokens.cacheRead(), tokens.output()),
                    micros,
                    costs.currency(),
                    now
                )
            );
        } catch (RuntimeException e) {
            // Nur die Art des Fehlers, nie Person oder Inhalte (TNFA-05)
            LOG.warn("KI-Kosten nicht erfasst ({})", e.getClass().getSimpleName());
        }
    }
}
