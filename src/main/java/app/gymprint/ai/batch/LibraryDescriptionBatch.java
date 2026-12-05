package app.gymprint.ai.batch;

import app.gymprint.ai.service.DescriptionChecks;
import app.gymprint.ai.service.ExerciseDescriptionPrompt;
import app.gymprint.ai.service.ExerciseDescriptionPrompt.Facts;
import app.gymprint.ai.service.ExerciseDescriptionService;
import app.gymprint.exercise.domain.DescriptionGap;
import app.gymprint.exercise.domain.DescriptionLanguage;
import app.gymprint.exercise.domain.DescriptionOrigin;
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Duration;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.node.ObjectNode;

/**
 * Stapellauf für fehlende Beschreibungen des Grundbestands (#104, E-56, ADR 0077). Liest die Übungsdatei, übersetzt
 * vorhandene Texte in die fehlende Sprache bzw. verfasst beide aus Name und normierten Angaben und schreibt eine neue
 * Fassung derselben Datei. Prompt wie „Beschreibung generieren“ ({@link ExerciseDescriptionPrompt}), Modell über
 * {@link Model} (im Betrieb {@code AiGateway.withoutPerson}).
 *
 * <ul>
 *   <li><b>Fortsetzbar und idempotent:</b> Jedes Ergebnis steht sofort im Stand ({@code state}, eine JSON-Zeile je
 *       Übung mit Prüfsumme der Eingabe). Ein zweiter Lauf übernimmt passende Ergebnisse ohne Modellaufruf; Übungen
 *       mit beiden Texten fasst er nie an.
 *   <li><b>Prüfungen:</b> {@link DescriptionChecks}; schlägt eine fehl, ein zweiter Versuch, danach bleibt der Text leer
 *       und die Übung trägt {@code descriptionGap: pruefung}. „Unsicher“ ergibt {@code descriptionGap: unsicher}.
 *   <li><b>Ratenbegrenzung</b> (TNFA-03) über einen Mindestabstand zwischen zwei Aufrufen, <b>Token-Zählung</b> aus den
 *       Metadaten der Antworten, <b>Kostenschätzung</b> im Bericht.
 *   <li>wger-Einträge haben keine fremden Texte (E-55); sie bekommen wie alle ohne Text eigene Beschreibungen.
 * </ul>
 *
 * <p>Protokolliert werden nur Zählungen, nie Texte.
 */
public final class LibraryDescriptionBatch {

    private static final Logger LOG = LoggerFactory.getLogger(LibraryDescriptionBatch.class);

    private static final JsonMapper JSON = JsonMapper.builder().build();

    /** Geschätzte Antwortlänge in Tokens für die Schätzung ohne Aufruf. */
    static final int ESTIMATED_COMPLETION_TOKENS = 200;

    /** Höchstens so viele Beispiele im Bericht. */
    static final int REPORT_SAMPLES = 20;

    /** Antwort des Modells mit verbrauchten Tokens. */
    public record Answer(String text, long promptTokens, long completionTokens) {}

    /** Ein Aufruf ohne Werkzeuge. */
    @FunctionalInterface
    public interface Model {
        Answer call(String system, String user);
    }

    /** Wartet zwischen zwei Aufrufen (Tests ohne echte Pause). */
    @FunctionalInterface
    public interface Sleeper {
        void sleep(Duration duration) throws InterruptedException;
    }

    /**
     * @param limit höchstens so viele Übungen mit Modellaufruf in diesem Lauf (0 = alle), z. B. 20 für die Stichprobe
     * @param ratePerMinute höchstens so viele Aufrufe je Minute
     * @param estimate nur zählen und schätzen, kein Aufruf, nichts geschrieben außer dem Bericht
     */
    public record Options(
        Path input,
        Path output,
        Path state,
        Path report,
        int limit,
        int ratePerMinute,
        double priceInputPerMillion,
        double priceOutputPerMillion,
        boolean estimate,
        LocalDate today
    ) {}

    /** Ergebnis für eine Sprache. */
    record Text(String text, DescriptionOrigin origin) {}

    /** Ergebnis je Übung, wie es im Stand steht. */
    record Outcome(String slug, String hash, Text de, Text en, DescriptionGap gap, List<String> failed, long promptTokens, long completionTokens) {}

    /** Beispiel für den Bericht. */
    public record Sample(String slug, String name, String source, Outcome outcome) {}

