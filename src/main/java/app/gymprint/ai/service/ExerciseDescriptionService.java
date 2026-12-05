package app.gymprint.ai.service;

import app.gymprint.ai.domain.AiTask;
import app.gymprint.exercise.domain.DescriptionLanguage;
import app.gymprint.exercise.domain.Equipment;
import app.gymprint.exercise.domain.MuscleGroup;
import app.gymprint.exercise.domain.WireValue;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Locale;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.AdvisorParams;
import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.stereotype.Service;

/**
 * „Beschreibung generieren“ im Formular eigener Übungen (#102, FA-EXER-08, docs/02 §3.7.7): ein kurzer Aufruf ohne
 * Werkzeuge über {@link AiGateway} (Zugriffsprüfung, Anonymisierung), der zum Tageskontingent zählt. Prompt und Stil
 * teilt er mit dem Stapellauf für den Grundbestand (#104, {@link ExerciseDescriptionPrompt}). Das Ergebnis ist
 * ein Vorschlag; gespeichert wird nichts, die Person übernimmt oder verwirft ihn im Formular.
 */
@Service
public class ExerciseDescriptionService {

    private static final Logger LOG = LoggerFactory.getLogger(ExerciseDescriptionService.class);

    public static final int MAX_DESCRIPTION = 1000;

    private final AiGateway gateway;
    private final CoachQuota quota;
    private final Clock clock;

    ExerciseDescriptionService(AiGateway gateway, CoachQuota quota, Clock clock) {
        this.gateway = gateway;
        this.quota = quota;
        this.clock = clock;
    }

    /**
     * Angaben aus dem Formular; normierte Werte im Wire-Format, unbekannte entfallen.
     *
     * @param language Sprache der Beschreibung ({@code de} oder {@code en})
     */
    public record Request(String name, List<String> muscleGroups, String equipment, String language) {}

    /**
     * @throws AiUnavailableException Trainer aus, nicht eingerichtet oder Anbieter nicht erreichbar (503)
     * @throws CoachQuotaExceededException Tageskontingent aufgebraucht (429)
     */
    public String describe(UUID ownerId, Request request) {
        DescriptionLanguage language = "en".equals(request.language()) ? DescriptionLanguage.EN : DescriptionLanguage.DE;
        try (AiGateway.Client client = gateway.client(ownerId, AiTask.EXERCISE_DESCRIPTION)) {
            if (!quota.reserve(ownerId, client.dailyQuota())) {
                Instant reset = quota.resetAt(ownerId);
                throw new CoachQuotaExceededException(reset, Duration.between(clock.instant(), reset).toSeconds());
            }
            String text;
            try {
                text = client
                    .prompt()
                    .system(ExerciseDescriptionPrompt.system(language))
                    .user(user(request, language))
                    .options(ChatOptions.builder().maxTokens(300).temperature(0.4))
                    .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
                    .call()
                    .content();
            } catch (AiUnavailableException e) {
                throw e;
            } catch (RuntimeException e) {
                LOG.warn("Beschreibung generieren fehlgeschlagen ({})", e.getClass().getSimpleName());
                throw new AiUnavailableException(AiUnavailableException.Reason.PROVIDER_FAILING);
            }
            String description = clean(text);
            if (description.isEmpty() || ExerciseDescriptionPrompt.unsure(description)) {
                throw new AiUnavailableException(AiUnavailableException.Reason.PROVIDER_FAILING);
            }
            return description;
        }
    }

    /** Prompt wie im Stapellauf für den Grundbestand (#104, {@link ExerciseDescriptionPrompt}). */
    private static String user(Request request, DescriptionLanguage language) {
        List<String> muscles = known(request.muscleGroups(), MuscleGroup.class);
        String equipment = known(request.equipment() == null ? List.of() : List.of(request.equipment()), Equipment.class).stream().findFirst().orElse(null);
        return ExerciseDescriptionPrompt.generate(new ExerciseDescriptionPrompt.Facts(request.name(), null, muscles, equipment, null, null, null), language);
    }

    private static <E extends Enum<E> & WireValue> List<String> known(List<String> values, Class<E> type) {
        if (values == null) {
            return List.of();
        }
        return values
            .stream()
            .filter(value -> value != null && java.util.Arrays.stream(type.getEnumConstants()).anyMatch(constant -> constant.wire().equals(value.toLowerCase(Locale.ROOT))))
            .map(value -> value.toLowerCase(Locale.ROOT))
            .limit(8)
            .toList();
    }

    /** Ohne Markdown-Zeichen am Zeilenanfang, Leerraum zusammengefasst, höchstens {@link #MAX_DESCRIPTION} Zeichen. */
    public static String clean(String text) {
        if (text == null) {
            return "";
        }
        String plain = text.replaceAll("(?m)^\\s*(#+|[-*]|\\d+\\.)\\s+", "").replaceAll("\\*\\*|__|`", "").replaceAll("\\s+", " ").strip();
        if (plain.length() <= MAX_DESCRIPTION) {
            return plain;
        }
        String cut = plain.substring(0, MAX_DESCRIPTION);
        int end = cut.lastIndexOf(". ");
        return (end > MAX_DESCRIPTION / 2 ? cut.substring(0, end + 1) : cut).strip();
    }
}
