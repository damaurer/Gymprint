package app.gymprint.ai.service;

import app.gymprint.ai.anonymization.AiRun;
import app.gymprint.ai.domain.ToolInvocation;
import app.gymprint.ai.repository.ToolInvocationRepository;
import app.gymprint.ai.service.CoachPrompt.ToolMode;
import app.gymprint.ai.tool.CoachTool;
import app.gymprint.ai.tool.PlanRequests;
import app.gymprint.ai.tool.ToolModel;
import app.gymprint.ai.tool.ToolRunState;
import app.gymprint.ai.tool.ToolSession;
import app.gymprint.ai.tool.ToolRegistry;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.stream.Stream;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.AdvisorParams;
import org.springframework.ai.chat.client.ChatClientAttributes;
import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.ToolResponseMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.metadata.Usage;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.context.MessageSource;
import org.springframework.context.NoSuchMessageException;
import org.springframework.stereotype.Component;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import tools.jackson.core.JacksonException;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.SerializationFeature;
import tools.jackson.databind.json.JsonMapper;

/**
 * Agentenschleife des Trainers (#99, docs/02 §3.7.2).
 *
 * <ol>
 *   <li>Nachrichtenliste aus Systemprompt ({@link CoachPrompt}), gekürztem Verlauf und neuer Nachricht; der Verlauf wird
 *       vorne gekürzt, bis er ins Kontextbudget passt.
 *   <li>Bis zu {@code maxIterations} der Konfiguration: Antwort als Strom erzeugen, auf Werkzeugaufruf prüfen,
 *       ausführen, Ergebnis anhängen. Vor jeder weiteren Iteration prüft das Kontextbudget die Länge; die erste läuft
 *       immer, damit nie eine leere Antwort entsteht.
 *   <li>Doppelaufrufe (gleiches Werkzeug, gleiche Argumente): beim zweiten Mal ein Hinweis an das Modell statt der
 *       Ausführung, beim dritten Mal endet die Schleife mit der bisherigen Antwort.
 *   <li>Natives Tool-Calling über Spring AI ist der Standard; die Schleife führt selbst aus (Werkzeug-Advisor von Spring
 *       AI abgeschaltet), damit Zählung, Chips und Schutz greifen. Schreibt das Modell den Aufruf als Text, schaltet sie
 *       auf das Textprotokoll ({@link ToolCallText}) um.
 *   <li>Sichtbar wird nur Text ohne Aufrufmarkup; angefangene Markierungen hält der Strom zurück. Jeder Aufruf ergibt
 *       {@code tool_started}/{@code tool_finished} (Name, Anzeigetext, Erfolg) und einen {@link ToolInvocation}.
 *   <li>Planwünsche (#100): Verlangt die Nachricht genau einen neuen Plan, ruft die Schleife {@code generate_workout_plan}
 *       vor dem ersten Modellaufruf selbst auf ({@link PlanRequests}); {@code tool_finished} trägt dann {@code planId}.
 *   <li>Debug-Einträge (Rohantworten, Aufrufe, Ergebnisse, alle durch {@link AiRun#scrub}) gehen nur an den Lauf, nie
 *       zurück an das Modell.
 * </ol>
 */
@Component
class AgentLoop {

    private static final Logger LOG = LoggerFactory.getLogger(AgentLoop.class);

    /** Etwa vier Zeichen je Token, wie bei den Anbietern. */
    static final int CHARS_PER_TOKEN = 4;

    /** Werkzeug der Weiche für Planwünsche (#100). */
    static final String PLAN_TOOL = "generate_workout_plan";

    /**
     * Aufruf-ID des Aufrufs der Weiche: neun Zeichen aus Buchstaben und Ziffern, wie Mistral sie für {@code tool_call_id}
     * verlangt (andere Anbieter nehmen jede Zeichenkette).
     */
    static final String ROUTE_CALL_ID = "gpRoute01";

    private static final JsonMapper PLAIN = JsonMapper.builder().build();

    /**
     * Schlüssel, unter dem {@code spring-ai-anthropic} die Denkblöcke einer Antwort in den Metadaten der Nachricht führt
     * und beim nächsten Aufruf wieder sendet (#252, ADR 0108). Andere Anbieter setzen ihn nicht.
     */
    static final String PROVIDER_STATE = "anthropicThinkingContents";

    /** Metadaten des Teilstücks, mit dem {@code spring-ai-anthropic} einen Denkblock abschließt (Signatur bzw. geschwärzt). */
    static final String THINKING_SIGNATURE = "signature";

    static final String THINKING_REDACTED = "data";

    private final ToolRegistry registry;
    private final ToolInvocationRepository invocations;
    private final AgentRunProperties properties;
    private final MessageSource texts;
    private final JsonMapper json;
    private final JsonMapper canonical;
    private final TransactionTemplate tx;

    private final CoachQuota quota;

    AgentLoop(
        ToolRegistry registry,
        ToolInvocationRepository invocations,
        AgentRunProperties properties,
        MessageSource texts,
        JsonMapper json,
        PlatformTransactionManager transactions,
        CoachQuota quota
    ) {
        this.quota = quota;
        this.registry = registry;
        this.invocations = invocations;
        this.properties = properties;
        this.texts = texts;
        this.json = json;
        this.canonical = json.rebuild().enable(SerializationFeature.ORDER_MAP_ENTRIES_BY_KEYS).build();
        this.tx = new TransactionTemplate(transactions);
    }