    /** Zahlen eines Laufs. */
    public record Summary(
        int candidates,
        int processed,
        int reused,
        int remaining,
        int translated,
        int generated,
        int ambiguous,
        int failed,
        int calls,
        long promptTokens,
        long completionTokens,
        double cost,
        double estimatedCostAll,
        List<Sample> samples
    ) {}

    private final Model model;
    private final Sleeper sleeper;

    public LibraryDescriptionBatch(Model model, Sleeper sleeper) {
        this.model = model;
        this.sleeper = sleeper;
    }

    public Summary run(Options options) throws IOException, InterruptedException {
        ObjectNode root = LibraryJson.read(options.input());
        Map<String, Outcome> state = options.estimate() ? new LinkedHashMap<>() : readState(options.state());
        List<ObjectNode> candidates = new ArrayList<>();
        for (JsonNode node : root.path("exercises")) {
            if (node instanceof ObjectNode exercise && (text(exercise, "descriptionDe") == null || text(exercise, "descriptionEn") == null)) {
                candidates.add(exercise);
            }
        }
        Counter counter = new Counter();
        Duration gap = Duration.ofMillis(60_000L / Math.max(1, options.ratePerMinute()));
        List<Sample> samples = new ArrayList<>();
        double estimatedPrompt = 0;
        double estimatedCompletion = 0;
        try (BufferedWriter writer = options.estimate() ? null : appender(options.state())) {
            for (ObjectNode exercise : candidates) {
                String slug = text(exercise, "id");
                String hash = hash(exercise);
                Outcome known = state.get(slug);
                if (known != null && known.hash().equals(hash)) {
                    counter.reused++;
                    continue;
                }
                if (options.estimate()) {
                    for (String[] prompt : plannedPrompts(exercise)) {
                        estimatedPrompt += (prompt[0].length() + prompt[1].length()) / 4.0;
                        estimatedCompletion += ESTIMATED_COMPLETION_TOKENS;
                        counter.calls++;
                    }
                    counter.remaining++;
                    continue;
                }
                if (options.limit() > 0 && counter.processed >= options.limit()) {
                    counter.remaining++;
                    continue;
                }
                Work work = new Work(exercise);
                Outcome outcome = process(slug, hash, work, () -> {
                    long wait = lastCallHolder[0] + gap.toMillis() - System.currentTimeMillis();
                    if (wait > 0) {
                        sleeper.sleep(Duration.ofMillis(wait));
                    }
                    lastCallHolder[0] = System.currentTimeMillis();
                });
                writer.write(JSON.writeValueAsString(toJson(outcome)));
                writer.newLine();
                writer.flush();
                state.put(slug, outcome);
                counter.count(outcome);
                if (samples.size() < REPORT_SAMPLES) {
                    samples.add(new Sample(slug, text(exercise, "nameDe"), text(exercise, "source"), outcome));
                }
                if (counter.processed % 50 == 0) {
                    LOG.info("Description batch: {} of {} exercises processed", counter.processed, candidates.size());
                }
            }
        }
        double cost;
        double all;
        if (options.estimate()) {
            cost = 0;
            all = price(estimatedPrompt, estimatedCompletion, options);
            counter.promptTokens = Math.round(estimatedPrompt);
            counter.completionTokens = Math.round(estimatedCompletion);
        } else {
            cost = price(counter.promptTokens, counter.completionTokens, options);
            all = counter.processed == 0 ? 0 : cost + cost / counter.processed * counter.remaining;
            int applied = apply(root, state, options.today());
            if (applied > 0 || !options.output().equals(options.input())) {
                LibraryJson.write(options.output(), root);
            }
        }
        Summary summary = new Summary(
            candidates.size(),
            counter.processed,
            counter.reused,
            counter.remaining,
            counter.translated,
            counter.generated,
            counter.ambiguous,
            counter.failed,
            counter.calls,
            counter.promptTokens,
            counter.completionTokens,
            cost,
            all,
            List.copyOf(samples)
        );
        if (options.report() != null) {
            Path parent = options.report().toAbsolutePath().getParent();
            if (parent != null) {
                Files.createDirectories(parent);
            }
            Files.writeString(options.report(), LibraryDescriptionReport.markdown(summary, options), StandardCharsets.UTF_8);
        }
        LOG.info(
            "Description batch finished: {} candidates, {} processed, {} reused, {} remaining, {} calls, {} prompt and {} completion tokens",
            summary.candidates(),
            summary.processed(),
            summary.reused(),
            summary.remaining(),
            summary.calls(),
            summary.promptTokens(),
            summary.completionTokens()
        );
        return summary;
    }

