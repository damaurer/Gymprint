package app.gymprint.ai.service;

import app.gymprint.ai.domain.AiTask;
import app.gymprint.exercise.service.ExerciseService;
import app.gymprint.exercise.service.ExerciseSummaryDto;
import app.gymprint.exercise.service.LibraryMatcher;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import java.util.UUID;
import java.util.stream.Stream;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.AdvisorParams;
import org.springframework.ai.chat.client.ChatClientAttributes;
import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.ai.content.Media;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.stereotype.Service;
import tools.jackson.databind.json.JsonMapper;

/**
 * Trainingsplan vom Foto (ADR 0122): Die Person fotografiert im Chat einen Plan (Ausdruck, Handschrift, andere App),
 * das Modell des Chats liest ihn ({@link AiTask#PLAN_PHOTO}, ein Aufruf ohne Werkzeuge und ohne Agentenlauf) und der
 * Server ordnet jede Übung über ihre Namen der Bibliothek oder einer eigenen Übung der Person zu
 * ({@link ExerciseService#existing}). Das Ergebnis ist nur eine Vorschau: Angelegt wird der Plan erst, wenn die Person
 * sie im Client bestätigt, und zwar über den gewohnten Weg (lokal und Warteschlange). Wie bei der Geräteerkennung
 * (ADR 0109) kodiert {@link EquipmentPhotoImage} das Bild ohne Metadaten neu (hier mit {@link #MAX_EDGE} px, damit
 * Schrift lesbar bleibt); mit ihm geht nur die Sprache der Person hinaus. Gespeichert wird nichts.
 *
 * <p>Zählt nicht zum Tageskontingent des Chats (eigene Ratenbegrenzung {@code plan-photo}), die Kosten zählen als
 * {@code plan}. Kennzahl ohne Personenbezug: {@code gymprint.ai.plan_photo} (Dauer je Ausgang). Bild und Antwort nie
 * in Logs.
 */
@Service
public class PlanPhotoService {

    private static final Logger LOG = LoggerFactory.getLogger(PlanPhotoService.class);

    /** Lange Kante des gesendeten Bildes; Claude verkleinert größere Bilder ohnehin auf etwa diese Größe. */
    static final int MAX_EDGE = 1568;
    /** Höchstens so viele ähnliche Übungen als Alternativen je Übung. */
    static final int MAX_ALTERNATIVES = 3;

    /** Wie sicher die Zuordnung ist ({@code match}): gleicher Name, nur ähnlich oder gar keine. */
    static final String SAME = "same";
    static final String SIMILAR = "similar";
    static final String NONE = "none";

    /** Zugeordnete Übung, nur was der Client für die Vorschau braucht. */
    public record ExerciseRef(UUID id, String nameDe, String nameEn) {
        static ExerciseRef of(ExerciseSummaryDto dto) {
            return new ExerciseRef(dto.id(), dto.nameDe(), dto.nameEn());
        }
    }

    /** Ein Satz; Gewicht in kg mit einer Nachkommastelle. */
    public record SetDto(Integer reps, Double weightKg, Integer durationSeconds, Double distanceMeters) {}

    /**
     * Eine Übung vom Foto: {@code text} wie dort geschrieben, {@code exercise} die vorgeschlagene Zuordnung (fehlt bei
     * {@code none}), {@code alternatives} weitere ähnliche Übungen.
     */
    public record ExerciseDto(String text, List<SetDto> sets, Integer restSeconds, String match, ExerciseRef exercise, List<ExerciseRef> alternatives) {}

    public record PlanDto(String name, List<ExerciseDto> exercises) {}

    public record Result(List<PlanDto> plans) {}

    private final AiGateway gateway;
    private final ExerciseService exercises;
    private final JsonMapper json;
    private final ObjectProvider<MeterRegistry> meters;

    PlanPhotoService(AiGateway gateway, ExerciseService exercises, JsonMapper json, ObjectProvider<MeterRegistry> meters) {
        this.gateway = gateway;
        this.exercises = exercises;
        this.json = json;
        this.meters = meters;
    }

