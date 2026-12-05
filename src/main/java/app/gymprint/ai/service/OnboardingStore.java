package app.gymprint.ai.service;

import app.gymprint.ai.domain.ChatMessage;
import app.gymprint.ai.domain.ChatRole;
import app.gymprint.ai.domain.Conversation;
import app.gymprint.ai.domain.OnboardingConversation;
import app.gymprint.ai.domain.OnboardingStatus;
import app.gymprint.ai.repository.ChatMessageRepository;
import app.gymprint.ai.repository.ConversationRepository;
import app.gymprint.ai.repository.OnboardingConversationRepository;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import java.time.Clock;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.stereotype.Component;
import tools.jackson.databind.json.JsonMapper;

/**
 * Ablage des Erstgesprächs (#111): Feldstand lesen und schreiben, Nachrichten des Servers anlegen (Begrüßung,
 * Zusammenfassung), Gesundheitsstellen in gespeicherten Nachrichten schwärzen und den Stand für die API. Jede Änderung
 * an Konversation und Nachrichten meldet die Änderungsfolge. Läuft in der Transaktion des Aufrufers.
 */
@Component
public class OnboardingStore {

    private final OnboardingConversationRepository onboardings;
    private final ConversationRepository conversations;
    private final ChatMessageRepository messages;
    private final SyncChangeRecorder changes;
    private final JsonMapper json;
    private final Clock clock;

    OnboardingStore(
        OnboardingConversationRepository onboardings,
        ConversationRepository conversations,
        ChatMessageRepository messages,
        SyncChangeRecorder changes,
        JsonMapper json,
        Clock clock
    ) {
        this.onboardings = onboardings;
        this.conversations = conversations;
        this.messages = messages;
        this.changes = changes;
        this.json = json;
        this.clock = clock;
    }

    OnboardingState state(OnboardingConversation onboarding) {
        return json.readValue(onboarding.getState(), OnboardingState.class);
    }

    String write(OnboardingState state) {
        return json.writeValueAsString(state);
    }

    OnboardingConversation save(OnboardingConversation onboarding, OnboardingState state) {
        onboarding.changeState(write(state), state.questions);
        return onboardings.saveAndFlush(onboarding);
    }

    OnboardingConversation require(UUID ownerId, UUID id) {
        return onboardings.requireOwned(id, ownerId);
    }

    /** Neue Konversation für ein Erstgespräch. */
    Conversation conversation(UUID ownerId, Instant now) {
        Conversation conversation = new Conversation(UUID.randomUUID(), ownerId, now);
        Conversation saved = conversations.saveAndFlush(conversation);
        changes.record(ownerId, ConversationSyncHandler.ENTITY, saved.getId(), SyncChangeKind.CREATED, saved.getVersion());
        return saved;
    }

    /** Fertige Nachricht des Servers (ohne Lauf), z. B. Begrüßung oder Zusammenfassung. */
    ChatMessage message(UUID ownerId, UUID conversationId, ChatRole role, String content) {
        Instant now = clock.instant();
        // Nach der letzten Nachricht der Konversation, damit die Reihenfolge eindeutig bleibt
        Instant last = messages
            .findAllByOwnerIdAndConversationIdOrderBySentAtAscIdAsc(ownerId, conversationId)
            .stream()
            .map(ChatMessage::getSentAt)
            .max(Comparator.naturalOrder())
            .orElse(null);
        Instant at = last != null && !now.isAfter(last) ? last.plusMillis(1) : now;
        ChatMessage message = new ChatMessage(UUID.randomUUID(), ownerId, conversationId, role, at);
        message.finish(content);
        ChatMessage saved = messages.saveAndFlush(message);
        changes.record(ownerId, ChatMessageSyncHandler.ENTITY, saved.getId(), SyncChangeKind.CREATED, saved.getVersion());
        touch(ownerId, conversationId, at);
        return saved;
    }

