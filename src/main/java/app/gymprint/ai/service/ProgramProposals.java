package app.gymprint.ai.service;

import app.gymprint.ai.domain.AgentRun;
import app.gymprint.ai.domain.AiTask;
import app.gymprint.ai.tool.ProgramProposalJob;
import app.gymprint.ai.tool.ToolModel;
import app.gymprint.notification.service.PushDispatcher;
import app.gymprint.notification.service.PushMessage;
import app.gymprint.notification.service.PushOccasion;
import app.gymprint.program.service.ProgramProposalService;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Duration;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicLong;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.AdvisorParams;
import org.springframework.ai.chat.client.ChatClientAttributes;
import org.springframework.ai.chat.metadata.Usage;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.context.MessageSource;
import org.springframework.stereotype.Service;

/**
 * Programmvorschläge anfordern (#107, docs/02 §3.7.9): prüft den KI-Zugang (sonst 503 ohne Vorschlag), legt den
 * Vorschlag „in Erstellung“ an (höchstens einer je Person, Grenze je Tag) und reiht die Erstellung als
 * Hintergrundaufgabe in die Warteschlange der Läufe ein ({@link AgentRun#PRIORITY_BACKGROUND}, der Chat hat Vorrang).
 * Die Erstellung selbst ({@link ProgramProposalJob}) bekommt hier ihre Modelle, beide im selben Lauf von
 * {@link AiGateway} (Anonymisierung, Ausfallschutz). Kennzahlen {@code gymprint.program.proposal.duration} (Tags
 * {@code trigger}, {@code outcome}) und {@code gymprint.program.proposal.failures} (Tag {@code reason}), nie Inhalte.
 * Ein fertiger Vorschlag meldet sich per Push „Neuer Planvorschlag“ ({@link PushOccasion#PLAN_PROPOSAL}, Schalter in
 * den Einstellungen, #92, FA-PROG-16); Antippen öffnet {@code /program/proposal}.
 */
@Service
public class ProgramProposals {

    private static final Logger LOG = LoggerFactory.getLogger(ProgramProposals.class);

    private final ProgramProposalService proposals;
    private final ProgramProposalJob job;
    private final AiGateway gateway;
    private final AiAccessGuard guard;
    private final AgentRunQueue queue;
    private final CoachQuota quota;
    private final ObjectProvider<MeterRegistry> meters;
    private final PushDispatcher push;
    private final MessageSource texts;

    ProgramProposals(
        ProgramProposalService proposals,
        ProgramProposalJob job,
        AiGateway gateway,
        AiAccessGuard guard,
        AgentRunQueue queue,
        CoachQuota quota,
        ObjectProvider<MeterRegistry> meters,
        PushDispatcher push,
        MessageSource texts,
        java.time.Clock clock
    ) {
        this.push = push;
        this.texts = texts;
        this.proposals = proposals;
        this.job = job;
        this.gateway = gateway;
        this.guard = guard;
        this.queue = queue;
        this.quota = quota;
        this.meters = meters;
        // Überwachung (#124): Vorschläge, die länger als STUCK_AFTER in Erstellung hängen (TNFA-11: 2 Minuten)
        MeterRegistry registry = meters.getIfAvailable();
        if (registry != null) {
            io.micrometer.core.instrument.Gauge.builder("gymprint.program.proposal.stuck", proposals, p -> p.countStuck(clock.instant().minus(STUCK_AFTER)))
                .description("Programmvorschläge, die länger als 30 Minuten in Erstellung sind")
                .register(registry);
        }
    }

    /** Ab dann gilt ein Vorschlag in Erstellung als hängend (Überwachung, #124). */
    static final Duration STUCK_AFTER = Duration.ofMinutes(30);

    /**
     * Fordert einen Vorschlag an. Läuft schon einer, kommt dieser zurück (keine zweite Erstellung).
     *
     * @throws AiUnavailableException Trainer aus oder nicht eingerichtet (503)
     */
    public ProgramProposalService.Started request(UUID ownerId, ProgramProposalService.Trigger trigger, ProgramProposalService.GymRequest gym, String feedback) {
        return request(ownerId, trigger, gym, feedback, null, null);
    }