    /**
     * @param photo Foto, wie der Client es schickt (JPEG oder PNG)
     * @throws EquipmentPhotoImage.InvalidPhotoException kein lesbares Bild (400), bevor irgendetwas hinausgeht
     * @throws AiUnavailableException KI aus, Chat nicht eingerichtet, Anbieter gesperrt oder nicht erreichbar (503)
     */
    public Result read(UUID ownerId, byte[] photo) {
        long started = System.nanoTime();
        String outcome = "failed";
        try {
            List<PlanPhotoPrompt.Plan> plans;
            // Erst prüfen, ob die Person die KI nutzen darf, dann das Bild anfassen
            try (AiGateway.Client client = gateway.client(ownerId, AiTask.PLAN_PHOTO)) {
                byte[] clean;
                try {
                    clean = EquipmentPhotoImage.sanitize(photo, MAX_EDGE);
                } catch (EquipmentPhotoImage.InvalidPhotoException e) {
                    outcome = "invalid";
                    throw e;
                }
                Media image = client.run().image(clean);
                String output;
                try {
                    output = client
                        .prompt()
                        .system(PlanPhotoPrompt.system())
                        .user(user -> user.text(PlanPhotoPrompt.user(client.run().language())).media(image))
                        .options(ChatOptions.builder().maxTokens(8000).temperature(0.0))
                        .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
                        .advisors(advisor ->
                            advisor
                                .param(ChatClientAttributes.STRUCTURED_OUTPUT_SCHEMA.getKey(), PlanPhotoPrompt.schema(json))
                                .param(ChatClientAttributes.STRUCTURED_OUTPUT_NATIVE.getKey(), true)
                                .param(ChatClientAttributes.OUTPUT_FORMAT.getKey(), PlanPhotoPrompt.format())
                        )
                        .call()
                        .content();
                } catch (AiUnavailableException e) {
                    throw e;
                } catch (RuntimeException e) {
                    LOG.warn("Plan vom Foto fehlgeschlagen ({})", e.getClass().getSimpleName());
                    throw new AiUnavailableException(AiUnavailableException.Reason.PROVIDER_FAILING);
                }
                plans = PlanPhotoPrompt.parse(output, json);
            }
            // Abgleich erst nach dem Lauf: dafür geht nichts mehr hinaus
            LibraryMatcher library = plans.isEmpty() ? null : exercises.libraryMatcher();
            List<PlanDto> result = plans.stream().map(plan -> new PlanDto(plan.name(), plan.exercises().stream().map(exercise -> exercise(ownerId, library, exercise)).toList())).toList();
            outcome = result.isEmpty() ? "none" : "ok";
            return new Result(result);
        } catch (AiUnavailableException e) {
            outcome = e.reason() == AiUnavailableException.Reason.PROVIDER_FAILING ? "failed" : "unavailable";
            throw e;
        } finally {
            record(outcome, Duration.ofNanos(System.nanoTime() - started));
        }
    }

    /**
     * Ordnet über die Namen zu: gleicher Name oder Aliasname einer eigenen Übung, dann einer Übung für alle
     * ({@link LibraryMatcher#byNames}, über die ganze Bibliothek), sonst die ähnlichsten Übungen.
     */
    private ExerciseDto exercise(UUID ownerId, LibraryMatcher library, PlanPhotoPrompt.Exercise exercise) {
        List<String> names = Stream.of(exercise.nameDe(), exercise.nameEn(), exercise.text()).filter(Objects::nonNull).distinct().toList();
        ExerciseService.Matches matches = exercises.existing(ownerId, names);
        List<ExerciseRef> candidates = new ArrayList<>();
        matches.same().forEach(dto -> candidates.add(ExerciseRef.of(dto)));
        boolean same = !candidates.isEmpty();
        if (!same) {
            Optional<LibraryMatcher.Match> exact = library.byNames(names);
            exact.ifPresent(match -> candidates.add(new ExerciseRef(match.id(), match.nameDe(), match.nameEn())));
            same = exact.isPresent();
        }
        matches.similar().stream().map(ExerciseRef::of).filter(ref -> candidates.stream().noneMatch(known -> known.id().equals(ref.id()))).forEach(candidates::add);
        String kind = same ? SAME : candidates.isEmpty() ? NONE : SIMILAR;
        ExerciseRef chosen = candidates.isEmpty() ? null : candidates.getFirst();
        List<ExerciseRef> alternatives = candidates.size() <= 1 ? List.of() : List.copyOf(candidates.subList(1, Math.min(candidates.size(), MAX_ALTERNATIVES + 1)));
        List<SetDto> sets = exercise.sets().stream().map(set -> new SetDto(set.reps(), set.weightKg(), set.durationSeconds(), set.distanceMeters())).toList();
        return new ExerciseDto(exercise.text(), sets, exercise.restSeconds(), kind, chosen, alternatives);
    }

    private void record(String outcome, Duration duration) {
        MeterRegistry registry = meters.getIfAvailable();
        if (registry != null) {
            Timer.builder("gymprint.ai.plan_photo").tag("outcome", outcome).publishPercentiles(0.95).register(registry).record(duration);
        }
    }
}