    /** Zeitpunkt des letzten Aufrufs über alle Übungen eines Laufs. */
    private final long[] lastCallHolder = { 0 };

    @FunctionalInterface
    private interface Throttle {
        void before() throws InterruptedException;
    }

    /** Was einer Übung fehlt und woraus es entsteht. */
    private static final class Work {

        final String descriptionDe;
        final String descriptionEn;
        final Facts factsDe;
        final Facts factsEn;
        final String trackingType;

        Work(ObjectNode exercise) {
            descriptionDe = text(exercise, "descriptionDe");
            descriptionEn = text(exercise, "descriptionEn");
            String nameDe = text(exercise, "nameDe");
            String nameEn = text(exercise, "nameEn");
            List<String> muscles = new ArrayList<>();
            exercise.path("muscleGroups").forEach(muscle -> muscles.add(muscle.asString()));
            String equipment = text(exercise, "equipment");
            String pattern = text(exercise, "movementPattern");
            trackingType = text(exercise, "trackingType");
            Boolean unilateral = exercise.path("unilateral").asBoolean(false);
            factsDe = new Facts(nameDe, nameEn, muscles, equipment, pattern, trackingType, unilateral);
            factsEn = new Facts(nameEn, nameDe, muscles, equipment, pattern, trackingType, unilateral);
        }

        Facts facts(DescriptionLanguage language) {
            return language == DescriptionLanguage.DE ? factsDe : factsEn;
        }
    }

    /** Ergebnis eines Versuchs mit höchstens zwei Aufrufen. */
    private record Attempt(String text, boolean unsure, List<String> failed, long promptTokens, long completionTokens, int calls) {}

    private Outcome process(String slug, String hash, Work work, Throttle throttle) throws InterruptedException {
        long prompt = 0;
        long completion = 0;
        Text de = null;
        Text en = null;
        DescriptionGap gap = null;
        List<String> failed = List.of();
        if (work.descriptionDe != null || work.descriptionEn != null) {
            DescriptionLanguage target = work.descriptionDe == null ? DescriptionLanguage.DE : DescriptionLanguage.EN;
            String template = target == DescriptionLanguage.DE ? work.descriptionEn : work.descriptionDe;
            Attempt attempt = attempt(target, ExerciseDescriptionPrompt.translate(work.facts(target), template, target), work.trackingType, throttle);
            prompt += attempt.promptTokens();
            completion += attempt.completionTokens();
            calls += attempt.calls();
            if (attempt.text() != null) {
                Text text = new Text(attempt.text(), DescriptionOrigin.TRANSLATED);
                de = target == DescriptionLanguage.DE ? text : null;
                en = target == DescriptionLanguage.EN ? text : null;
            } else {
                gap = attempt.unsure() ? DescriptionGap.AMBIGUOUS : DescriptionGap.CHECKS_FAILED;
                failed = attempt.failed();
            }
        } else {
            Attempt german = attempt(DescriptionLanguage.DE, ExerciseDescriptionPrompt.generate(work.factsDe, DescriptionLanguage.DE), work.trackingType, throttle);
            prompt += german.promptTokens();
            completion += german.completionTokens();
            calls += german.calls();
            if (german.text() == null) {
                gap = german.unsure() ? DescriptionGap.AMBIGUOUS : DescriptionGap.CHECKS_FAILED;
                failed = german.failed();
            } else {
                de = new Text(german.text(), DescriptionOrigin.GENERATED);
                Attempt english = attempt(
                    DescriptionLanguage.EN,
                    ExerciseDescriptionPrompt.translate(work.factsEn, german.text(), DescriptionLanguage.EN),
                    work.trackingType,
                    throttle
                );
                prompt += english.promptTokens();
                completion += english.completionTokens();
                calls += english.calls();
                if (english.text() != null) {
                    en = new Text(english.text(), DescriptionOrigin.GENERATED);
                } else {
                    gap = english.unsure() ? DescriptionGap.AMBIGUOUS : DescriptionGap.CHECKS_FAILED;
                    failed = english.failed();
                }
            }
        }
        return new Outcome(slug, hash, de, en, gap, failed, prompt, completion);
    }

    /** Aufrufe dieses Laufs (für die Zählung). */
    private int calls;

