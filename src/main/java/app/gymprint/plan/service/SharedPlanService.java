package app.gymprint.plan.service;

import app.gymprint.exercise.service.ExerciseService;
import app.gymprint.exercise.service.ExerciseService.ExerciseNames;
import app.gymprint.plan.domain.PlanOrigin;
import app.gymprint.plan.domain.WorkoutPlan;
import app.gymprint.plan.repository.PlanStore;
import app.gymprint.plan.repository.PlanStore.SharedRef;
import app.gymprint.plan.repository.WorkoutPlanRepository;
import app.gymprint.sync.service.SyncChangeKind;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Clock;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.regex.Pattern;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.core.JacksonException;
import tools.jackson.core.type.TypeReference;
import tools.jackson.databind.json.JsonMapper;

/**
 * Geteilte Pläne öffnen (#62, FA-PLAN-08, ADR 0036): Vorschau und Übernahme über das Token aus dem Link. Beides
 * verlangt eine Anmeldung (E-06). Unbekannte, abgelaufene und widerrufene Tokens ergeben dieselbe neutrale Antwort
 * ({@link SharedPlanErrors#unavailable()}); nichts in der Antwort verrät, wer geteilt hat, außer dem Hinweis, den die
 * Person selbst geschrieben hat.
 */
@Service
public class SharedPlanService {

    /** Base64url, mindestens 128 Bit (22 Zeichen); länger erlaubt, damit Geräte später stärkere Tokens erzeugen können. */
    private static final Pattern TOKEN = Pattern.compile("[A-Za-z0-9_-]{22,128}");
    private static final TypeReference<Map<String, Object>> MAP = new TypeReference<>() {};

    private final PlanStore store;
    private final WorkoutPlanRepository plans;
    private final PlanSyncHandler handler;
    private final PlanCodec codec;
    private final ExerciseService exercises;
    private final JsonMapper json;
    private final Clock clock;

    public SharedPlanService(
        PlanStore store,
        WorkoutPlanRepository plans,
        PlanSyncHandler handler,
        PlanCodec codec,
        ExerciseService exercises,
        JsonMapper json,
        Clock clock
    ) {
        this.store = store;
        this.plans = plans;
        this.handler = handler;
        this.codec = codec;
        this.exercises = exercises;
        this.json = json;
        this.clock = clock;
    }

    /** Vorschau: Name, Beschreibung, Tags, Dauer, Hinweis und Übungen mit Namen und Sätzen. */
    public record PreviewDto(
        String name,
        String description,
        List<String> tags,
        Integer estimatedDurationSeconds,
        String note,
        List<Map<String, Object>> exercises
    ) {}

    /** Ergebnis der Übernahme: die ID der eigenen Kopie. */
    public record AcceptedDto(UUID planId) {}

    @Transactional(readOnly = true)
    @SuppressWarnings("unchecked")
    public PreviewDto preview(String token) {
        SharedRef shared = usable(token);
        Map<String, Object> snapshot = read(shared.snapshot());
        Map<String, Object> own = ownExercises(snapshot);
        List<Map<String, Object>> items = (List<Map<String, Object>>) snapshot.getOrDefault("exercises", List.of());
        Set<UUID> publicIds = new LinkedHashSet<>();
        for (Map<String, Object> item : items) {
            String id = String.valueOf(item.get("exerciseId"));
            if (!own.containsKey(id)) {
                publicIds.add(UUID.fromString(id));
            }
        }
        Map<UUID, ExerciseNames> names = exercises.publicNames(publicIds);
        List<Map<String, Object>> preview = new ArrayList<>();
        for (Map<String, Object> item : items) {
            Map<String, Object> exercise = new LinkedHashMap<>(item);
            // IDs der Planübungen und Gruppen bleiben beim Teilenden; die Vorschau braucht sie nicht
            exercise.remove("id");
            String exerciseId = String.valueOf(item.get("exerciseId"));
            if (own.get(exerciseId) instanceof Map<?, ?> definition) {
                exercise.put("nameDe", definition.get("nameDe"));
                exercise.put("nameEn", definition.get("nameEn"));
                exercise.put("defaultTrackingType", definition.get("defaultTrackingType"));
                exercise.put("own", true);
                // Eine eigene Übung des Teilenden bekommt bei der Übernahme ohnehin eine neue ID
                exercise.remove("exerciseId");
            } else {
                ExerciseNames name = names.get(UUID.fromString(exerciseId));
                exercise.put("nameDe", name == null ? null : name.nameDe());
                exercise.put("nameEn", name == null ? null : name.nameEn());
                exercise.put("defaultTrackingType", name == null ? null : name.defaultTrackingType());
                exercise.put("own", false);
            }
            preview.add(exercise);
        }
        return new PreviewDto(
            (String) snapshot.get("name"),
            (String) snapshot.get("description"),
            (List<String>) snapshot.getOrDefault("tags", List.of()),
            snapshot.get("estimatedDurationSeconds") instanceof Number seconds ? seconds.intValue() : null,
            shared.note(),
            preview
        );
    }

