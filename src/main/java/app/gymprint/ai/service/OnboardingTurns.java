package app.gymprint.ai.service;

import app.gymprint.ai.anonymization.AiRun;
import app.gymprint.ai.domain.OnboardingConversation;
import app.gymprint.ai.domain.OnboardingStatus;
import app.gymprint.ai.repository.OnboardingConversationRepository;
import app.gymprint.ai.service.OnboardingExtraction.Extraction;
import app.gymprint.ai.service.OnboardingExtraction.Finding;
import app.gymprint.profile.service.ProfileService;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.function.Consumer;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.ChatClientAttributes;
import org.springframework.ai.chat.client.AdvisorParams;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.stereotype.Component;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
import tools.jackson.databind.json.JsonMapper;

/**
 * Eine Antwort im Erstgespräch (#111, docs/02 §3.7.14), ausgeführt im Lauf aus {@link AgentRunService}:
 *
 * <ol>
 *   <li>Gesundheitsstellen deterministisch finden; ohne Einwilligung gehen sie nicht an das Modell, im Feldstand steht
 *       nur ihre Position („Einwilligung nötig“, FA-ONB-05).
 *   <li>Extraktion per JSON-Schema ({@link OnboardingExtraction}), ergänzt um die Erkennung ohne Modell; Gym und Übungen
 *       über die Suchen auflösen ({@link OnboardingResolver}).
 *   <li>Feste Regeln ({@link OnboardingRules}): übernehmen und den nächsten Schritt wählen; Stand speichern.
 *   <li>Frage vom Modell formulieren lassen (genau eine, sonst die feste Frage) oder die Zusammenfassung des Servers.
 * </ol>
 *
 * Protokolliert werden nur Arten von Fehlern, nie Inhalte (TNFA-05).
 */
@Component
class OnboardingTurns implements OnboardingRunner {

    private static final Logger LOG = LoggerFactory.getLogger(OnboardingTurns.class);

    /** Ereignis im Strom mit dem neuen Stand (Status, offene Frage); den ganzen Stand liest der Client über die API. */
    static final String EVENT = "onboarding";

    static final int MAX_QUESTION_CHARS = 300;

    private final OnboardingConversationRepository onboardings;
    private final OnboardingStore store;
    private final OnboardingTexts texts;
    private final OnboardingResolver resolver;
    private final OnboardingMetrics metrics;
    private final ProfileService profiles;
    private final JsonMapper json;
    private final TransactionTemplate tx;

    OnboardingTurns(
        OnboardingConversationRepository onboardings,
        OnboardingStore store,
        OnboardingTexts texts,
        OnboardingResolver resolver,
        OnboardingMetrics metrics,
        ProfileService profiles,
        JsonMapper json,
        PlatformTransactionManager transactions
    ) {
        this.onboardings = onboardings;
        this.store = store;
        this.texts = texts;
        this.resolver = resolver;
        this.metrics = metrics;
        this.profiles = profiles;
        this.json = json;
        this.tx = new TransactionTemplate(transactions);
    }

    /** Zähler eines Laufs. */
    private static final class Usage {

        int calls;
        long prompt;
        long completion;

        String text(ChatResponse response) {
            calls++;
            if (response == null) {
                return null;
            }
            if (response.getMetadata() != null && response.getMetadata().getUsage() != null) {
                Integer p = response.getMetadata().getUsage().getPromptTokens();
                Integer c = response.getMetadata().getUsage().getCompletionTokens();
                prompt += p == null ? 0 : p;
                completion += c == null ? 0 : c;
            }
            return response.getResult() == null || response.getResult().getOutput() == null ? null : response.getResult().getOutput().getText();
        }
    }

