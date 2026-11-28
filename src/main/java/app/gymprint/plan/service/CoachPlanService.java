package app.gymprint.plan.service;

import app.gymprint.exercise.service.ExerciseService;
import app.gymprint.plan.domain.PlanExercise;
import app.gymprint.plan.domain.WorkoutPlan;
import app.gymprint.plan.repository.WorkoutPlanRepository;
import app.gymprint.sync.service.SyncChangeKind;
import java.text.Collator;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Planzugriff für die Werkzeuge des KI-Trainers (#99, #100, docs/02 §3.7.5): vorhandene Pläne lesen, einem Plan genau eine
 * Übung anhängen und erzeugte Pläne als „KI Plan“ anlegen. Geschrieben wird wie bei Import und Zusammenführung über {@link PlanSyncHandler} (Prüfung der
 * Übung, Fassung, Dauer) mit Meldung an die Änderungsfolge; ein Gerät mit älterem Stand führt beim nächsten Abgleich
 * zusammen. Löschen gibt es hier bewusst nicht (docs/02 §3.7.8).
 */
@Service
public class CoachPlanService {

    private final WorkoutPlanRepository plans;
    private final PlanSyncHandler handler;
    private final PlanCodec codec;
    private final ExerciseService exerciseService;

    CoachPlanService(WorkoutPlanRepository plans, PlanSyncHandler handler, PlanCodec codec, ExerciseService exerciseService) {
        this.exerciseService = exerciseService;
        this.plans = plans;
        this.handler = handler;
        this.codec = codec;
    }

    /** Ein Plan der Person mit den Übungs-IDs in Reihenfolge. */
    public record PlanOverview(UUID id, String name, String description, boolean archived, String origin, List<UUID> exerciseIds) {}

    /** Alle Pläne der Person, archivierte zuletzt, sonst nach Name wie in der App. */
    @Transactional(readOnly = true)
    public List<PlanOverview> overview(UUID ownerId) {
        Collator collator = Collator.getInstance(Locale.GERMAN);
        return plans
            .findAllByOwnerIdOrderByIdAsc(ownerId)
            .stream()
            .map(plan ->
                new PlanOverview(
                    plan.getId(),
                    plan.getName(),
                    plan.getDescription(),
                    plan.isArchived(),
                    plan.getOrigin().wire(),
                    plan.getExercises().stream().map(PlanExercise::getExerciseId).toList()
                )
            )
            .sorted(Comparator.comparing(PlanOverview::archived).thenComparing(PlanOverview::name, collator).thenComparing(PlanOverview::id))
            .toList();
    }

    /** Eine Satzvorlage für {@link #addExercise}; leere Angaben entfallen. */
    public record SetInput(java.math.BigDecimal weightKg, Integer reps, Integer durationSeconds, Integer restSeconds) {}

    /** Ergebnis von {@link #addExercise}. */
    public record AddedExercise(UUID planId, String planName, UUID exerciseId, int exerciseCount) {}

    /** Warum eine Übung nicht angehängt wurde. */
    public enum Refusal {
        /** Plan unbekannt oder fremd (sieht gleich aus). */
        PLAN_NOT_FOUND,
        /** Plan hat schon {@link WorkoutPlan#MAX_EXERCISES} Übungen. */
        PLAN_FULL,
        /** Übung ist für die Person nicht verwendbar. */
        EXERCISE_UNAVAILABLE,
    }

    /** Ergebnis oder Ablehnung. */
    public record AddResult(Optional<AddedExercise> added, Refusal refusal) {
        static AddResult refused(Refusal refusal) {
            return new AddResult(Optional.empty(), refusal);
        }
    }

    /**
     * Hängt genau eine Übung mit den Sätzen ans Ende eines eigenen Plans. Eine zusammengeführte Übung wird durch ihr
     * Ziel ersetzt (wie im Abgleich); ungültige Satzwerte ergeben {@code error.validation}.
     *
     * @param trackingType Erfassungsart der Planübung im Wire-Format, {@code null} für die Standardart der Übung
     */
    @Transactional
    public AddResult addExercise(UUID ownerId, UUID planId, UUID exerciseId, String trackingType, List<SetInput> sets) {
        WorkoutPlan plan = planId == null ? null : plans.findByIdAndOwnerId(planId, ownerId).orElse(null);
        if (plan == null) {
            return AddResult.refused(Refusal.PLAN_NOT_FOUND);
        }
        if (plan.getExercises().size() >= WorkoutPlan.MAX_EXERCISES) {
            return AddResult.refused(Refusal.PLAN_FULL);
        }
        if (exerciseId == null || exerciseService.referenceable(ownerId, exerciseId).isEmpty()) {
            return AddResult.refused(Refusal.EXERCISE_UNAVAILABLE);
        }
        @SuppressWarnings("unchecked")
        List<Object> exercises = new ArrayList<>((List<Object>) codec.toWire(codec.state(plan)).get("exercises"));
        Map<String, Object> added = new LinkedHashMap<>();
        added.put("id", UUID.randomUUID().toString());
        added.put("exerciseId", exerciseId.toString());
        if (trackingType != null) {
            added.put("trackingType", trackingType);
        }
        List<Map<String, Object>> wireSets = new ArrayList<>();
        for (SetInput set : sets) {
            Map<String, Object> wire = new LinkedHashMap<>();
            putIfPresent(wire, "weightKg", set.weightKg());
            putIfPresent(wire, "reps", set.reps());
            putIfPresent(wire, "durationSeconds", set.durationSeconds());
            putIfPresent(wire, "restSeconds", set.restSeconds());
            wireSets.add(wire);
        }
        added.put("sets", wireSets);
        exercises.add(added);
        handler.apply(plan, "exercises", PlanCodec.exerciseList(codec.parse("exercises", exercises)));
        WorkoutPlan saved = handler.persist(plan, SyncChangeKind.UPDATED);
        UUID stored = saved.getExercises().getLast().getExerciseId();
        return new AddResult(Optional.of(new AddedExercise(saved.getId(), saved.getName(), stored, saved.getExercises().size())), null);
    }

    /**
     * Eine Übung eines neuen Plans des Trainers mit gleichen Sätzen; {@code trackingType} leer = Standardart der Übung,
     * {@code weightKg} Zielgewicht je Satz (#108, FR-17), leer ohne.
     */
    public record NewPlanExercise(UUID exerciseId, int sets, Integer reps, Integer restSeconds, String trackingType, java.math.BigDecimal weightKg) {
        public NewPlanExercise(UUID exerciseId, int sets, Integer reps, Integer restSeconds) {
            this(exerciseId, sets, reps, restSeconds, null, null);
        }
    }

    /**
     * Eine Position eines fortgeschriebenen Programmplans (#108): {@code replacement} leer = die Planübung
     * {@code planExerciseId} bleibt unverändert (mit allen Sätzen und Gruppen); sonst entsteht sie an ihrer Stelle neu
     * aus {@code replacement}, in derselben Gruppe und bei gleicher Übung mit derselben ID.
     */
    public record PlanItem(UUID planExerciseId, NewPlanExercise replacement) {}

    /** Ergebnis von {@link #createAiPlan}. */
    public record CreatedPlan(UUID planId, String name, List<UUID> exerciseIds) {}

    /**
     * Legt einen Plan des Trainers an (#100, FA-PLAN-11): Herkunft {@code ai_plan} („KI Plan“), gespeichert wie ein Import
     * über {@link PlanSyncHandler} (Prüfung der Übungen, Dauer, Fassung) mit Meldung an die Änderungsfolge. Eine nicht
     * verwendbare Übung ergibt {@code error.validation} und nichts wird gespeichert.
     */
    @Transactional
    public CreatedPlan createAiPlan(UUID ownerId, String name, String description, List<NewPlanExercise> exercises) {
        return create(ownerId, app.gymprint.plan.domain.PlanOrigin.AI_PLAN, name, description, exercises);
    }

    /**
     * Legt den Plan eines Programmtags an (#106): wie {@link #createAiPlan}, Herkunft {@code ai_program}. Bis zu den
     * Vorschlägen (#107/#108) nutzen ihn Testdaten und das Entwicklerprofil.
     */
    @Transactional
    public CreatedPlan createProgramPlan(UUID ownerId, String name, String description, List<NewPlanExercise> exercises) {
        return create(ownerId, app.gymprint.plan.domain.PlanOrigin.AI_PROGRAM, name, description, exercises);
    }

    /**
     * Schreibt den Plan eines Programmtags fort (#108, Annahme eines Vorschlags, FA-PROG-17): Übungen in der Reihenfolge
     * von {@code items}, beibehaltene unverändert, Herkunft danach {@code ai_program} („KI Programm“). Gespeichert wie
     * ein Abgleich über {@link PlanSyncHandler}; ein laufendes Training behält seine Kopie. Fremde und unbekannte Pläne
     * ergeben 404, eine fehlende beibehaltene Planübung {@code error.validation}.
     */
    @Transactional
    public CreatedPlan updateProgramPlan(UUID ownerId, UUID planId, List<PlanItem> items) {
        WorkoutPlan plan = plans.findByIdAndOwnerId(planId, ownerId).orElseThrow(app.gymprint.web.rest.errors.NotFoundException::new);
        @SuppressWarnings("unchecked")
        List<Object> existing = (List<Object>) codec.toWire(codec.state(plan)).get("exercises");
        Map<String, Object> byId = new LinkedHashMap<>();
        for (Object item : existing) {
            byId.put(String.valueOf(((Map<?, ?>) item).get("id")), item);
        }
        List<Object> wire = new ArrayList<>();
        for (PlanItem item : items) {
            if (item.replacement() == null) {
                Object kept = item.planExerciseId() == null ? null : byId.get(item.planExerciseId().toString());
                if (kept == null) {
                    throw new app.gymprint.web.rest.errors.GymprintException(
                        org.springframework.http.HttpStatus.BAD_REQUEST,
                        app.gymprint.web.rest.errors.ProblemTypes.VALIDATION,
                        "error.validation"
                    );
                }
                wire.add(kept);
            } else {
                wire.add(replacement(item, byId));
            }
        }
        plan.changeOrigin(app.gymprint.plan.domain.PlanOrigin.AI_PROGRAM);
        handler.apply(plan, "exercises", PlanCodec.exerciseList(codec.parse("exercises", wire)));
        WorkoutPlan saved = handler.persist(plan, SyncChangeKind.UPDATED);
        return new CreatedPlan(saved.getId(), saved.getName(), saved.getExercises().stream().map(PlanExercise::getExerciseId).toList());
    }

    /**
     * Übungen eines Plans im Format der Synchronisation (#110): Momentaufnahme einer Programmversion, damit eine
     * Rückkehr den Inhalt wiederherstellen kann. Leer für fremde und unbekannte Pläne.
     */
    @Transactional(readOnly = true)
    public Optional<List<Map<String, Object>>> programPlanWire(UUID ownerId, UUID planId) {
        if (planId == null) {
            return Optional.empty();
        }
        return plans.findByIdAndOwnerId(planId, ownerId).map(plan -> {
            @SuppressWarnings("unchecked")
            List<Object> exercises = (List<Object>) codec.toWire(codec.state(plan)).get("exercises");
            List<Map<String, Object>> result = new ArrayList<>();
            for (Object item : exercises) {
                Map<String, Object> copy = new LinkedHashMap<>();
                ((Map<?, ?>) item).forEach((key, value) -> copy.put(String.valueOf(key), value));
                result.add(copy);
            }
            return List.copyOf(result);
        });
    }

    /**
     * Stellt den Plan eines Programmtags aus einer Momentaufnahme wieder her (#110, Rückkehr zu einer früheren
     * Version, FA-PROG-18): gibt es den Plan noch, wird er fortgeschrieben (Herkunft {@code ai_program}), sonst unter
     * {@code name} neu angelegt. Gespeichert wie ein Abgleich über {@link PlanSyncHandler}; ein laufendes Training behält
     * seine Kopie. Ungültige Inhalte ergeben {@code error.validation}.
     */
    @Transactional
    public CreatedPlan restoreProgramPlan(UUID ownerId, UUID planId, String name, List<Map<String, Object>> wire) {
        Optional<WorkoutPlan> found = planId == null ? Optional.empty() : plans.findByIdAndOwnerId(planId, ownerId);
        WorkoutPlan plan;
        SyncChangeKind kind;
        if (found.isPresent()) {
            plan = found.get();
            kind = SyncChangeKind.UPDATED;
        } else {
            plan = new WorkoutPlan(UUID.randomUUID(), ownerId);
            handler.apply(plan, "name", codec.parse("name", name));
            kind = SyncChangeKind.CREATED;
        }
        plan.changeOrigin(app.gymprint.plan.domain.PlanOrigin.AI_PROGRAM);
        handler.apply(plan, "exercises", PlanCodec.exerciseList(codec.parse("exercises", new ArrayList<Object>(wire))));
        WorkoutPlan saved = handler.persist(plan, kind);
        return new CreatedPlan(saved.getId(), saved.getName(), saved.getExercises().stream().map(PlanExercise::getExerciseId).toList());
    }

    /**
     * Neue Position an Stelle der Planübung {@code item.planExerciseId()}: Supersatz oder Zirkel bleiben erhalten (sonst
     * wäre eine Gruppe mit Lücke ungültig). Dieselbe Übung (angepasste Belastung) behält ID, Erfassungsart und
     * Parameter; ein Zielgewicht gibt es dann nur, wenn die Erfassungsart Gewicht kennt.
     */
    private static Map<String, Object> replacement(PlanItem item, Map<String, Object> byId) {
        Map<?, ?> previous = item.planExerciseId() == null ? null : (Map<?, ?>) byId.get(item.planExerciseId().toString());
        boolean same = previous != null && item.replacement().exerciseId().toString().equals(String.valueOf(previous.get("exerciseId")));
        Map<String, Object> next = wireExercise(same ? item.planExerciseId() : UUID.randomUUID(), item.replacement());
        if (previous == null) {
            return next;
        }
        for (String key : List.of("groupId", "groupType", "groupParams")) {
            putIfPresent(next, key, previous.get(key));
        }
        if (same) {
            Object tracking = previous.get("trackingType");
            if (tracking != null) {
                next.put("trackingType", tracking);
                if (!"reps_weight".equals(tracking)) {
                    @SuppressWarnings("unchecked")
                    List<Map<String, Object>> sets = (List<Map<String, Object>>) next.get("sets");
                    sets.forEach(set -> set.remove("weightKg"));
                }
            }
            putIfPresent(next, "params", previous.get("params"));
        }
        return next;
    }

    private static Map<String, Object> wireExercise(UUID id, NewPlanExercise exercise) {
        Map<String, Object> item = new LinkedHashMap<>();
        item.put("id", id.toString());
        item.put("exerciseId", exercise.exerciseId().toString());
        putIfPresent(item, "trackingType", exercise.trackingType());
        List<Map<String, Object>> sets = new ArrayList<>();
        for (int i = 0; i < exercise.sets(); i++) {
            Map<String, Object> set = new LinkedHashMap<>();
            putIfPresent(set, "weightKg", exercise.weightKg());
            putIfPresent(set, "reps", exercise.reps());
            putIfPresent(set, "restSeconds", exercise.restSeconds());
            sets.add(set);
        }
        item.put("sets", sets);
        return item;
    }

    private CreatedPlan create(UUID ownerId, app.gymprint.plan.domain.PlanOrigin origin, String name, String description, List<NewPlanExercise> exercises) {
        WorkoutPlan plan = new WorkoutPlan(UUID.randomUUID(), ownerId);
        plan.changeOrigin(origin);
        handler.apply(plan, "name", codec.parse("name", name));
        if (description != null && !description.isBlank()) {
            handler.apply(plan, "description", codec.parse("description", description));
        }
        List<Object> wire = new ArrayList<>();
        for (NewPlanExercise exercise : exercises) {
            wire.add(wireExercise(UUID.randomUUID(), exercise));
        }
        handler.apply(plan, "exercises", PlanCodec.exerciseList(codec.parse("exercises", wire)));
        WorkoutPlan saved = handler.persist(plan, SyncChangeKind.CREATED);
        return new CreatedPlan(saved.getId(), saved.getName(), saved.getExercises().stream().map(PlanExercise::getExerciseId).toList());
    }

    private static void putIfPresent(Map<String, Object> map, String key, Object value) {
        if (value != null) {
            map.put(key, value);
        }
    }
}