    /** Sichtbarer Text für Kanal und Speicherung (zurückgeführt, ohne Markup). */
    interface Output {
        void visible(String text);
    }

    /** Wie die Schleife endete. */
    enum Stop {
        /** Antwort fertig (auch nach Budget, Höchstzahl oder Doppelaufruf). */
        DONE,
        CANCELLED,
        TIMEOUT,
    }

    /**
     * @param ending Abbruchgrund der Schleife bei {@link Stop#DONE}: {@code limit} (Kontextbudget oder Höchstzahl),
     *     {@code repeated} (Doppelaufruf), {@code invalid} (unbrauchbarer Aufruf); {@code null} bei regulärem Ende
     * @param trace Debug-Einträge (#103), leer ohne Debug
     */
    record Result(Stop stop, int iterations, long promptTokens, long completionTokens, ToolMode mode, List<Map<String, Object>> trace, String ending) {}

    /** Höchstlänge eines Werkzeugergebnisses in den Debug-Daten (#103: „gekürzte Ergebnisse“). */
    static final int DEBUG_RESULT_CHARS = 2_000;

    /** Höchstlänge anderer Debug-Einträge (Anfrage, rohe Ausgabe), damit ein Lauf die Zeile nicht sprengt. */
    static final int DEBUG_TEXT_CHARS = 40_000;

    /** Debug-Einträge {@code request} für alle gesendeten Fassungen eines Laufs (Rückfall ohne Ergebnis der Schleife). */
    static List<Map<String, Object>> requests(AiRun run) {
        List<Map<String, Object>> entries = new ArrayList<>();
        for (List<String> sent : run.sent()) {
            entries.add(requestEntry(0, sent));
        }
        return entries;
    }

    private static Map<String, Object> requestEntry(int iteration, List<String> sent) {
        Map<String, Object> entry = new LinkedHashMap<>();
        entry.put("iteration", iteration);
        entry.put("kind", "request");
        entry.put("label", "Anonymized request");
        // Schon die gesendete, anonymisierte Fassung (AnonymizationAdvisor); nie die Originale
        entry.put("content", shorten(String.join("\n\n---\n\n", sent), DEBUG_TEXT_CHARS));
        return entry;
    }

    static String shorten(String text, int max) {
        if (text == null) {
            return "";
        }
        return text.length() <= max ? text : text.substring(0, max) + "\n… [truncated, " + text.length() + " chars]";
    }

    /** Ein Schritt: Endtext, Werkzeugaufruf oder unbrauchbarer Textaufruf. */
    private record Step(Kind kind, String name, String arguments, String id, String text) {
        enum Kind {
            FINAL,
            TOOL,
            INVALID,
        }
    }

    /** Zustand eines Laufs der Schleife. */
    private final class State {

        final RunChannel channel;
        final AiGateway.Client client;
        final AiRun run;
        final Output out;
        final Instant deadline;
        final java.time.Clock clock;
        final List<Message> messages = new ArrayList<>();
        final List<Map<String, Object>> trace = new ArrayList<>();
        final Map<String, Integer> calls = new HashMap<>();
        final Map<String, ToolCallback> callbacks = new LinkedHashMap<>();
        final List<ToolCallback> callbackList;
        final AtomicBoolean timedOut = new AtomicBoolean();
        ToolMode mode = ToolMode.NATIVE;
        int iterations;
        long promptTokens;
        long completionTokens;
        boolean wrote;

        /**
         * Denkblöcke der letzten Antwort (nur Claude, #252): gehen mit dem Werkzeugaufruf unverändert zurück, sonst lehnt
         * das Modell die Fortsetzung ab oder denkt ohne seinen Gedankengang weiter.
         */
        Object providerState;

        /**
         * Je Denkblock der letzten Antwort die Zahl der Zeichen Text davor. Claude bindet jeden Block an alles, was vor ihm
         * steht; ohne die Reihenfolge lehnt es die Fortsetzung mit 400 ab ({@link AgentLoop#assistantTurn}).
         */
        List<Integer> thinkingOffsets = List.of();

        final String userMessage;

        /** Die Weiche hat schon einen Plan angelegt: weitere Planaufrufe dieses Laufs wären Dubletten. */
        boolean routedPlan;

        State(RunChannel channel, AiGateway.Client client, Output out, Instant deadline, java.time.Clock clock, String userMessage) {
            this.channel = channel;
            this.client = client;
            this.run = client.run();
            this.out = out;
            this.deadline = deadline;
            this.clock = clock;
            this.userMessage = userMessage;
            UUID ownerId = channel.ownerId();
            ToolSession session = new ToolSession(
                userMessage,
                structured(client, this),
                channel.messageId(),
                ToolRunState.create(),
                false,
                new ToolSession.Quota() {
                    @Override
                    public boolean reserve() {
                        return quota.reserve(ownerId, client.dailyQuota());
                    }

                    @Override
                    public void release() {
                        quota.release(ownerId);
                    }
                }
            );
            this.callbackList = client.tools(registry.callbacks(channel.ownerId(), run, session));
            callbackList.forEach(callback -> callbacks.put(callback.getToolDefinition().name(), callback));
        }

