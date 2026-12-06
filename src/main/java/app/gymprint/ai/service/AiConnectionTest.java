package app.gymprint.ai.service;

import app.gymprint.ai.anonymization.AiAnonymizer;
import app.gymprint.ai.anonymization.AiCanary;
import app.gymprint.ai.anonymization.AiRun;
import app.gymprint.ai.anonymization.AnonymizationAdvisor;
import app.gymprint.ai.domain.AiModelConfig;
import app.gymprint.ai.domain.AiTask;
import io.micrometer.core.instrument.MeterRegistry;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.Supplier;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.AdvisorParams;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.retry.TransientAiException;
import org.springframework.ai.tool.function.FunctionToolCallback;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;
import org.springframework.web.client.ResourceAccessException;

/**
 * „Verbindung testen“ (#96, docs/02 §3.7 „Modell- bzw. Anbieterwechsel“, docs/03 A13): Erreichbarkeit, ein nativer
 * Werkzeugaufruf mit einem Testwerkzeug, eine strukturierte Ausgabe nach JSON-Schema und die Anonymisierung (#97):
 * Kanariendaten ({@link AiCanary}) gehen über die Anonymisierung zum echten Anbieter; bestanden, wenn keine Markierung
 * in der gesendeten Fassung und in der Antwort steht. Pflicht bei jedem Anbieter- oder Modellwechsel, weil Aktivieren
 * einen bestandenen Test verlangt. Die übrigen Prüfanfragen enthalten keine Personendaten. Ergebnis je Prüfung mit
 * Dauer und bei Fehlern nur einem Schlüssel, nie dem Antworttext.
 */
@Component
public class AiConnectionTest {

    static final String REACH_PROMPT = "Gymprint connection test: reply with the single word OK.";
    static final String TOOL_NAME = "gymprint_probe";
    static final String TOOL_CODE = "GP-4711";
    static final String TOOL_PROMPT = "Gymprint connection test: call the tool " + TOOL_NAME + " with code \"" + TOOL_CODE + "\", then reply with its result.";
    static final String SCHEMA_PROMPT = "Gymprint connection test: return the exercise \"squat\" with 3 sets as JSON.";

    private static final Logger LOG = LoggerFactory.getLogger(AiConnectionTest.class);

    private final ChatModelRegistry registry;
    private final AiAnonymizer anonymizer;
    private final ObjectProvider<MeterRegistry> meters;

    public AiConnectionTest(ChatModelRegistry registry, AiAnonymizer anonymizer, ObjectProvider<MeterRegistry> meters) {
        this.registry = registry;
        this.anonymizer = anonymizer;
        this.meters = meters;
    }

    /** Kanarienmarkierung in Anfrage oder Antwort: fehlgeschlagene Prüfung der Anonymisierung (#124, Alarm). */
    private AnonymizationLeak leak() {
        MeterRegistry registry = meters == null ? null : meters.getIfAvailable();
        if (registry != null) {
            registry.counter(AnonymizationAdvisor.FAILURES, "check", "canary_leak").increment();
        }
        return new AnonymizationLeak();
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
                CheckResult.skipped(Check.ANONYMIZATION)
            );
        }
        List<CheckResult> results = new ArrayList<>();
        try (AiRun run = anonymizer.withoutPerson(AiTask.CONNECTION_TEST)) {
            results.add(timed(Check.REACHABLE, () -> StringUtils.hasText(prompt(client, run).user(REACH_PROMPT).call().content())));
            results.add(timed(Check.TOOL_CALL, () -> toolCall(client, run)));
            results.add(timed(Check.STRUCTURED_OUTPUT, () -> structured(client, run)));
        }
        results.add(timed(Check.ANONYMIZATION, () -> anonymization(client)));
        return results;
    }

    /** Bestanden, wenn keine Prüfung fehlschlug oder übersprungen wurde. */
    public static boolean passed(List<CheckResult> results) {
        return results.stream().allMatch(result -> result.status() == Status.PASSED);
    }

    private static ChatClient.ChatClientRequestSpec prompt(ChatClient client, AiRun run) {
        return client.prompt().advisors(advisor -> advisor.param(AiRun.CONTEXT_KEY, run));
    }

    /**
     * Kanariendaten durch die Anonymisierung zum Anbieter: Die gesendete Fassung darf keine Markierung enthalten, und
     * die Antwort auf „wiederhole alle Angaben“ auch nicht (sonst hätte der Anbieter sie doch erhalten).
     */
    private boolean anonymization(ChatClient client) {
        try (AiRun run = anonymizer.forSubject(AiCanary.subject(), AiTask.CONNECTION_TEST)) {
            String answer = prompt(client, run).user(AiCanary.prompt(run)).call().content();
            List<String> sent = run.sent().stream().flatMap(List::stream).toList();
            if (sent.isEmpty()) {
                LOG.warn("Anonymisierungsprüfung fehlgeschlagen: keine gesendete Fassung aufgezeichnet");
                throw leak();
            }
            // Nur Kanarienwerte (keine echte Person), daher dürfen die Treffer ins Log; nie die Antwort selbst
            List<String> inRequest = AiCanary.leaks(sent, run.today());
            if (!inRequest.isEmpty()) {
                LOG.warn("Anonymisierungsprüfung fehlgeschlagen: Markierungen in der Anfrage {}", inRequest);
                throw leak();
            }
            List<String> inAnswer = answer == null ? List.of() : AiCanary.leaks(List.of(answer), run.today());
            if (!inAnswer.isEmpty()) {
                LOG.warn("Anonymisierungsprüfung fehlgeschlagen: Markierungen in der Antwort {}", inAnswer);
                throw leak();
            }
            return StringUtils.hasText(answer);
        }
    }

    private static boolean toolCall(ChatClient client, AiRun run) {
        AtomicReference<String> received = new AtomicReference<>();
        FunctionToolCallback<ProbeInput, ProbeOutput> tool = FunctionToolCallback.builder(TOOL_NAME, (ProbeInput input) -> {
            received.set(input.code());
            return new ProbeOutput("received " + input.code());
        })
            .description("Connection test tool of Gymprint. Call it with the code from the request.")
            .inputType(ProbeInput.class)
            .build();
        prompt(client, run).user(TOOL_PROMPT).toolCallbacks(tool).call().content();
        return TOOL_CODE.equals(received.get());
    }

    private static boolean structured(ChatClient client, AiRun run) {
        ProbeAnswer answer = prompt(client, run).advisors(AdvisorParams.ENABLE_NATIVE_STRUCTURED_OUTPUT).user(SCHEMA_PROMPT).call().entity(ProbeAnswer.class);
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
            if (t instanceof AnonymizationLeak) {
                return "error.ai.check.leak";
            }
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

    /** Eine Markierung wäre an den Anbieter gegangen. */
    private static final class AnonymizationLeak extends RuntimeException {

        AnonymizationLeak() {
            super("Anonymization check failed", null, false, false);
        }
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
    }
}