    @Override
    public Outcome run(RunChannel channel, AiGateway.Client client, Consumer<String> tokens) {
        UUID ownerId = channel.ownerId();
        Usage usage = new Usage();
        AiRun run = client.run();
        String language = run.language();
        Prepared prepared = tx.execute(status -> prepare(ownerId, channel.conversationId()));
        if (prepared == null) {
            return new Outcome(0, 0, 0);
        }
        OnboardingState state = prepared.state();
        OnboardingState.Turn turn = state.turn;
        List<String> notices = new ArrayList<>(state.notices);
        state.notices.clear();
        boolean inSummary = prepared.status() == OnboardingStatus.SUMMARY;
        boolean enough = false;
        String kind = turn == null ? OnboardingState.Turn.MESSAGE : turn.kind;
        switch (kind) {
            case OnboardingState.Turn.CONSENT_GRANTED -> {
                List<String> passages = tx.execute(status -> store.passages(ownerId, state));
                grantLimitations(state, passages);
                state.passages.clear();
                state.consent = OnboardingState.CONSENT_GRANTED;
                notices.add(texts.text(language, "onboarding.notice.consentGranted"));
            }
            case OnboardingState.Turn.CONSENT_DECLINED -> {
                tx.executeWithoutResult(status -> store.redact(ownerId, state));
                declineLimitations(state);
                notices.add(texts.text(language, "onboarding.notice.consentDeclined"));
            }
            default -> {
                String answer = prepared.answer();
                UUID messageId = turn == null || turn.messageId == null ? null : UUID.fromString(turn.messageId);
                Extraction extraction = extract(client, usage, state, answer, messageId, prepared.consent(), language, notices, ownerId);
                state.answers++;
                enough = OnboardingRules.apply(state, extraction, turn == null ? null : turn.chip, inSummary);
            }
        }
        OnboardingRules.Step step = OnboardingRules.next(state, enough, inSummary, prepared.repeated());
        if (step.summary() && !state.passages.isEmpty()) {
            // Einwilligung offen geblieben: Stellen schwärzen, Angabe nicht verwenden (FA-ONB-05)
            tx.executeWithoutResult(status -> store.redact(ownerId, state));
            declineLimitations(state);
            notices.add(texts.text(language, "onboarding.notice.consentLapsed"));
        }
        notices.addAll(texts.assumptions(language, step.assumed(), state));
        state.pending.chips = new ArrayList<>(texts.chips(language, step, state));
        state.turn = null;
        OnboardingStatus next = step.summary() ? OnboardingStatus.SUMMARY : OnboardingStatus.RUNNING;
        tx.executeWithoutResult(status -> {
            OnboardingConversation onboarding = onboardings.requireOwned(prepared.id(), ownerId);
            onboarding.changeStatus(next, null);
            store.save(onboarding, state);
        });
        if (step.summary() && !inSummary) {
            metrics.summary(state.questions);
        }
        StringBuilder text = new StringBuilder();
        for (String notice : notices) {
            text.append(notice).append(' ');
        }
        if (step.summary()) {
            if (!notices.isEmpty()) {
                text.append("\n\n");
            }
            text.append(texts.summary(language, state));
        } else if (!channel.cancelled()) {
            text.append(question(client, usage, step, state, language));
        }
        for (String word : ReplayChatModel.words(text.toString().strip())) {
            tokens.accept(word);
        }
        Map<String, Object> event = new LinkedHashMap<>();
        event.put("status", next.wire());
        event.put("kind", step.kind());
        if (step.field() != null) {
            event.put("field", step.field().wire());
        }
        channel.emit(EVENT, event, false);
        return new Outcome(usage.calls, usage.prompt, usage.completion);
    }

    /** Stand vor dem Lauf. */
    private record Prepared(UUID id, OnboardingStatus status, boolean repeated, OnboardingState state, String answer, boolean consent) {}

    private Prepared prepare(UUID ownerId, UUID conversationId) {
        OnboardingConversation onboarding = onboardings.findByOwnerIdAndConversationId(ownerId, conversationId).orElse(null);
        if (onboarding == null || !onboarding.getStatus().open()) {
            return null;
        }
        OnboardingState state = store.state(onboarding);
        String answer = state.turn == null || state.turn.messageId == null ? "" : store.content(ownerId, UUID.fromString(state.turn.messageId));
        return new Prepared(onboarding.getId(), onboarding.getStatus(), onboarding.isRepeated(), state, answer, profiles.healthConsent(ownerId));
    }

    // --- Extraktion -------------------------------------------------------------------------------------------------