        /** Bisher in den Debug-Einträgen erfasste Anfragen ({@link AiRun#sentCount()}). */
        long requestsSeen;

        void trace(String kind, String label, String content) {
            trace(kind, label, content, Map.of());
        }

        /**
         * Debug-Eintrag (#103) der aktuellen Iteration; nur bei erlaubtem Debug. Vor einer rohen Ausgabe stehen die
         * seitdem gesendeten anonymisierten Anfragen. Inhalte gehen durch {@link AiRun#scrub}, Ergebnisse gekürzt.
         */
        void trace(String kind, String label, String content, Map<String, Object> extra) {
            if (!client.debugAllowed()) {
                return;
            }
            if ("completion".equals(kind)) {
                traceRequests();
            }
            Map<String, Object> entry = new LinkedHashMap<>();
            entry.put("iteration", iterations);
            entry.put("kind", kind);
            entry.put("label", label);
            entry.put("content", shorten(run.scrub(content), "tool_result".equals(kind) ? DEBUG_RESULT_CHARS : DEBUG_TEXT_CHARS));
            entry.putAll(extra);
            trace.add(entry);
        }

        private void traceRequests() {
            List<List<String>> sent = run.sent();
            long total = run.sentCount();
            int fresh = (int) Math.min(sent.size(), Math.max(0, total - requestsSeen));
            for (List<String> request : sent.subList(sent.size() - fresh, sent.size())) {
                trace.add(requestEntry(iterations, request));
            }
            requestsSeen = total;
        }

        /** Sichtbarer Text eines Schritts; zwischen zwei Schritten eine Leerzeile. */
        void show(String text) {
            if (text.isEmpty()) {
                return;
            }
            if (!wrote) {
                String before = channel.content();
                if (!before.isBlank() && !before.endsWith("\n\n")) {
                    out.visible(before.endsWith("\n") ? "\n" : "\n\n");
                }
                wrote = true;
            }
            out.visible(text);
        }
    }

    /** @param history Verlauf, älteste zuerst, mit der neuen Nachricht der Person am Ende */
    Result run(RunChannel channel, AiGateway.Client client, List<Message> history, Instant deadline, java.time.Clock clock, Output out) {
        Message last = history.isEmpty() ? null : history.getLast();
        String userMessage = last instanceof UserMessage user && user.getText() != null ? user.getText() : "";
        State state = new State(channel, client, out, deadline, clock, userMessage);
        List<CoachTool> tools = registry.tools();
        state.messages.add(new SystemMessage(CoachPrompt.system(state.run.language(), tools, state.mode)));
        state.messages.addAll(fit(state.messages.getFirst(), history, client.contextWindow()));
        int max = Math.max(1, client.maxIterations());
        int budget = budget(client.contextWindow());
        Stop stop = Stop.DONE;
        String ending = null;
        route(state);
        for (int iteration = 0; iteration < max; iteration++) {
            if (channel.cancelled()) {
                stop = Stop.CANCELLED;
                break;
            }
            int estimate = estimate(state.messages) + (state.mode == ToolMode.NATIVE ? schemaTokens(tools) : 0);
            if (iteration > 0 && estimate > budget) {
                state.trace("prompt_limit", "Prompt limit before iteration " + (iteration + 1), "Estimated " + estimate + " tokens exceed the budget of " + budget + ".");
                ending = "limit";
                break;
            }
            Step step = step(state, iteration);
            if (state.timedOut.get()) {
                stop = Stop.TIMEOUT;
                break;
            }
            if (channel.cancelled()) {
                stop = Stop.CANCELLED;
                break;
            }
            if (step.kind() == Step.Kind.FINAL) {
                ending = null;
                break;
            }
            if (step.kind() == Step.Kind.INVALID) {
                state.trace("invalid_tool_call", "Invalid tool call in iteration " + (iteration + 1), "The tool call could not be parsed.");
                ending = "invalid";
                break;
            }
            String signature = signature(step.name(), step.arguments());
            int previous = state.calls.getOrDefault(signature, 0);
            state.calls.put(signature, previous + 1);
            state.trace("tool_call", "Tool call in iteration " + (iteration + 1), step.name() + " " + step.arguments());
            if (previous >= 2) {
                ending = "repeated";
                break;
            }
            String result;
            if (previous == 1) {
                result = json.writeValueAsString(
                    Map.of(
                        "error",
                        "repeated_call",
                        "hint",
                        "You already called " + step.name() + " with the same arguments in this turn. Do not repeat it; use the earlier result or other arguments."
                    )
                );
                state.trace("tool_result", "Guard result for " + step.name(), result);
            } else if (state.routedPlan && PLAN_TOOL.equals(step.name())) {
                result = duplicatePlan(state, step);
            } else {
                result = execute(state, step);
            }
            appendExchange(state, step, result, iteration);
            ending = iteration == max - 1 ? "limit" : null;
        }
        if (stop == Stop.DONE && ending != null) {
            state.trace("stop", "Loop ended", ending);
            if ("invalid".equals(ending) || state.channel.content().isBlank()) {
                state.show(text("coach.agent." + ending, state.run.language()));
            }
        }
        return new Result(stop, state.iterations, state.promptTokens, state.completionTokens, state.mode, List.copyOf(state.trace), stop == Stop.DONE ? ending : null);
    }

