package app.gymprint.ai.service;

import app.gymprint.ai.domain.AiModelConfig;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.Supplier;
import org.springframework.ai.chat.client.AdvisorParams;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.retry.TransientAiException;
import org.springframework.ai.tool.function.FunctionToolCallback;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;
import org.springframework.web.client.ResourceAccessException;

/**
 * „Verbindung testen“ (#96, docs/02 §3.7 „Modell- bzw. Anbieterwechsel“, docs/03 A13): Erreichbarkeit, ein nativer
 * Werkzeugaufruf mit einem Testwerkzeug, eine strukturierte Ausgabe nach JSON-Schema und die Anonymisierung (ab #97,
 * bis dahin {@link Status#PENDING}). Die Prüfanfragen enthalten keine Personendaten. Ergebnis je Prüfung mit Dauer und
 * bei Fehlern nur einem Schlüssel, nie dem Antworttext.
 */
@Component
public class AiConnectionTest {

    static final String REACH_PROMPT = "Gymprint connection test: reply with the single word OK.";
    static final String TOOL_NAME = "gymprint_probe";
    static final String TOOL_CODE = "GP-4711";
    static final String TOOL_PROMPT = "Gymprint connection test: call the tool " + TOOL_NAME + " with code \"" + TOOL_CODE + "\", then reply with its result.";
    static final String SCHEMA_PROMPT = "Gymprint connection test: return the exercise \"squat\" with 3 sets as JSON.";

    private final ChatModelRegistry registry;

    AiConnectionTest(ChatModelRegistry registry) {
        this.registry = registry;
    }

    /** Führt alle Prüfungen aus; eine fehlgeschlagene hält die folgenden nicht auf. */
    public List<CheckResult> run(AiModelConfig config) {
        ChatClient client;
        try {
            client = registry.forTest(config);
        } catch (AiConfigurationException | AiUnavailableException e) {
            String key = e.getErrorKey().equals("error.ai.unavailable") ? "error.ai.providerBlocked" : e.getErrorKey();
            return List.of(
                CheckResult.failed(Check.REACHABLE, Duration.ZERO, key),
                CheckResult.skipped(Check.TOOL_CALL),
                CheckResult.skipped(Check.STRUCTURED_OUTPUT),
                CheckResult.pending(Check.ANONYMIZATION)
            );
        }
        List<CheckResult> results = new ArrayList<>();
        results.add(timed(Check.REACHABLE, () -> StringUtils.hasText(client.prompt().user(REACH_PROMPT).call().content())));
        results.add(timed(Check.TOOL_CALL, () -> toolCall(client)));
        results.add(timed(Check.STRUCTURED_OUTPUT, () -> structured(client)));
        // Anonymisierung folgt mit #97 (AiRequestAdvisor); bis dahin sind nur Aufzeichnungen erlaubt
        results.add(CheckResult.pending(Check.ANONYMIZATION));
        return results;
    }

    /** Bestanden, wenn keine Prüfung fehlschlug oder übersprungen wurde; ausstehende (ab #97) zählen nicht. */
    public static boolean passed(List<CheckResult> results) {
        return results.stream().allMatch(result -> result.status() == Status.PASSED || result.status() == Status.PENDING);
    }

    private static boolean toolCall(ChatClient client) {
        AtomicReference<String> received = new AtomicReference<>();
        FunctionToolCallback<ProbeInput, ProbeOutput> tool = FunctionToolCallback.builder(TOOL_NAME, (ProbeInput input) -> {
            received.set(input.code());
            return new ProbeOutput("received " + input.code());
        })
            .description("Connection test tool of Gymprint. Call it with the code from the request.")
            .inputType(ProbeInput.class)
            .build();
        client.prompt().user(TOOL_PROMPT).toolCallbacks(tool).call().content();
        return TOOL_CODE.equals(received.get());
    }

    private static boolean structured(ChatClient client) {
        ProbeAnswer answer = client.prompt().advisors(AdvisorParams.ENABLE_NATIVE_STRUCTURED_OUTPUT).user(SCHEMA_PROMPT).call().entity(ProbeAnswer.class);
        return answer != null && StringUtils.hasText(answer.exercise()) && answer.sets() == 3;
    }

    private static CheckResult timed(Check check, Supplier<Boolean> probe) {
        long start = System.nanoTime();
        try {
            boolean ok = probe.get();
            Duration took = Duration.ofNanos(System.nanoTime() - start);
            return ok ? CheckResult.passed(check, took) : CheckResult.failed(check, took, "error.ai.check.unexpected");
        } catch (RuntimeException e) {
            return CheckResult.failed(check, Duration.ofNanos(System.nanoTime() - start), errorKey(e));
        }
    }

    /** Fehlerart ohne Inhalt der Antwort. */
    static String errorKey(Throwable error) {
        for (Throwable t = error; t != null; t = t.getCause()) {
            if (t instanceof AiHttpErrors.ProviderRejected rejected) {
                return rejected.status() == 401 || rejected.status() == 403 ? "error.ai.check.unauthorized" : "error.ai.check.rejected";
            }
            if (t instanceof TransientAiException) {
                return "error.ai.check.unavailable";
            }
            if (t instanceof ResourceAccessException) {
                return "error.ai.check.unreachable";
            }
            if (t instanceof AiUnavailableException) {
                return "error.ai.check.unavailable";
            }
        }
        return "error.ai.check.failed";
    }

    record ProbeInput(String code) {}

    record ProbeOutput(String result) {}

    record ProbeAnswer(String exercise, int sets) {}

    /** Die Prüfungen in fester Reihenfolge. */
    public enum Check implements app.gymprint.exercise.domain.WireValue {
        REACHABLE,
        TOOL_CALL,
        STRUCTURED_OUTPUT,
        ANONYMIZATION,
    }

    public enum Status implements app.gymprint.exercise.domain.WireValue {
        PASSED,
        FAILED,
        /** Nicht ausgeführt, weil eine Voraussetzung fehlte. */
        SKIPPED,
        /** Prüfung folgt mit einer späteren Aufgabe (Anonymisierung, #97). */
        PENDING,
    }

    /**
     * Ergebnis einer Prüfung.
     *
     * @param errorKey Übersetzungsschlüssel des Fehlers, sonst {@code null}
     */
    public record CheckResult(Check check, Status status, long durationMs, String errorKey) {
        static CheckResult passed(Check check, Duration took) {
            return new CheckResult(check, Status.PASSED, took.toMillis(), null);
        }

        static CheckResult failed(Check check, Duration took, String errorKey) {
            return new CheckResult(check, Status.FAILED, took.toMillis(), errorKey);
        }

        static CheckResult skipped(Check check) {
            return new CheckResult(check, Status.SKIPPED, 0, null);
        }

        static CheckResult pending(Check check) {
            return new CheckResult(check, Status.PENDING, 0, null);
        }
    }
}