    private Extraction extract(
        AiGateway.Client client,
        Usage usage,
        OnboardingState state,
        String answer,
        UUID messageId,
        boolean consent,
        String language,
        List<String> notices,
        UUID ownerId
    ) {
        List<int[]> passages = OnboardingExtraction.healthPassages(answer);
        // Ohne Einwilligung sieht das Modell die Gesundheitsstellen nicht
        String forModel = consent ? answer : OnboardingExtraction.withoutPassages(answer, passages);
        Extraction fromModel = Extraction.NONE;
        if (!forModel.isBlank()) {
            try {
                String topic = state.pending == null ? "open" : state.pending.kind + (state.pending.field == null ? "" : " " + state.pending.field);
                String output = usage.text(
                    client
                        .prompt()
                        .user(OnboardingExtraction.prompt(topic, client.run().text(forModel), language))
                        .options(ChatOptions.builder().maxTokens(800).temperature(0.0))
                        .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
                        .advisors(advisor ->
                            advisor
                                .param(ChatClientAttributes.STRUCTURED_OUTPUT_SCHEMA.getKey(), OnboardingExtraction.schema(json))
                                .param(ChatClientAttributes.STRUCTURED_OUTPUT_NATIVE.getKey(), true)
                                .param(ChatClientAttributes.OUTPUT_FORMAT.getKey(), OnboardingExtraction.format(language))
                        )
                        .call()
                        .chatResponse()
                );
                fromModel = OnboardingExtraction.parse(output == null ? null : client.run().restoreText(output), answer, json);
            } catch (RuntimeException e) {
                LOG.info("Erstgespräch: Antwort ohne Modell gelesen ({})", e.getClass().getSimpleName());
            }
        }
        // Auch die Erkennung ohne Modell liest ohne Einwilligung nur die Antwort ohne Gesundheitsstellen: „seit 5 Jahren
        // Knieschmerzen“ ist keine Trainingserfahrung, und verwendet werden darf die Stelle ohnehin nicht (FA-ONB-05)
        Extraction merged = fromModel.merge(OnboardingExtraction.fallback(forModel));
        if (merged.health() && merged.healthQuote() != null && consent) {
            int at = answer.toLowerCase(java.util.Locale.ROOT).indexOf(merged.healthQuote().toLowerCase(java.util.Locale.ROOT));
            if (at >= 0 && passages.stream().noneMatch(p -> p[0] <= at && p[1] >= at)) {
                passages.add(new int[] { at, at + merged.healthQuote().length() });
            }
        }
        Map<OnboardingField, Finding> findings = new EnumMap<>(OnboardingField.class);
        findings.putAll(merged.findings());
        Finding limitation = findings.remove(OnboardingField.LIMITATIONS);
        if (!passages.isEmpty() || limitation != null) {
            if (consent) {
                Set<String> areas = new LinkedHashSet<>();
                List<String> movements = new ArrayList<>();
                if (limitation != null && limitation.value() instanceof Map<?, ?> value) {
                    if (value.get("bodyAreas") instanceof List<?> list) {
                        list.forEach(area -> areas.add(String.valueOf(area)));
                    }
                    if (value.get("avoidedMovements") instanceof List<?> list) {
                        list.forEach(movement -> movements.add(String.valueOf(movement)));
                    }
                }
                List<String> quotes = new ArrayList<>();
                for (int[] passage : passages) {
                    String text = answer.substring(passage[0], passage[1]);
                    quotes.add(text);
                    areas.addAll(OnboardingExtraction.bodyAreas(text));
                }
                String quote = quotes.isEmpty() ? (limitation == null ? null : limitation.quote()) : String.join(" … ", quotes);
                findings.put(OnboardingField.LIMITATIONS, new Finding(limitationValue(List.copyOf(areas), movements, areas.isEmpty() ? quote : null), quote, 0.9));
                state.consent = OnboardingState.CONSENT_GRANTED;
            } else if (!passages.isEmpty() && messageId != null) {
                for (int[] passage : passages) {
                    state.passages.add(new OnboardingState.Passage(messageId.toString(), passage[0], passage[1]));
                }
                OnboardingState.Field field = state.field(OnboardingField.LIMITATIONS);
                field.value = null;
                field.quote = null;
                field.confidence = null;
                field.status = OnboardingState.CONSENT_NEEDED;
                if (OnboardingState.CONSENT_DECLINED.equals(state.consent)) {
                    // schon abgelehnt: gleich schwärzen und sagen, dass die Angabe nicht verwendet wird
                    tx.executeWithoutResult(status -> store.redact(ownerId, state));
                    declineLimitations(state);
                    notices.add(texts.text(language, "onboarding.notice.consentLapsed"));
                } else {
                    state.consent = OnboardingState.CONSENT_OPEN;
                }
            }
        }
        resolve(findings, ownerId, language);
        return new Extraction(findings, merged.weeklyMinutes(), merged.answer(), merged.enough(), merged.health(), null, merged.goals(), merged.notes());
    }

    private void resolve(Map<OnboardingField, Finding> findings, UUID ownerId, String language) {
        Finding gym = findings.get(OnboardingField.GYM);
        if (gym != null && gym.value() instanceof String text) {
            findings.put(OnboardingField.GYM, new Finding(resolver.gym(ownerId, text), gym.quote(), gym.confidence()));
        }
        Finding preferences = findings.get(OnboardingField.PREFERENCES);
        if (preferences != null && preferences.value() instanceof Map<?, ?> value) {
            OnboardingResolver.Resolved favorites = resolver.exercises(ownerId, value.get("favorites") instanceof List<?> list ? list : List.of(), language);
            OnboardingResolver.Resolved disliked = resolver.exercises(ownerId, value.get("disliked") instanceof List<?> list ? list : List.of(), language);
            Map<String, Object> resolved = new LinkedHashMap<>();
            resolved.put("favorites", favorites.found());
            resolved.put("disliked", disliked.found());
            List<String> unresolved = new ArrayList<>(favorites.unresolved());
            unresolved.addAll(disliked.unresolved());
            resolved.put("unresolved", unresolved);
            findings.put(OnboardingField.PREFERENCES, new Finding(resolved, preferences.quote(), preferences.confidence()));
        }
        Finding exclusions = findings.get(OnboardingField.EXCLUSIONS);
        if (exclusions != null && exclusions.value() instanceof List<?> names) {
            OnboardingResolver.Resolved resolved = resolver.exercises(ownerId, names, language);
            Map<String, Object> value = new LinkedHashMap<>();
            value.put("exercises", resolved.found());
            value.put("unresolved", resolved.unresolved());
            findings.put(OnboardingField.EXCLUSIONS, new Finding(value, exclusions.quote(), exclusions.confidence()));
        }
    }