    /**
     * Legt eine unabhängige Kopie mit Herkunft {@code shared} unter {@code planId} an (FR-10). Eigene Übungen des
     * Teilenden werden zu eigenen Übungen der Person, eine vorhandene gleiche wird wiederverwendet
     * ({@link ExerciseService#adoptShared}). Eine Wiederholung mit derselben {@code planId} (verlorene Antwort) ändert
     * nichts und liefert dieselbe ID. Plan und Übungen erreichen die Geräte über die Änderungsfolge.
     */
    @Transactional
    @SuppressWarnings("unchecked")
    public AcceptedDto accept(UUID ownerId, String token, UUID planId) {
        SharedRef shared = usable(token);
        if (plans.existsByIdAndOwnerId(planId, ownerId)) {
            return new AcceptedDto(planId);
        }
        if (plans.existsById(planId)) {
            throw PlanErrors.invalid();
        }
        Map<String, Object> snapshot = read(shared.snapshot());
        Map<String, Object> own = ownExercises(snapshot);
        List<PlanExerciseData> source = PlanCodec.exerciseList(codec.parse("exercises", snapshot.getOrDefault("exercises", List.of())));
        Map<UUID, UUID> adopted = new LinkedHashMap<>();
        List<PlanExerciseData> copied = new ArrayList<>();
        for (PlanExerciseData exercise : PlanDataContributor.renumbered(source)) {
            UUID target = adopted.computeIfAbsent(exercise.exerciseId(), id ->
                exercises
                    .adoptShared(ownerId, id, (Map<String, Object>) own.get(id.toString()))
                    .orElseThrow(PlanErrors::exerciseUnavailable)
            );
            copied.add(exercise.withExerciseId(target));
        }
        WorkoutPlan plan = new WorkoutPlan(planId, ownerId);
        plan.changeOrigin(PlanOrigin.SHARED);
        for (String field : List.of("name", "description", "tags")) {
            Object value = snapshot.get(field);
            if (value != null) {
                handler.apply(plan, field, codec.parse(field, value));
            }
        }
        handler.apply(plan, "exercises", copied);
        handler.persist(plan, SyncChangeKind.CREATED);
        return new AcceptedDto(planId);
    }

    private SharedRef usable(String token) {
        if (token == null || !TOKEN.matcher(token).matches()) {
            throw SharedPlanErrors.unavailable();
        }
        return store.findSharedPlan(hash(token)).filter(shared -> shared.usable(clock.instant())).orElseThrow(SharedPlanErrors::unavailable);
    }

    /** SHA-256 des Tokens als Hex in Kleinbuchstaben, wie es das Gerät beim Anlegen schickt. */
    static String hash(String token) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(token.getBytes(StandardCharsets.UTF_8)));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    private Map<String, Object> read(String snapshot) {
        try {
            return json.readValue(snapshot, MAP);
        } catch (JacksonException e) {
            throw new IllegalStateException("snapshot unreadable", e);
        }
    }

    @SuppressWarnings("unchecked")
    private static Map<String, Object> ownExercises(Map<String, Object> snapshot) {
        return snapshot.get("ownExercises") instanceof Map<?, ?> own ? (Map<String, Object>) own : Map.of();
    }
}
