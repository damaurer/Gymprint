package app.gymprint.ai.service;

import app.gymprint.account.data.ImportIds;
import app.gymprint.account.data.ImportMode;
import app.gymprint.account.data.ImportResult;
import app.gymprint.account.data.UserDataContributor;
import app.gymprint.account.data.UserDataOrder;
import app.gymprint.account.data.UserDataReader;
import app.gymprint.account.data.UserDataWriter;
import app.gymprint.ai.domain.AgentRun;
import app.gymprint.ai.domain.ChatMessage;
import app.gymprint.ai.domain.ChatMessageStatus;
import app.gymprint.ai.domain.ChatRole;
import app.gymprint.ai.domain.Conversation;
import app.gymprint.ai.domain.OnboardingConversation;
import app.gymprint.ai.domain.ExerciseProposal;
import app.gymprint.ai.domain.ToolInvocation;
import app.gymprint.ai.repository.AgentRunRepository;
import app.gymprint.ai.repository.AiUsageStore;
import app.gymprint.ai.repository.ChatMessageRepository;
import app.gymprint.ai.repository.ConversationRepository;
import app.gymprint.ai.repository.OnboardingConversationRepository;
import app.gymprint.ai.repository.ExerciseProposalRepository;
import app.gymprint.ai.repository.ToolInvocationRepository;
import app.gymprint.exercise.domain.WireValue;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import org.springframework.stereotype.Component;

/**
 * Datenvertrag des KI-Trainers (#98, #52): Der Export enthält Konversationen, Nachrichten, Werkzeugaufrufe, Läufe (mit den
 * anonymisierten Debug-Daten eines Administrators, #103), Vorschauen recherchierter Übungen (#102) und Tageszähler. Der Import übernimmt Konversationen und Nachrichten (fremde IDs ersetzt, eine beim
 * Export entstehende Antwort als abgebrochen); Läufe, Werkzeugaufrufe, Vorschauen und Zähler gehören zum damaligen Betrieb und
 * bleiben weg. Die Kontolöschung entfernt alles.
 */
@Component
class CoachDataContributor implements UserDataContributor {

    static final String SECTION = "coach";

    private final ConversationRepository conversations;
    private final ChatMessageRepository messages;
    private final ToolInvocationRepository tools;
    private final AgentRunRepository runs;
    private final AiUsageStore usage;
    private final app.gymprint.ai.repository.AiUsageCostStore usageCosts;
    private final SyncChangeRecorder changes;
    private final ExerciseProposalRepository proposals;
    private final ExerciseProposalService proposalService;
    private final OnboardingConversationRepository onboardings;

    private final java.time.Clock clock;
    private final tools.jackson.databind.json.JsonMapper json;

    CoachDataContributor(
        ExerciseProposalRepository proposals,
        ExerciseProposalService proposalService,
        OnboardingConversationRepository onboardings,
        ConversationRepository conversations,
        ChatMessageRepository messages,
        ToolInvocationRepository tools,
        AgentRunRepository runs,
        AiUsageStore usage,
        app.gymprint.ai.repository.AiUsageCostStore usageCosts,
        SyncChangeRecorder changes,
        java.time.Clock clock,
        tools.jackson.databind.json.JsonMapper json
    ) {
        this.clock = clock;
        this.json = json;
        this.conversations = conversations;
        this.messages = messages;
        this.tools = tools;
        this.runs = runs;
        this.usage = usage;
        this.usageCosts = usageCosts;
        this.changes = changes;
        this.proposals = proposals;
        this.proposalService = proposalService;
        this.onboardings = onboardings;
    }

    record ConversationRecord(UUID id, String title, Instant lastActivityAt) {}

    record MessageRecord(UUID id, UUID conversationId, String role, String content, Instant sentAt, String status, String errorKey) {}

    record ToolInvocationRecord(UUID id, UUID messageId, String toolName, String arguments, String result, boolean success, Integer durationMs, String outcome, Instant createdAt) {}

    record RunRecord(
        UUID id,
        UUID messageId,
        String task,
        String status,
        Instant queuedAt,
        Instant startedAt,
        Instant finishedAt,
        Integer firstTokenMs,
        int iterations,
        long promptTokens,
        long completionTokens,
        String errorKey,
        /** Anonymisierte Debug-Daten (#103), nur bei Administratoren mit erlaubtem Debug. */
        tools.jackson.databind.JsonNode debug
    ) {}

    /** Vorschau einer recherchierten Übung (#102): Felder wie bei Übungen, nur Links der Quellen. */
    record ExerciseProposalRecord(
        UUID id,
        UUID messageId,
        String status,
        Map<String, Object> exercise,
        List<String> sourceLinks,
        Instant createdAt,
        Instant expiresAt,
        Instant decidedAt,
        UUID exerciseId
    ) {}