    static Map<String, Object> limitationValue(List<String> areas, List<String> movements, String note) {
        Map<String, Object> value = new LinkedHashMap<>();
        value.put("bodyAreas", areas);
        value.put("avoidedMovements", movements);
        if (note != null) {
            value.put("note", note);
        }
        return value;
    }

    /** Einwilligung erteilt: Einschränkungen aus den vorgemerkten Stellen (Bereiche ohne Modell, sonst als Freitext). */
    static void grantLimitations(OnboardingState state, List<String> passages) {
        if (passages.isEmpty()) {
            OnboardingState.Field field = state.field(OnboardingField.LIMITATIONS);
            if (OnboardingState.CONSENT_NEEDED.equals(field.status)) {
                field.clear();
            }
            return;
        }
        Set<String> areas = new LinkedHashSet<>();
        passages.forEach(passage -> areas.addAll(OnboardingExtraction.bodyAreas(passage)));
        String quote = String.join(" … ", passages);
        state.field(OnboardingField.LIMITATIONS).set(limitationValue(List.copyOf(areas), List.of(), areas.isEmpty() ? quote : null), 0.9, quote, OnboardingState.RECOGNIZED);
    }

    /** Einwilligung abgelehnt oder offen geblieben: nichts verwenden, nicht erneut fragen. */
    static void declineLimitations(OnboardingState state) {
        state.passages.clear();
        state.consent = OnboardingState.CONSENT_DECLINED;
        OnboardingState.Field field = state.field(OnboardingField.LIMITATIONS);
        field.clear();
        field.changed = false;
        field.asked = Math.max(field.asked, OnboardingRules.MAX_ASKS);
    }

    // --- Frage formulieren ------------------------------------------------------------------------------------------

    /**
     * Frage zum Schritt: das Modell formuliert genau eine kurze Frage im Ton des Trainers (FA-ONB-03); ohne Modell,
     * bei leerer oder unpassender Antwort die feste Frage. Mehr als eine Frage wird nach der ersten abgeschnitten.
     */
    private String question(AiGateway.Client client, Usage usage, OnboardingRules.Step step, OnboardingState state, String language) {
        String fallback = texts.question(language, step, state);
        try {
            String output = usage.text(
                client
                    .prompt()
                    .user(questionPrompt(texts.topic(language, step, state), fallback, language))
                    .options(ChatOptions.builder().maxTokens(120).temperature(0.4))
                    .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
                    .call()
                    .chatResponse()
            );
            String checked = oneQuestion(output == null ? null : client.run().restoreText(output));
            return checked == null ? fallback : checked;
        } catch (RuntimeException e) {
            LOG.info("Erstgespräch: feste Frage verwendet ({})", e.getClass().getSimpleName());
            return fallback;
        }
    }

    static String questionPrompt(String topic, String example, String language) {
        boolean en = "en".equals(language);
        return (
            (en
                ? "Onboarding: phrase the question. You are a friendly personal trainer getting to know a new client. Write exactly one short question in English, at most two sentences, exactly one question mark, no list, no greeting. Do not repeat details about health or complaints. Topic: "
                : "Erstgespräch: Frage formulieren. Du bist ein freundlicher Personal Trainer und lernst eine neue Person kennen. Schreibe genau eine kurze Frage auf Deutsch, höchstens zwei Sätze, genau ein Fragezeichen, keine Liste, keine Begrüßung, du-Form. Wiederhole keine Angaben zu Gesundheit oder Beschwerden. Thema: ") +
            topic +
            (en ? "\nExample: " : "\nBeispiel: ") +
            example
        );
    }

    /** Genau eine Frage: bis zum ersten Fragezeichen, höchstens {@link #MAX_QUESTION_CHARS} Zeichen; sonst {@code null}. */
    static String oneQuestion(String output) {
        if (output == null) {
            return null;
        }
        String text = output.strip().replaceAll("\\s+", " ");
        int mark = text.indexOf('?');
        if (mark < 0) {
            return null;
        }
        String question = text.substring(0, mark + 1).strip();
        if (question.length() < 8 || question.length() > MAX_QUESTION_CHARS || question.startsWith("{") || question.contains("```")) {
            return null;
        }
        return question;
    }
}