    // --- Weiche für Planwünsche ------------------------------------------------------------------------------------

    /**
     * Deterministische Weiche (#100, docs/02 §3.7.3): Verlangt die neue Nachricht genau einen Plan, ruft die Schleife
     * {@code generate_workout_plan} mit der Nachricht als Ziel selbst auf, bevor das Modell antwortet. Das Modell fasst
     * danach nur noch zusammen; der Aufruf zählt nicht als Schritt, aber für die Erkennung von Wiederholungen.
     */
    private void route(State state) {
        if (state.channel.cancelled() || !state.callbacks.containsKey(PLAN_TOOL) || !PlanRequests.isPlanRequest(state.userMessage)) {
            return;
        }
        String goal = state.userMessage.strip();
        String arguments = json.writeValueAsString(Map.of("goal", goal.length() > 300 ? goal.substring(0, 300) : goal));
        Step step = new Step(Step.Kind.TOOL, PLAN_TOOL, arguments, ROUTE_CALL_ID, "");
        state.calls.merge(signature(step.name(), step.arguments()), 1, Integer::sum);
        state.trace("route", "Plan request routed", PLAN_TOOL + " " + arguments);
        String result = execute(state, step);
        state.routedPlan = success(result);
        appendExchange(state, step, result, 0);
    }

    /** Antwort auf einen weiteren Planaufruf, nachdem die Weiche den einen verlangten Plan schon angelegt hat. */
    private String duplicatePlan(State state, Step step) {
        String result = json.writeValueAsString(
            Map.of(
                "error",
                "plan_already_created",
                "hint",
                "The requested plan was already created and saved in this turn. Do not create another one; summarize the earlier result."
            )
        );
        state.trace("tool_result", "Guard result for " + step.name(), result);
        return result;
    }

    /** Planverweis eines Ergebnisses ({@code "planId": "P1"}) als ID für den Chip „Plan öffnen“ (nur für die Person). */
    private static Optional<UUID> planId(State state, String result) {
        try {
            JsonNode node = PLAIN.readTree(result);
            JsonNode planId = node == null ? null : node.get("planId");
            return planId != null && planId.isString() ? state.run.resolve(app.gymprint.ai.anonymization.ReferenceKind.PLAN, planId.asString()) : Optional.empty();
        } catch (JacksonException e) {
            return Optional.empty();
        }
    }