    private void touch(UUID ownerId, UUID conversationId, Instant at) {
        conversations.findByIdAndOwnerId(conversationId, ownerId).ifPresent(conversation -> {
            conversation.touch(at);
            Conversation saved = conversations.saveAndFlush(conversation);
            changes.record(ownerId, ConversationSyncHandler.ENTITY, saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
        });
    }

    /** Text einer eigenen Nachricht; leer, wenn es sie nicht mehr gibt. */
    String content(UUID ownerId, UUID messageId) {
        return messages.findByIdAndOwnerId(messageId, ownerId).map(ChatMessage::getContent).orElse("");
    }

    /** Texte der vorgemerkten Gesundheitsstellen (nur nach Einwilligung zu lesen). */
    List<String> passages(UUID ownerId, OnboardingState state) {
        List<String> texts = new ArrayList<>();
        for (OnboardingState.Passage passage : state.passages) {
            String content = content(ownerId, UUID.fromString(passage.messageId));
            if (passage.start >= 0 && passage.end <= content.length() && passage.start < passage.end) {
                texts.add(content.substring(passage.start, passage.end));
            }
        }
        return texts;
    }

    /**
     * Schwärzt die vorgemerkten Gesundheitsstellen in den gespeicherten Nachrichten (FA-ONB-05: abgelehnt oder offen
     * geblieben) und vergisst die Positionen.
     */
    void redact(UUID ownerId, OnboardingState state) {
        Map<String, List<int[]>> byMessage = new java.util.LinkedHashMap<>();
        for (OnboardingState.Passage passage : state.passages) {
            byMessage.computeIfAbsent(passage.messageId, k -> new ArrayList<>()).add(new int[] { passage.start, passage.end });
        }
        for (Map.Entry<String, List<int[]>> entry : byMessage.entrySet()) {
            messages.findByIdAndOwnerId(UUID.fromString(entry.getKey()), ownerId).ifPresent(message -> {
                message.finish(OnboardingExtraction.withoutPassages(message.getContent(), entry.getValue()));
                ChatMessage saved = messages.saveAndFlush(message);
                changes.record(ownerId, ChatMessageSyncHandler.ENTITY, saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
            });
        }
        state.passages.clear();
    }

    // --- Stand für die API ------------------------------------------------------------------------------------------

    /** Antwortvorschlag. */
    public record ChipDto(String label, String value) {}

    /** Offene Frage: Art ({@code field}, {@code confirm}, {@code contradiction}, {@code consent}, …), Feld, Chips. */
    public record QuestionDto(String kind, String field, List<ChipDto> chips) {}

    /** Ein Feld im Stand (Wert nur, wenn bekannt; Gesundheitsangaben stehen ohne Einwilligung nie darin). */
    public record FieldDto(String field, boolean required, String status, Object value, Double confidence, String quote) {}

    /**
     * Nachricht des Gesprächs (#112): Das Erstgespräch geht nur online, deshalb liest der Client den Verlauf mit dem
     * Stand statt aus dem Spiegel. {@code runId} verbindet eine entstehende Antwort mit ihrem Ereignisstrom.
     */
    public record MessageDto(UUID id, String role, String content, Instant sentAt, String status, String errorKey, UUID runId) {}

    /**
     * Stand des Erstgesprächs für den Client (#112): Status, offene Frage mit Antwortvorschlägen, Felder, Annahmen,
     * Einwilligung im Gespräch und der erste Vorschlag nach der Bestätigung.
     */
    public record OnboardingDto(
        UUID id,
        UUID conversationId,
        String status,
        boolean repeated,
        int questions,
        int remaining,
        QuestionDto pending,
        List<FieldDto> fields,
        List<String> assumptions,
        String consent,
        boolean working,
        UUID proposalId,
        Instant startedAt,
        Instant endedAt,
        List<MessageDto> messages
    ) {}

    OnboardingDto dto(OnboardingConversation onboarding, OnboardingState state) {
        List<FieldDto> fields = new ArrayList<>();
        for (OnboardingField field : OnboardingField.values()) {
            OnboardingState.Field value = state.fields.get(field.wire());
            if (value == null) {
                fields.add(new FieldDto(field.wire(), field.required(), OnboardingState.MISSING, null, null, null));
                continue;
            }
            fields.add(new FieldDto(field.wire(), field.required(), value.status, value.known() || OnboardingState.UNCERTAIN.equals(value.status) ? value.value : null, value.confidence, value.quote));
        }
        QuestionDto pending = state.pending == null
            ? null
            : new QuestionDto(state.pending.kind, state.pending.field, state.pending.chips.stream().map(chip -> new ChipDto(chip.label, chip.value)).toList());
        return new OnboardingDto(
            onboarding.getId(),
            onboarding.getConversationId(),
            onboarding.getStatus().wire(),
            onboarding.isRepeated(),
            onboarding.getQuestions(),
            remaining(onboarding, state),
            pending,
            fields,
            List.copyOf(state.assumptions),
            state.consent,
            state.turn != null,
            onboarding.getProposalId(),
            onboarding.getStartedAt(),
            onboarding.getEndedAt(),
            messages
                .findAllByOwnerIdAndConversationIdOrderBySentAtAscIdAsc(onboarding.getOwnerId(), onboarding.getConversationId())
                .stream()
                .map(message ->
                    new MessageDto(
                        message.getId(),
                        message.getRole().wire(),
                        message.getContent(),
                        message.getSentAt(),
                        message.getStatus().wire(),
                        message.getErrorKey(),
                        message.getRunId()
                    )
                )
                .toList()
        );
    }

    /**
     * Geschätzte Zahl der noch offenen Fragen für „Noch etwa 3 Fragen“ (#112): offene oder unsichere Pflichtfelder,
     * noch nie angefragte optionale Felder, Widersprüche und eine offene Einwilligung; höchstens so viele, wie bis zur
     * Grenze von etwa zehn Fragen bleiben. Im erneuten Gespräch eine („Was hat sich geändert?“), danach keine.
     */
    static int remaining(OnboardingConversation onboarding, OnboardingState state) {
        if (!onboarding.getStatus().open() || onboarding.getStatus() == OnboardingStatus.SUMMARY) {
            return 0;
        }
        if (onboarding.isRepeated()) {
            return 1;
        }
        int open = state.contradictions.size();
        for (OnboardingField field : OnboardingField.REQUIRED) {
            if (!state.known(field)) {
                open++;
            }
        }
        for (OnboardingField field : OnboardingField.ASKED) {
            OnboardingState.Field entry = state.fields.get(field.wire());
            if (entry == null || (!entry.known() && entry.asked == 0 && !OnboardingState.CONSENT_NEEDED.equals(entry.status))) {
                open++;
            }
        }
        if (OnboardingState.CONSENT_OPEN.equals(state.consent)) {
            open++;
        }
        return Math.max(0, Math.min(open, OnboardingRules.MAX_QUESTIONS - state.questions));
    }

    /** Ist das Gespräch noch offen? Sonst 409. */
    static void requireOpen(OnboardingConversation onboarding) {
        if (!onboarding.getStatus().open()) {
            throw new OnboardingClosedException();
        }
    }

    static boolean summary(OnboardingConversation onboarding) {
        return onboarding.getStatus() == OnboardingStatus.SUMMARY;
    }
}