    /** Erstgespräch (#111): Stand und Felder; nicht importiert (ein neues Gespräch fragt nach Änderungen). */
    record OnboardingRecord(
        UUID id,
        UUID conversationId,
        String status,
        boolean repeated,
        int questions,
        Instant startedAt,
        Instant endedAt,
        UUID proposalId,
        tools.jackson.databind.JsonNode state
    ) {}

    record UsageRecord(LocalDate date, int runs, long promptTokens, long completionTokens) {}

    /** KI-Kosten je Tag, Art und Modell (#254), Beträge in Millionstel der Währung; nicht importiert. */
    record UsageCostRecord(
        LocalDate date,
        String kind,
        String model,
        int calls,
        long inputTokens,
        long cacheWriteTokens,
        long cacheReadTokens,
        long outputTokens,
        long costMicros,
        int unpricedCalls,
        String currency
    ) {}

    @Override
    public int getOrder() {
        return UserDataOrder.COACH;
    }

    @Override
    public String section() {
        return SECTION;
    }

    @Override
    public Set<Class<?>> entities() {
        return Set.of(Conversation.class, ChatMessage.class, ToolInvocation.class, AgentRun.class, ExerciseProposal.class, OnboardingConversation.class);
    }

    @Override
    public void export(UUID ownerId, UserDataWriter writer) {
        conversations
            .findAllByOwnerIdOrderByLastActivityAtDescIdAsc(ownerId)
            .forEach(conversation -> writer.write("conversation", new ConversationRecord(conversation.getId(), conversation.getTitle(), conversation.getLastActivityAt())));
        messages
            .findAllByOwnerIdOrderBySentAtAscIdAsc(ownerId)
            .forEach(message ->
                writer.write(
                    "message",
                    new MessageRecord(
                        message.getId(),
                        message.getConversationId(),
                        message.getRole().wire(),
                        message.getContent(),
                        message.getSentAt(),
                        message.getStatus().wire(),
                        message.getErrorKey()
                    )
                )
            );
        tools
            .findAllByOwnerIdOrderByCreatedAtAscIdAsc(ownerId)
            .forEach(tool ->
                writer.write(
                    "toolInvocation",
                    new ToolInvocationRecord(
                        tool.getId(),
                        tool.getMessageId(),
                        tool.getToolName(),
                        tool.getArguments(),
                        tool.getResult(),
                        tool.isSuccess(),
                        tool.getDurationMs(),
                        tool.getOutcome(),
                        tool.getCreatedAt()
                    )
                )
            );
        runs
            .findAllByOwnerIdOrderByQueuedAtAscIdAsc(ownerId)
            .forEach(run ->
                writer.write(
                    "run",
                    new RunRecord(
                        run.getId(),
                        run.getMessageId(),
                        run.getTask().wire(),
                        run.getStatus().wire(),
                        run.getQueuedAt(),
                        run.getStartedAt(),
                        run.getFinishedAt(),
                        run.getFirstTokenMs(),
                        run.getIterations(),
                        run.getPromptTokens(),
                        run.getCompletionTokens(),
                        run.getErrorKey(),
                        run.getDebug() == null ? null : json.readTree(run.getDebug())
                    )
                )
            );
        proposals
            .findAllByOwnerIdOrderByCreatedAtAscIdAsc(ownerId)
            .forEach(proposal ->
                writer.write(
                    "exerciseProposal",
                    new ExerciseProposalRecord(
                        proposal.getId(),
                        proposal.getMessageId(),
                        proposal.statusAt(clock.instant()).wire(),
                        proposalService.definition(proposal),
                        proposalService.sourceLinks(proposal),
                        proposal.getCreatedAt(),
                        proposal.getExpiresAt(),
                        proposal.getDecidedAt(),
                        proposal.getExerciseId()
                    )
                )
            );
        onboardings
            .findAllByOwnerIdOrderByStartedAtAscIdAsc(ownerId)
            .forEach(onboarding ->
                writer.write(
                    "onboarding",
                    new OnboardingRecord(
                        onboarding.getId(),
                        onboarding.getConversationId(),
                        onboarding.getStatus().wire(),
                        onboarding.isRepeated(),
                        onboarding.getQuestions(),
                        onboarding.getStartedAt(),
                        onboarding.getEndedAt(),
                        onboarding.getProposalId(),
                        json.readTree(onboarding.getState())
                    )
                )
            );
        usage.days(ownerId, day -> writer.write("usage", new UsageRecord(day.date(), day.runs(), day.promptTokens(), day.completionTokens())));
        usageCosts.rows(ownerId, row ->
            writer.write(
                "usageCost",
                new UsageCostRecord(
                    row.date(),
                    row.kind(),
                    row.model(),
                    row.calls(),
                    row.tokens().input(),
                    row.tokens().cacheWrite(),
                    row.tokens().cacheRead(),
                    row.tokens().output(),
                    row.costMicros(),
                    row.unpricedCalls(),
                    row.currency()
                )
            )
        );
    }