    private Attempt attempt(DescriptionLanguage language, String user, String trackingType, Throttle throttle) throws InterruptedException {
        String system = ExerciseDescriptionPrompt.system(language);
        long prompt = 0;
        long completion = 0;
        List<String> failed = List.of();
        for (int round = 1; round <= 2; round++) {
            throttle.before();
            Answer answer = model.call(system, user);
            prompt += answer.promptTokens();
            completion += answer.completionTokens();
            if (ExerciseDescriptionPrompt.unsure(answer.text())) {
                return new Attempt(null, true, List.of(), prompt, completion, round);
            }
            String text = ExerciseDescriptionService.clean(answer.text());
            failed = DescriptionChecks.failures(text, language, trackingType);
            if (failed.isEmpty()) {
                return new Attempt(text, false, List.of(), prompt, completion, round);
            }
        }
        return new Attempt(null, false, failed, prompt, completion, 2);
    }

    /** Aufrufe, die die Übung bräuchte (ohne zweiten Versuch), für die Schätzung. */
    private static List<String[]> plannedPrompts(ObjectNode exercise) {
        Work work = new Work(exercise);
        List<String[]> prompts = new ArrayList<>();
        if (work.descriptionDe != null || work.descriptionEn != null) {
            DescriptionLanguage target = work.descriptionDe == null ? DescriptionLanguage.DE : DescriptionLanguage.EN;
            String template = target == DescriptionLanguage.DE ? work.descriptionEn : work.descriptionDe;
            prompts.add(new String[] { ExerciseDescriptionPrompt.system(target), ExerciseDescriptionPrompt.translate(work.facts(target), template, target) });
        } else {
            prompts.add(new String[] { ExerciseDescriptionPrompt.system(DescriptionLanguage.DE), ExerciseDescriptionPrompt.generate(work.factsDe, DescriptionLanguage.DE) });
            String placeholder = "x".repeat(ExerciseDescriptionPrompt.TARGET_LENGTH);
            prompts.add(new String[] { ExerciseDescriptionPrompt.system(DescriptionLanguage.EN), ExerciseDescriptionPrompt.translate(work.factsEn, placeholder, DescriptionLanguage.EN) });
        }
        return prompts;
    }

    /** Ergebnisse aus dem Stand in die Datei; Fassung = heutiges Datum, wenn sich etwas ändert. */
    static int apply(ObjectNode root, Map<String, Outcome> state, LocalDate today) {
        int applied = 0;
        for (JsonNode node : root.path("exercises")) {
            if (!(node instanceof ObjectNode exercise)) {
                continue;
            }
            Outcome outcome = state.get(text(exercise, "id"));
            if (outcome == null || !outcome.hash().equals(hash(exercise))) {
                continue;
            }
            boolean changed = false;
            changed |= set(exercise, "descriptionDe", outcome.de(), today);
            changed |= set(exercise, "descriptionEn", outcome.en(), today);
            String gap = outcome.gap() == null ? null : outcome.gap().fileValue();
            if (gap != null && !gap.equals(text(exercise, "descriptionGap"))) {
                exercise.put("descriptionGap", gap);
                changed = true;
            } else if (gap == null && exercise.has("descriptionGap") && text(exercise, "descriptionDe") != null && text(exercise, "descriptionEn") != null) {
                // Lücke eines früheren Laufs (z. B. vor einer neuen Prompt-Fassung) ist geschlossen
                exercise.remove("descriptionGap");
                changed = true;
            }
            if (changed) {
                applied++;
            }
        }
        if (applied > 0) {
            root.put("version", today.toString());
        }
        return applied;
    }

    private static boolean set(ObjectNode exercise, String field, Text text, LocalDate today) {
        if (text == null || text(exercise, field) != null) {
            return false;
        }
        exercise.put(field, text.text());
        exercise.put(field + "Source", text.origin().fileValue());
        exercise.put(field + "Date", today.toString());
        return true;
    }

    /** Prüfsumme der Eingabe einer Übung: Name, normierte Angaben, vorhandene Texte und Prompt-Fassung. */
    static String hash(ObjectNode exercise) {
        StringBuilder input = new StringBuilder(PROMPT_VERSION);
        for (String field : List.of("id", "nameDe", "nameEn", "equipment", "movementPattern", "trackingType", "unilateral", "muscleGroups")) {
            input.append('\u0000').append(exercise.path(field).toString());
        }
        // Eigene Ergebnisse ändern die Eingabe nicht: nur Texte aus der Quelle zählen
        for (String field : List.of("descriptionDe", "descriptionEn")) {
            String source = text(exercise, field + "Source");
            boolean own = source != null && !DescriptionOrigin.SOURCE.fileValue().equals(source);
            String text = own ? null : text(exercise, field);
            input.append('\u0000').append(text == null ? "" : text);
        }
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(input.toString().getBytes(StandardCharsets.UTF_8))).substring(0, 16);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    /** Fassung von Prompt und Prüfungen; neue Fassung = neuer Lauf für alle Übungen ohne Ergebnis. */
    static final String PROMPT_VERSION = "1";