    /**
     * Wie oben, mit auslösender Regel und gewünschter Art (automatische Auslöser, #109). Kennzahl
     * {@code gymprint.program.proposal.requests} mit {@code trigger} je neu begonnenem Vorschlag.
     */
    public ProgramProposalService.Started request(
        UUID ownerId,
        ProgramProposalService.Trigger trigger,
        ProgramProposalService.GymRequest gym,
        String feedback,
        String triggerRule,
        String requestedKind
    ) {
        guard.check(ownerId, AiTask.PLAN_GENERATION.purpose());
        ProgramProposalService.Started started = proposals.begin(ownerId, trigger, gym, feedback, triggerRule, requestedKind);
        if (started.created()) {
            MeterRegistry registry = meters.getIfAvailable();
            if (registry != null) {
                Counter.builder("gymprint.program.proposal.requests").description("Begonnene Programmvorschläge je Auslöser").tag("trigger", trigger.wire()).register(registry).increment();
            }
        }
        if (started.created()) {
            UUID proposalId = started.proposalId();
            String wire = trigger.wire();
            queue.submit(ownerId, AgentRun.PRIORITY_BACKGROUND, () -> generate(ownerId, proposalId, wire));
        }
        return started;
    }

    /** Auslöser ohne Anstoß der Person; ihre Kosten zählen als Hintergrundaufgabe (#254). */
    static final java.util.Set<String> BACKGROUND_TRIGGERS = java.util.Set.of(
        ProgramProposalService.Trigger.PERFORMANCE.wire(),
        ProgramProposalService.Trigger.PROFILE_CHANGE.wire(),
        ProgramProposalService.Trigger.GYM_CHANGE.wire()
    );

    /** Führt die Erstellung aus; jeder Fehler endet als „fehlgeschlagen“ mit Grund (für die Betreuung, TNFA-12). */
    void generate(UUID ownerId, UUID proposalId, String trigger) {
        long began = System.nanoTime();
        String outcome;
        AtomicLong promptTokens = new AtomicLong();
        AtomicLong completionTokens = new AtomicLong();
        // Kosten je Person (#254): automatisch angestoßene Vorschläge als Hintergrundaufgabe, sonst Planerzeugung
        app.gymprint.ai.domain.AiUsageKind usageKind = BACKGROUND_TRIGGERS.contains(trigger)
            ? app.gymprint.ai.domain.AiUsageKind.BACKGROUND
            : app.gymprint.ai.domain.AiUsageKind.PLAN;
        try (AiGateway.Client client = gateway.client(ownerId, AiTask.PLAN_GENERATION)) {
            ToolModel selection = request -> {
                ChatResponse response = client
                    .prompt()
                    .user(request.prompt())
                    .options(ChatOptions.builder().maxTokens(request.maxTokens()).temperature(request.temperature()))
                    .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
                    .advisors(advisor ->
                        advisor
                            .param(ChatClientAttributes.STRUCTURED_OUTPUT_SCHEMA.getKey(), request.schema())
                            .param(ChatClientAttributes.STRUCTURED_OUTPUT_NATIVE.getKey(), true)
                            .param(ChatClientAttributes.OUTPUT_FORMAT.getKey(), request.format())
                            .param(app.gymprint.ai.domain.AiUsageKind.CONTEXT_KEY, usageKind)
                    )
                    .call()
                    .chatResponse();
                return text(response, promptTokens, completionTokens);
            };
            ProgramProposalJob.TextModel explanation = (prompt, maxTokens) -> {
                ChatResponse response = client
                    .prompt()
                    .user(prompt)
                    .options(ChatOptions.builder().maxTokens(maxTokens).temperature(0.4))
                    .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
                    .advisors(advisor -> advisor.param(app.gymprint.ai.domain.AiUsageKind.CONTEXT_KEY, usageKind))
                    .call()
                    .chatResponse();
                return text(response, promptTokens, completionTokens);
            };
            ProgramProposalJob.Outcome result = job.run(ownerId, proposalId, client.run(), selection, explanation);
            outcome = result.status();
            if ("failed".equals(result.status())) {
                failure(result.reason());
            } else if ("open".equals(result.status())) {
                notifyReady(ownerId);
            }
        } catch (AiUnavailableException e) {
            outcome = "failed";
            proposals.fail(ownerId, proposalId, "ai_unavailable", null);
            failure("ai_unavailable");
        } catch (RuntimeException e) {
            // nur die Art des Fehlers, nie Inhalte (TNFA-05)
            LOG.warn("Programmvorschlag fehlgeschlagen ({})", e.getClass().getSimpleName());
            outcome = "failed";
            proposals.fail(ownerId, proposalId, "error", null);
            failure("error");
        } finally {
            if (promptTokens.get() > 0 || completionTokens.get() > 0) {
                try {
                    quota.tokens(ownerId, promptTokens.get(), completionTokens.get());
                } catch (RuntimeException e) {
                    LOG.warn("Tokens des Programmvorschlags nicht gezählt ({})", e.getClass().getSimpleName());
                }
            }
        }
        String finalOutcome = outcome;
        MeterRegistry registry = meters.getIfAvailable();
        if (registry != null) {
            Timer.builder("gymprint.program.proposal.duration")
                .description("Dauer einer Programmerstellung (TNFA-11: unter 2 Minuten)")
                .tag("trigger", trigger)
                .tag("outcome", finalOutcome)
                .register(registry)
                .record(Duration.ofNanos(System.nanoTime() - began));
        }
    }