    @Override
    public ImportResult importData(UUID ownerId, UserDataReader reader, ImportMode mode) {
        ImportIds ids = reader.ids();
        long created = 0;
        long existing = 0;
        long conflicts = 0;
        for (ConversationRecord record : reader.read("conversation", ConversationRecord.class)) {
            if (record.id() == null || record.lastActivityAt() == null) {
                conflicts++;
                continue;
            }
            Optional<UUID> found = find(record.id(), ownerId, conversations::existsByIdAndOwnerId);
            if (found.isPresent()) {
                ids.map(record.id(), found.get());
                existing++;
                continue;
            }
            UUID id = conversations.existsById(record.id()) ? ImportIds.replacement(ownerId, record.id()) : record.id();
            Conversation conversation = new Conversation(id, ownerId, record.lastActivityAt());
            conversation.changeTitle(record.title() == null || record.title().length() > Conversation.TITLE_LENGTH ? null : record.title());
            Conversation saved = conversations.saveAndFlush(conversation);
            changes.record(ownerId, ConversationSyncHandler.ENTITY, saved.getId(), SyncChangeKind.CREATED, saved.getVersion());
            ids.map(record.id(), id);
            created++;
        }
        ImportResult conversationResult = new ImportResult("conversation", created, existing, conflicts);
        long messagesCreated = 0;
        long messagesExisting = 0;
        long messagesConflicts = 0;
        for (MessageRecord record : reader.read("message", MessageRecord.class)) {
            UUID conversationId = ids.resolve(record.conversationId());
            if (record.id() == null || conversationId == null || record.sentAt() == null || !conversations.existsByIdAndOwnerId(conversationId, ownerId)) {
                messagesConflicts++;
                continue;
            }
            ChatRole role;
            ChatMessageStatus status;
            try {
                role = WireValue.parse(ChatRole.class, record.role());
                status = WireValue.parse(ChatMessageStatus.class, record.status());
            } catch (IllegalArgumentException e) {
                messagesConflicts++;
                continue;
            }
            if (find(record.id(), ownerId, messages::existsByIdAndOwnerId).isPresent()) {
                messagesExisting++;
                continue;
            }
            UUID id = messages.existsById(record.id()) ? ImportIds.replacement(ownerId, record.id()) : record.id();
            ChatMessage message = new ChatMessage(id, ownerId, conversationId, role, record.sentAt());
            String content = record.content() == null ? "" : record.content();
            if (status == ChatMessageStatus.ERROR || status == ChatMessageStatus.STREAMING) {
                // Eine beim Export entstehende Antwort läuft nach dem Import nicht weiter
                message.fail(content, status == ChatMessageStatus.STREAMING ? AgentRunService.INTERRUPTED : record.errorKey());
            } else {
                message.finish(content);
            }
            ChatMessage saved = messages.saveAndFlush(message);
            changes.record(ownerId, ChatMessageSyncHandler.ENTITY, saved.getId(), SyncChangeKind.CREATED, saved.getVersion());
            messagesCreated++;
        }
        ImportResult messageResult = new ImportResult("message", messagesCreated, messagesExisting, messagesConflicts);
        return new ImportResult(
            SECTION,
            created + messagesCreated,
            existing + messagesExisting,
            conflicts + messagesConflicts,
            Map.of("conversation", conversationResult, "message", messageResult)
        );
    }

    /** Schon bei der Person, unter der ID aus der Datei oder ihrem Ersatz aus einem früheren Import. */
    private static Optional<UUID> find(UUID id, UUID ownerId, java.util.function.BiPredicate<UUID, UUID> exists) {
        if (exists.test(id, ownerId)) {
            return Optional.of(id);
        }
        UUID replacement = ImportIds.replacement(ownerId, id);
        return exists.test(replacement, ownerId) ? Optional.of(replacement) : Optional.empty();
    }

    @Override
    public void deleteAll(UUID ownerId) {
        proposals.deleteAllByOwnerId(ownerId);
        onboardings.deleteAllByOwnerId(ownerId);
        tools.deleteAllByOwnerId(ownerId);
        runs.deleteAllByOwnerId(ownerId);
        messages.deleteAllByOwnerId(ownerId);
        conversations.deleteAllByOwnerId(ownerId);
        usage.deleteAll(ownerId);
        usageCosts.deleteAll(ownerId);
    }

    @Override
    public long count(UUID ownerId) {
        return conversations.countByOwnerId(ownerId) + messages.countByOwnerId(ownerId);
    }
}