    private static double price(double promptTokens, double completionTokens, Options options) {
        return promptTokens / 1_000_000 * options.priceInputPerMillion() + completionTokens / 1_000_000 * options.priceOutputPerMillion();
    }

    private static Map<String, Outcome> readState(Path file) throws IOException {
        Map<String, Outcome> state = new LinkedHashMap<>();
        if (file == null || !Files.exists(file)) {
            return state;
        }
        for (String line : Files.readAllLines(file, StandardCharsets.UTF_8)) {
            if (line.isBlank()) {
                continue;
            }
            try {
                Outcome outcome = fromJson(JSON.readTree(line));
                state.put(outcome.slug(), outcome);
            } catch (RuntimeException e) {
                // Unvollständige letzte Zeile nach einem Abbruch: diese Übung läuft erneut
                LOG.info("Description batch: skipped an unreadable state line");
            }
        }
        return state;
    }

    private static BufferedWriter appender(Path file) throws IOException {
        Path parent = file.toAbsolutePath().getParent();
        if (parent != null) {
            Files.createDirectories(parent);
        }
        return Files.newBufferedWriter(file, StandardCharsets.UTF_8, StandardOpenOption.CREATE, StandardOpenOption.APPEND);
    }

    private static ObjectNode toJson(Outcome outcome) {
        ObjectNode node = JSON.createObjectNode();
        node.put("slug", outcome.slug());
        node.put("hash", outcome.hash());
        if (outcome.de() != null) {
            node.put("de", outcome.de().text());
            node.put("deSource", outcome.de().origin().fileValue());
        }
        if (outcome.en() != null) {
            node.put("en", outcome.en().text());
            node.put("enSource", outcome.en().origin().fileValue());
        }
        if (outcome.gap() != null) {
            node.put("gap", outcome.gap().fileValue());
        }
        if (!outcome.failed().isEmpty()) {
            node.putPOJO("failed", outcome.failed());
        }
        node.put("promptTokens", outcome.promptTokens());
        node.put("completionTokens", outcome.completionTokens());
        return node;
    }

    private static Outcome fromJson(JsonNode node) {
        List<String> failed = new ArrayList<>();
        node.path("failed").forEach(item -> failed.add(item.asString()));
        return new Outcome(
            node.path("slug").asString(),
            node.path("hash").asString(),
            textOf(node, "de"),
            textOf(node, "en"),
            node.hasNonNull("gap") ? DescriptionGap.ofFile(node.path("gap").asString()) : null,
            List.copyOf(failed),
            node.path("promptTokens").asLong(0),
            node.path("completionTokens").asLong(0)
        );
    }

    private static Text textOf(JsonNode node, String language) {
        if (!node.hasNonNull(language)) {
            return null;
        }
        return new Text(node.path(language).asString(), DescriptionOrigin.ofFile(node.path(language + "Source").asString()));
    }

    static String text(JsonNode node, String field) {
        JsonNode value = node.get(field);
        if (value == null || value.isNull()) {
            return null;
        }
        String text = value.asString().strip();
        return text.isEmpty() ? null : text;
    }

    private final class Counter {

        int processed;
        int reused;
        int remaining;
        int translated;
        int generated;
        int ambiguous;
        int failed;
        int calls;
        long promptTokens;
        long completionTokens;

        void count(Outcome outcome) {
            processed++;
            calls = LibraryDescriptionBatch.this.calls;
            promptTokens += outcome.promptTokens();
            completionTokens += outcome.completionTokens();
            boolean generatedText = (outcome.de() != null && outcome.de().origin() == DescriptionOrigin.GENERATED) || (outcome.en() != null && outcome.en().origin() == DescriptionOrigin.GENERATED);
            if (outcome.gap() == DescriptionGap.AMBIGUOUS) {
                ambiguous++;
            } else if (outcome.gap() == DescriptionGap.CHECKS_FAILED) {
                failed++;
            } else if (generatedText) {
                generated++;
            } else {
                translated++;
            }
        }
    }
}