    /** Push „Neuer Planvorschlag“ (FA-PROG-16), ohne Inhalte des Vorschlags; Fehler beim Versand ändern nichts. */
    private void notifyReady(UUID ownerId) {
        try {
            push.send(
                ownerId,
                PushOccasion.PLAN_PROPOSAL,
                locale -> new PushMessage(
                    texts.getMessage("program.proposal.title", null, locale),
                    texts.getMessage("program.proposal.body", null, locale),
                    "/program/proposal",
                    "gp-plan-proposal",
                    List.of()
                )
            );
        } catch (RuntimeException e) {
            LOG.warn("Push zum Planvorschlag nicht versendet ({})", e.getClass().getSimpleName());
        }
    }

    /** Erinnerung „Dein Planvorschlag läuft bald ab“ (FA-PROG-15), Schalter in den Einstellungen (#92). */
    void notifyExpiring(UUID ownerId) {
        try {
            push.send(
                ownerId,
                PushOccasion.PLAN_PROPOSAL_EXPIRING,
                locale -> new PushMessage(
                    texts.getMessage("program.proposal.expiring.title", null, locale),
                    texts.getMessage("program.proposal.expiring.body", null, locale),
                    "/program/proposal",
                    "gp-plan-proposal",
                    List.of()
                )
            );
        } catch (RuntimeException e) {
            LOG.warn("Erinnerung zum Planvorschlag nicht versendet ({})", e.getClass().getSimpleName());
        }
    }

    private void failure(String reason) {
        MeterRegistry registry = meters.getIfAvailable();
        if (registry != null) {
            Counter.builder("gymprint.program.proposal.failures").description("Fehlgeschlagene Programmvorschläge").tag("reason", reason == null ? "unknown" : reason).register(registry).increment();
        }
    }

    private static Optional<String> text(ChatResponse response, AtomicLong promptTokens, AtomicLong completionTokens) {
        if (response == null || response.getResult() == null || response.getResult().getOutput() == null) {
            return Optional.empty();
        }
        Usage usage = response.getMetadata() == null ? null : response.getMetadata().getUsage();
        if (usage != null) {
            promptTokens.addAndGet(usage.getPromptTokens() == null ? 0 : usage.getPromptTokens());
            completionTokens.addAndGet(usage.getCompletionTokens() == null ? 0 : usage.getCompletionTokens());
        }
        return Optional.ofNullable(response.getResult().getOutput().getText());
    }
}
