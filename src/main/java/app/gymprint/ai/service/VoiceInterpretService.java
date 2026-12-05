package app.gymprint.ai.service;

import app.gymprint.ai.domain.AiTask;
import app.gymprint.ai.tool.ExerciseRefs;
import app.gymprint.exercise.service.ExerciseSummaryDto;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.AdvisorParams;
import org.springframework.ai.chat.client.ChatClientAttributes;
import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.stereotype.Service;
import tools.jackson.databind.json.JsonMapper;

/**
 * Befehlsauswertung durch das Sprachmodell (#113, docs/02 §4.3a Stufe 3, ADR 0086): ein kurzer Aufruf ohne Werkzeuge
 * und ohne Agentenlauf über {@link AiGateway} mit der Aufgabe {@link AiTask#VOICE_COMMAND} (Zweck „Sprachbefehle“,
 * E-31). Der Server ergänzt die Übung (Name und Slug-ID bzw. Platzhalter) und schickt alles durch die Anonymisierung.
 * Ergebnis ist genau eine Absicht; gespeichert wird nichts. Zählt nicht zum Tageskontingent des Chats (eigene
 * Ratenbegrenzung {@code voice-interpret}). Kennzahlen ohne Personenbezug: {@code gymprint.voice.interpret}
 * (Dauer je Ausgang, p95) und {@code gymprint.voice.intents} (Absicht). Inhalte nie in Logs.
 */
@Service
public class VoiceInterpretService {

    private static final Logger LOG = LoggerFactory.getLogger(VoiceInterpretService.class);

    private final AiGateway gateway;
    private final ExerciseRefs exercises;
    private final JsonMapper json;
    private final ObjectProvider<MeterRegistry> meters;

    VoiceInterpretService(AiGateway gateway, ExerciseRefs exercises, JsonMapper json, ObjectProvider<MeterRegistry> meters) {
        this.gateway = gateway;
        this.exercises = exercises;
        this.json = json;
        this.meters = meters;
    }

    /**
     * Zusammenhang aus dem Training, wie der Client ihn anzeigt; Werte je Feld des Satzes ({@code weightKg},
     * {@code reps}, …), andere Felder entfallen.
     *
     * @param text erkannter Text, der den Vorfilter passiert hat
     * @param exerciseId aktuelle Übung (nur, wenn die Person sie sehen darf)
     */
    public record Request(
        String text,
        String language,
        UUID exerciseId,
        String trackingType,
        Integer setNumber,
        Integer setCount,
        String side,
        Map<String, Double> target,
        Map<String, Double> shown,
        Map<String, Double> last,
        String unit,
        List<String> equipmentNames,
        Boolean resting,
        Integer restSeconds,
        Boolean expectsAnswer
    ) {}

    /**
     * @throws AiUnavailableException Trainer aus, Zweck nicht eingerichtet, Anbieter gesperrt oder nicht erreichbar
     *     (503); der Client wertet dann mit den Grundbefehlen aus
     */
    public VoiceInterpretation interpret(UUID ownerId, Request request) {
        long started = System.nanoTime();
        String outcome = "failed";
        try (AiGateway.Client client = gateway.client(ownerId, AiTask.VOICE_COMMAND)) {
            String output;
            try {
                output = client
                    .prompt()
                    .system(VoiceCommandPrompt.system())
                    .user(VoiceCommandPrompt.user(request, exercise(request.exerciseId(), ownerId, client), client.run().text(request.text())))
                    .options(ChatOptions.builder().maxTokens(160).temperature(0.0))
                    .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
                    .advisors(advisor ->
                        advisor
                            .param(ChatClientAttributes.STRUCTURED_OUTPUT_SCHEMA.getKey(), VoiceCommandPrompt.schema(json))
                            .param(ChatClientAttributes.STRUCTURED_OUTPUT_NATIVE.getKey(), true)
                            .param(ChatClientAttributes.OUTPUT_FORMAT.getKey(), VoiceCommandPrompt.format())
                    )
                    .call()
                    .content();
            } catch (AiUnavailableException e) {
                throw e;
            } catch (RuntimeException e) {
                LOG.warn("Befehlsauswertung fehlgeschlagen ({})", e.getClass().getSimpleName());
                throw new AiUnavailableException(AiUnavailableException.Reason.PROVIDER_FAILING);
            }
            VoiceInterpretation result = VoiceCommandPrompt.parse(output == null ? null : client.run().restoreText(output), json);
            outcome = "ok";
            count(result.intent());
            return result;
        } catch (AiUnavailableException e) {
            outcome = e.reason() == AiUnavailableException.Reason.PROVIDER_FAILING ? "failed" : "unavailable";
            throw e;
        } finally {
            record(outcome, Duration.ofNanos(System.nanoTime() - started));
        }
    }

    /** Übung für das Modell: Name und Slug-ID, eigene Übungen nur als Platzhalter; fremde oder unbekannte entfallen. */
    private String exercise(UUID exerciseId, UUID ownerId, AiGateway.Client client) {
        if (exerciseId == null) {
            return null;
        }
        ExerciseSummaryDto exercise = exercises.visible(List.of(exerciseId), ownerId).get(exerciseId);
        if (exercise == null) {
            return null;
        }
        String id = exercises.id(exercise, client.run());
        boolean own = !id.equals(exercise.slug());
        return own ? id : ExerciseRefs.name(exercise, client.run().language()) + " (" + id + ")";
    }

    private void record(String outcome, Duration duration) {
        MeterRegistry registry = meters.getIfAvailable();
        if (registry != null) {
            Timer.builder("gymprint.voice.interpret").tag("outcome", outcome).publishPercentiles(0.95).register(registry).record(duration);
        }
    }

    private void count(String intent) {
        MeterRegistry registry = meters.getIfAvailable();
        if (registry != null) {
            Counter.builder("gymprint.voice.intents").tag("intent", intent).register(registry).increment();
        }
    }
}