    /**
     * Modellaufruf für Werkzeuge (#100): im Lauf des Clients (Anonymisierung, Ausfallschutz), ohne Werkzeuge, mit
     * JSON-Schema als strukturierter Ausgabe; ohne Schema-Unterstützung des Anbieters hängt Spring AI den Formathinweis
     * an. Tokens zählen zum Lauf; abgebrochene oder abgelaufene Läufe rufen nicht mehr auf.
     */
    private static ToolModel structured(AiGateway.Client client, State state) {
        return request -> {
            if (state.channel.cancelled() || !state.clock.instant().isBefore(state.deadline)) {
                return Optional.empty();
            }
            long began = System.nanoTime();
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
                )
                .advisors(advisor -> {
                    if (request.usage() != null) {
                        advisor.param(app.gymprint.ai.domain.AiUsageKind.CONTEXT_KEY, request.usage());
                    }
                })
                .call()
                .chatResponse();
            if (response == null || response.getResult() == null || response.getResult().getOutput() == null) {
                return Optional.empty();
            }
            Usage usage = response.getMetadata() == null ? null : response.getMetadata().getUsage();
            long prompt = usage == null || usage.getPromptTokens() == null ? 0 : usage.getPromptTokens();
            long completion = usage == null || usage.getCompletionTokens() == null ? 0 : usage.getCompletionTokens();
            state.promptTokens += prompt;
            state.completionTokens += completion;
            String text = response.getResult().getOutput().getText();
            state.trace("completion", "Raw tool model completion", text == null ? "" : text, usageOf(prompt, completion, began, "structured"));
            return Optional.ofNullable(text);
        };
    }

    // --- Ein Modellaufruf -------------------------------------------------------------------------------------------

    /** Tokens, Dauer und Modus eines Modellaufrufs für die Debug-Daten. */
    private static Map<String, Object> usageOf(long prompt, long completion, long beganNanos, String mode) {
        Map<String, Object> usage = new LinkedHashMap<>();
        usage.put("mode", mode);
        usage.put("promptTokens", prompt);
        usage.put("completionTokens", completion);
        usage.put("durationMs", Duration.ofNanos(System.nanoTime() - beganNanos).toMillis());
        return usage;
    }

    /**
     * Ein Modellaufruf. Weist der Anbieter die zurückgegebenen Denkblöcke ab (400), folgt genau ein zweiter Versuch ohne
     * sie: das Modell verliert nur seinen Gedankengang, der Lauf nicht die Antwort.
     */
    private Step step(State state, int iteration) {
        try {
            return attempt(state, iteration);
        } catch (RuntimeException e) {
            if (state.wrote || state.channel.cancelled() || AiHttpErrors.rejectedStatus(e) != 400 || !dropProviderState(state)) {
                throw e;
            }
            LOG.warn("Agentenlauf {}: Anbieter lehnt die Denkblöcke ab (400), neuer Versuch ohne sie", state.channel.runId());
            state.trace("provider_state", "Thinking blocks rejected", "The provider rejected the request (400); retrying without earlier thinking blocks.");
            state.iterations--;
            return attempt(state, iteration);
        }
    }

    private Step attempt(State state, int iteration) {
        long began = System.nanoTime();
        state.iterations++;
        state.wrote = false;
        state.providerState = null;
        List<Integer> thinkingOffsets = new ArrayList<>();
        state.thinkingOffsets = thinkingOffsets;
        Duration remaining = Duration.between(state.clock.instant(), state.deadline);
        Mono<Void> timeout = Mono.delay(remaining.isNegative() ? Duration.ZERO : remaining).doOnNext(tick -> state.timedOut.set(true)).then();
        var request = state.client.prompt().messages(state.messages).advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false));
        if (state.mode == ToolMode.NATIVE) {
            request = request.toolCallbacks(state.callbackList);
        }
        Flux<ChatResponse> answer = request.stream().chatResponse().takeUntilOther(Mono.firstWithSignal(state.channel.stopSignal(), timeout));
        StreamingText text = new StreamingText(state.run::restoreText);
        StringBuilder generated = new StringBuilder();
        Map<String, AssistantMessage.ToolCall> nativeCalls = new LinkedHashMap<>();
        int emitted = 0;
        int toolAt = -1;
        // Ab hier wird nach einem Aufruf gesucht; davor liegt Text, der im nativen Modus zur Antwort gehört
        int scanFrom = 0;
        boolean endOfTurn = false;
        long prompt = 0;
        long completion = 0;
        try (Stream<ChatResponse> chunks = answer.toStream(1)) {
            for (ChatResponse chunk : (Iterable<ChatResponse>) chunks::iterator) {
                Usage usage = chunk.getMetadata() == null ? null : chunk.getMetadata().getUsage();
                if (usage != null) {
                    prompt = Math.max(prompt, usage.getPromptTokens() == null ? 0 : usage.getPromptTokens());
                    completion = Math.max(completion, usage.getCompletionTokens() == null ? 0 : usage.getCompletionTokens());
                }
                AssistantMessage output = chunk.getResult() == null ? null : chunk.getResult().getOutput();
                if (output == null) {
                    continue;
                }
                collect(nativeCalls, output.getToolCalls());
                Object providerState = output.getMetadata().get(PROVIDER_STATE);
                if (providerState != null) {
                    state.providerState = providerState;
                }
                if (output.getMetadata().containsKey(THINKING_SIGNATURE) || output.getMetadata().containsKey(THINKING_REDACTED)) {
                    thinkingOffsets.add(generated.length());
                }
                if (output.getText() != null) {
                    generated.append(output.getText());
                }
                String raw = generated.toString();
                if (toolAt < 0) {
                    int found = ToolCallText.toolStart(raw.substring(scanFrom));
                    toolAt = found < 0 ? -1 : scanFrom + found;
                }
                int imEnd = raw.indexOf(ToolCallText.IM_END);
                if (imEnd >= 0 && (toolAt < 0 || imEnd < toolAt)) {
                    endOfTurn = true;
                    break;
                }
                if (toolAt >= 0 && ToolCallText.complete(raw, toolAt)) {
                    if (state.mode == ToolMode.TEXT || knownCall(state, raw.substring(toolAt))) {
                        // Aufruf vollständig: der Rest der Antwort ist nicht für die Person
                        break;
                    }
                    // Natives Protokoll, aber ein Codeblock oder JSON ohne bekanntes Werkzeug: gehört zur Antwort,
                    // weiterlesen statt die Antwort abzuschneiden
                    toolAt = -1;
                    scanFrom = raw.length();
                }
                int limit = toolAt >= 0 ? toolAt : raw.isBlank() ? 0 : raw.length() - ToolCallText.pendingMarker(raw);
                if (limit > emitted) {
                    state.show(text.push(raw.substring(emitted, limit)));
                    emitted = limit;
                }
            }
        } finally {
            state.promptTokens += prompt;
            state.completionTokens += completion;
        }
        String raw = generated.toString();
        state.trace(
            "completion",
            "Raw completion " + (iteration + 1),
            nativeCalls.isEmpty() ? raw : raw + "\n[native tool_calls] " + nativeCalls.values().stream().map(call -> call.name() + " " + call.arguments()).toList(),
            usageOf(prompt, completion, began, state.mode.name().toLowerCase(java.util.Locale.ROOT))
        );
        if (!nativeCalls.isEmpty()) {
            finish(state, text, visible(raw, toolAt), emitted);
            AssistantMessage.ToolCall call = nativeCalls.values().iterator().next();
            return new Step(Step.Kind.TOOL, call.name(), call.arguments() == null || call.arguments().isBlank() ? "{}" : call.arguments(), call.id(), visible(raw, toolAt));
        }
        String visible = ToolCallText.beforeEndOfTurn(raw);
        if (toolAt < 0 || endOfTurn) {
            finish(state, text, visible, emitted);
            return new Step(Step.Kind.FINAL, null, null, null, visible);
        }
        Optional<ToolCallText.Call> call = ToolCallText.extract(raw, json);
        if (call.isPresent() && (state.mode == ToolMode.TEXT || state.callbacks.containsKey(call.get().name()))) {
            finish(state, text, raw.substring(0, toolAt), emitted);
            if (state.mode == ToolMode.NATIVE) {
                // Das Modell schreibt Aufrufe als Text: ab jetzt das Textprotokoll (Schemas und Format im Prompt)
                state.mode = ToolMode.TEXT;
                state.messages.set(0, new SystemMessage(CoachPrompt.system(state.run.language(), registry.tools(), ToolMode.TEXT)));
                // Neuer Systemprompt: frühere Denkblöcke gehören zu einem anderen Verlauf und würden abgelehnt (#252)
                dropProviderState(state);
                state.providerState = null;
                state.trace("tool_mode", "Tool mode", "No valid native tool call; falling back to the <tool_call> text protocol.");
            }
            return new Step(Step.Kind.TOOL, call.get().name(), call.get().arguments(), null, raw.substring(0, toolAt));
        }
        if (state.mode == ToolMode.TEXT) {
            finish(state, text, raw.substring(0, toolAt), emitted);
            return new Step(Step.Kind.INVALID, null, null, null, raw.substring(0, toolAt));
        }
        // Natives Protokoll, aber nur ein Codeblock oder JSON im Text: das ist die Antwort
        finish(state, text, visible, emitted);
        return new Step(Step.Kind.FINAL, null, null, null, visible);
    }

    /** Ein Textaufruf eines Werkzeugs dieses Laufs (Rückfall vom nativen Protokoll auf das Textprotokoll). */
    private boolean knownCall(State state, String text) {
        return ToolCallText.extract(text, json).map(call -> state.callbacks.containsKey(call.name())).orElse(false);
    }

    private static void finish(State state, StreamingText text, String visible, int emitted) {
        if (visible.length() > emitted) {
            state.show(text.push(visible.substring(emitted)));
        }
        state.show(text.flush());
    }

    private static String visible(String raw, int toolAt) {
        return toolAt < 0 ? ToolCallText.beforeEndOfTurn(raw) : raw.substring(0, toolAt);
    }

    /** Native Aufrufe aus Teilstücken; ein in Stücken gestreamter Aufruf wird über seine ID zusammengesetzt. */
    private static void collect(Map<String, AssistantMessage.ToolCall> calls, List<AssistantMessage.ToolCall> parts) {
        if (parts == null) {
            return;
        }
        for (AssistantMessage.ToolCall part : parts) {
            boolean anonymous = part.id() == null || part.id().isBlank();
            if (anonymous && (part.name() == null || part.name().isBlank()) && !calls.isEmpty()) {
                // Fortsetzung ohne ID und Name: Argumente gehören zum zuletzt begonnenen Aufruf
                String last = calls.keySet().stream().reduce((first, second) -> second).orElseThrow();
                AssistantMessage.ToolCall known = calls.get(last);
                calls.put(last, new AssistantMessage.ToolCall(known.id(), known.type(), known.name(), (known.arguments() == null ? "" : known.arguments()) + (part.arguments() == null ? "" : part.arguments())));
                continue;
            }
            String key = anonymous ? "#" + calls.size() : part.id();
            AssistantMessage.ToolCall known = calls.get(key);
            if (known == null) {
                calls.put(key, part);
            } else {
                String name = known.name() == null || known.name().isBlank() ? part.name() : known.name();
                String arguments = (known.arguments() == null ? "" : known.arguments()) + (part.arguments() == null ? "" : part.arguments());
                calls.put(key, new AssistantMessage.ToolCall(known.id(), known.type(), name, arguments));
            }
        }
    }

    // --- Werkzeuge ---------------------------------------------------------------------------------------------------

    private String execute(State state, Step step) {
        ToolCallback callback = state.callbacks.get(step.name());
        if (callback == null) {
            String result = json.writeValueAsString(Map.of("error", "unknown_tool", "message", "Available tools: " + String.join(", ", state.callbacks.keySet())));
            state.trace("tool_result", "Tool result for unknown tool", result);
            return result;
        }
        String label = text("coach.tool." + step.name(), state.run.language());
        state.channel.emit(RunEvent.TOOL_STARTED, Map.of("name", step.name(), "label", label), false);
        long started = System.nanoTime();
        String result;
        try {
            result = callback.call(step.arguments());
        } catch (RuntimeException e) {
            LOG.warn("Werkzeug {} in Lauf {} fehlgeschlagen ({})", step.name(), state.channel.runId(), e.getClass().getSimpleName());
            result = json.writeValueAsString(Map.of("error", "tool_failed"));
        }
        boolean success = success(result);
        int duration = (int) Math.min(Integer.MAX_VALUE, Duration.ofNanos(System.nanoTime() - started).toMillis());
        UUID planId = planId(state, result).orElse(null);
        String outcome = outcome(result);
        record(state, step, result, success, duration, planId, outcome);
        Map<String, Object> finished = new LinkedHashMap<>();
        finished.put("name", step.name());
        finished.put("label", outcome == null ? label : outcomeLabel(step.name(), outcome, label, state.run.language()));
        finished.put("success", success);
        if (outcome != null) {
            finished.put("outcome", outcome);
        }
        if (planId != null) {
            finished.put("planId", planId.toString());
        }
        state.channel.emit(RunEvent.TOOL_FINISHED, finished, false);
        state.trace("tool_result", "Tool result for " + step.name(), result);
        return result;
    }

    /**
     * Fester Ausgang eines Ergebnisses ({@code "outcome": "proposed"}, #102): klein, Buchstaben und Unterstrich, sonst
     * leer. Bestimmt den Text des Chips ({@code coach.tool.<name>_<outcome>}) und steht im Spiegel.
     */
    static String outcome(String result) {
        try {
            JsonNode node = PLAIN.readTree(result);
            JsonNode outcome = node == null || !node.isObject() ? null : node.get("outcome");
            return outcome != null && outcome.isString() && outcome.asString().matches("[a-z_]{1,40}") ? outcome.asString() : null;
        } catch (JacksonException e) {
            return null;
        }
    }

    /** Text des Chips für einen Ausgang; ohne eigenen Text der des Werkzeugs. */
    private String outcomeLabel(String tool, String outcome, String fallback, String language) {
        String text = texts.getMessage("coach.tool." + tool + "_" + outcome, null, "", java.util.Locale.forLanguageTag(language));
        return text == null || text.isBlank() ? fallback : text;
    }

    private void record(State state, Step step, String result, boolean success, int duration, UUID planId, String outcome) {
        try {
            tx.executeWithoutResult(status -> {
                ToolInvocation invocation = new ToolInvocation(UUID.randomUUID(), state.channel.ownerId(), state.channel.messageId(), step.name());
                // Argumente und Ergebnis so, wie das Modell sie sieht (Platzhalter statt IDs)
                invocation.record(step.arguments(), result, success, duration);
                invocation.target(planId);
                invocation.outcome(outcome);
                invocations.saveAndFlush(invocation);
            });
        } catch (RuntimeException e) {
            LOG.warn("Werkzeugaufruf in Lauf {} nicht gespeichert ({})", state.channel.runId(), e.getClass().getSimpleName());
        }
    }

    /** Erfolg, wenn das Ergebnis kein Fehlerobjekt {@code {"error": …}} ist. */
    static boolean success(String result) {
        try {
            JsonNode node = PLAIN.readTree(result);
            return !(node != null && node.isObject() && node.has("error"));
        } catch (JacksonException e) {
            return true;
        }
    }

    private void appendExchange(State state, Step step, String result, int iteration) {
        if (state.mode == ToolMode.TEXT) {
            String call = json.writeValueAsString(Map.of("name", step.name(), "arguments", tree(step.arguments())));
            state.messages.add(new AssistantMessage(ToolCallText.TOOL_OPEN + call + ToolCallText.TOOL_CLOSE));
            state.messages.add(new UserMessage(ToolCallText.RESULT_OPEN + "\n" + result + "\n" + ToolCallText.RESULT_CLOSE));
            return;
        }
        String id = step.id() == null || step.id().isBlank() ? "call" + iteration : step.id();
        AssistantMessage.ToolCall call = new AssistantMessage.ToolCall(id, "function", step.name(), step.arguments());
        state.messages.addAll(assistantTurn(step.text() == null ? "" : step.text(), state.providerState, state.thinkingOffsets, call));
        state.messages.add(ToolResponseMessage.builder().responses(List.of(new ToolResponseMessage.ToolResponse(id, step.name(), result))).build());
    }

    /**
     * Antwort des Modells mit Werkzeugaufruf, Text und Denkblöcke in der ursprünglichen Reihenfolge. {@code
     * spring-ai-anthropic} sendet je Nachricht erst den Text, dann alle Denkblöcke, dann die Aufrufe; Claude schreibt aber
     * meist erst den Denkblock und dann einen Satz („Ich schaue mir zuerst …“). Ein vertauschter Text gilt als geänderter
     * Verlauf und wird mit 400 abgelehnt. Deshalb beginnt vor jedem Text nach einem Denkblock eine neue Nachricht;
     * aufeinanderfolgende Nachrichten des Assistenten fasst die Messages-API zu einer zusammen.
     *
     * @param offsets je Denkblock die Zahl der Zeichen Text davor; passt die Anzahl nicht, stehen alle Blöcke vorn
     */
    static List<Message> assistantTurn(String text, Object providerState, List<Integer> offsets, AssistantMessage.ToolCall call) {
        List<Message> turn = new ArrayList<>();
        List<?> blocks = providerState instanceof List<?> list ? list : List.of();
        boolean known = offsets.size() == blocks.size();
        String segment = "";
        List<Object> thinking = new ArrayList<>();
        int from = 0;
        for (int i = 0; i < blocks.size(); i++) {
            int offset = known ? Math.clamp(offsets.get(i), from, text.length()) : 0;
            String before = text.substring(from, offset);
            if (!before.isBlank()) {
                if (!thinking.isEmpty()) {
                    turn.add(assistant(segment, thinking, List.of()));
                    thinking = new ArrayList<>();
                }
                segment = before;
                from = offset;
            }
            thinking.add(blocks.get(i));
        }
        String rest = text.substring(from);
        if (!thinking.isEmpty() && !rest.isBlank()) {
            turn.add(assistant(segment, thinking, List.of()));
            thinking = List.of();
            segment = rest;
        } else if (thinking.isEmpty()) {
            segment = rest;
        }
        turn.add(assistant(segment, thinking, List.of(call)));
        return turn;
    }

    private static AssistantMessage assistant(String text, List<?> thinking, List<AssistantMessage.ToolCall> calls) {
        return AssistantMessage.builder()
            .content(text)
            .properties(thinking.isEmpty() ? Map.of() : Map.of(PROVIDER_STATE, List.copyOf(thinking)))
            .toolCalls(calls)
            .build();
    }

    /** Entfernt alle Denkblöcke aus dem Verlauf des Laufs; {@code false}, wenn keine darin standen. */
    private static boolean dropProviderState(State state) {
        boolean changed = state.messages.stream().anyMatch(message -> message.getMetadata().containsKey(PROVIDER_STATE));
        List<Message> without = withoutProviderState(state.messages);
        state.messages.clear();
        state.messages.addAll(without);
        return changed;
    }

    /** Verlauf ohne Denkblöcke des Anbieters und ohne Nachrichten, die nur aus ihnen bestanden. */
    static List<Message> withoutProviderState(List<Message> messages) {
        return messages
            .stream()
            .map(AgentLoop::withoutProviderState)
            .filter(message -> !(message instanceof AssistantMessage assistant) || assistant.hasToolCalls() || !(assistant.getText() == null || assistant.getText().isBlank()))
            .collect(java.util.stream.Collectors.toCollection(ArrayList::new));
    }

    /** Nachricht ohne Denkblöcke des Anbieters. */
    private static Message withoutProviderState(Message message) {
        if (message instanceof AssistantMessage assistant && assistant.getMetadata().containsKey(PROVIDER_STATE)) {
            Map<String, Object> properties = new HashMap<>(assistant.getMetadata());
            properties.remove(PROVIDER_STATE);
            return AssistantMessage.builder().content(assistant.getText()).properties(properties).toolCalls(assistant.getToolCalls()).build();
        }
        return message;
    }

    private Object tree(String arguments) {
        try {
            return json.readTree(arguments);
        } catch (JacksonException e) {
            return Map.of();
        }
    }

    /** Werkzeug und Argumente mit sortierten Schlüsseln. */
    String signature(String name, String arguments) {
        try {
            JsonNode node = json.readTree(arguments == null || arguments.isBlank() ? "{}" : arguments);
            return name + ":" + canonical.writeValueAsString(canonical.treeToValue(node, Object.class));
        } catch (JacksonException e) {
            return name + ":" + arguments;
        }
    }

    // --- Kontextbudget -----------------------------------------------------------------------------------------------

    /** Platz für den Prompt: Kontextfenster abzüglich der Reserve für die Antwort, mindestens die Hälfte. */
    int budget(int contextWindow) {
        return Math.max(contextWindow / 2, contextWindow - properties.answerReserveTokens());
    }

    /** Verlauf von hinten, solange er mit dem Systemprompt ins Budget passt; die neue Nachricht bleibt immer. */
    private List<Message> fit(Message system, List<Message> history, int contextWindow) {
        int budget = budget(contextWindow);
        int used = tokens(system.getText()) + schemaTokens(registry.tools());
        List<Message> kept = new ArrayList<>();
        for (Message message : history.reversed()) {
            int size = tokens(message.getText());
            if (!kept.isEmpty() && used + size > budget) {
                break;
            }
            used += size;
            kept.addFirst(message);
        }
        return kept;
    }

    static int estimate(List<Message> messages) {
        int total = 0;
        for (Message message : messages) {
            total += tokens(ReplayChatModel.text(message));
            if (message instanceof AssistantMessage assistant) {
                for (AssistantMessage.ToolCall call : assistant.getToolCalls()) {
                    total += tokens(call.name()) + tokens(call.arguments());
                }
            }
        }
        return total;
    }

    private static int schemaTokens(List<CoachTool> tools) {
        return tools.stream().mapToInt(tool -> tokens(tool.description()) + tokens(tool.inputSchema())).sum();
    }

    static int tokens(String text) {
        return text == null ? 0 : (text.length() + CHARS_PER_TOKEN - 1) / CHARS_PER_TOKEN;
    }

    private String text(String key, String language) {
        try {
            return texts.getMessage(key, null, Locale.forLanguageTag(language));
        } catch (NoSuchMessageException e) {
            return key;
        }
    }
}
