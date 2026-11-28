package app.gymprint.ai.service;

import app.gymprint.ai.repository.AgentRunStore;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Duration;
import java.time.Instant;
import java.util.HexFormat;
import java.util.List;
import java.util.Objects;
import java.util.regex.Pattern;
import org.springframework.stereotype.Service;
import tools.jackson.core.JacksonException;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Fremde Läufe für die Fehlersuche (#103, docs/03 Störungstabelle): die letzten Läufe aller Personen nur mit technischen
 * Angaben. Keine Nachrichten, Argumente, Ergebnisse, Namen oder E-Mail-Adressen; die Kennung ist ein kurzer Hash der
 * Lauf-ID (zum Wiederfinden in Protokollen, die nur IDs enthalten, nicht umkehrbar). Zum Nachstellen nutzt der
 * Administrator den eigenen Chat mit Debug-Ansicht.
 */
@Service
public class AgentRunAdminService {

    /** So viele Läufe zeigt die Liste. */
    public static final int LIMIT = 50;

    /** Fester Fehlercode eines Werkzeugergebnisses ({@code {"error": "too_few_exercises"}}); alles andere fällt weg. */
    private static final Pattern CODE = Pattern.compile("[a-z_]{1,40}");

    private final AgentRunStore runs;
    private final JsonMapper json;

    AgentRunAdminService(AgentRunStore runs, JsonMapper json) {
        this.runs = runs;
        this.json = json;
    }

    /**
     * Ein Lauf in der Liste.
     *
     * @param ref kurzer Hash der Lauf-ID (12 Hexzeichen)
     * @param purpose Aufgabe des Laufs, z. B. {@code chat}
     * @param tools Werkzeugnamen in der Reihenfolge der Aufrufe
     * @param toolErrors feste Fehlercodes fehlgeschlagener Aufrufe, z. B. Prüffehler der Planerzeugung
     *     ({@code too_few_exercises}) oder {@code unknown_reference}
     * @param durationMs vom Start bis zum Ende; {@code null}, solange er läuft oder wenn er nie gestartet ist
     */
    public record RunSummary(
        String ref,
        Instant queuedAt,
        String purpose,
        String status,
        String errorKey,
        int iterations,
        List<String> tools,
        List<String> toolErrors,
        Long queueWaitMs,
        Long durationMs,
        Integer firstTokenMs,
        long promptTokens,
        long completionTokens
    ) {}

    public List<RunSummary> recent() {
        return runs.recent(LIMIT).stream().map(this::summary).toList();
    }

    private RunSummary summary(AgentRunStore.RunMetadata run) {
        return new RunSummary(
            ref(run.runId().toString()),
            run.queuedAt(),
            run.task(),
            run.status(),
            run.errorKey(),
            run.iterations(),
            run.tools().stream().map(AgentRunStore.ToolCall::name).toList(),
            run.tools().stream().filter(call -> !call.success()).map(this::code).filter(Objects::nonNull).toList(),
            run.startedAt() == null ? null : Duration.between(run.queuedAt(), run.startedAt()).toMillis(),
            run.startedAt() == null || run.finishedAt() == null ? null : Duration.between(run.startedAt(), run.finishedAt()).toMillis(),
            run.firstTokenMs(),
            run.promptTokens(),
            run.completionTokens()
        );
    }

    /** Fehlercode eines fehlgeschlagenen Aufrufs; ohne erkennbaren Code {@code failed}. */
    private String code(AgentRunStore.ToolCall call) {
        if (call.outcome() != null && CODE.matcher(call.outcome()).matches()) {
            return call.outcome();
        }
        try {
            JsonNode node = call.result() == null ? null : json.readTree(call.result());
            JsonNode error = node == null || !node.isObject() ? null : node.get("error");
            if (error != null && error.isString() && CODE.matcher(error.asString()).matches()) {
                return error.asString();
            }
        } catch (JacksonException e) {
            // kein JSON: nur „failed“
        }
        return "failed";
    }

    static String ref(String id) {
        try {
            byte[] hash = MessageDigest.getInstance("SHA-256").digest(id.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(hash, 0, 6);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }
}
