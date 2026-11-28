package app.gymprint.program.service;

import app.gymprint.exercise.service.ExerciseService;
import app.gymprint.plan.service.CoachPlanService;
import app.gymprint.plan.service.PlanReferences;
import app.gymprint.program.domain.ProgramDay;
import app.gymprint.program.domain.ProgramManualChange;
import app.gymprint.program.domain.ProgramVersion;
import app.gymprint.program.repository.ProgramDayRepository;
import app.gymprint.program.repository.ProgramManualChangeRepository;
import app.gymprint.program.repository.ProgramVersionRepository;
import app.gymprint.web.rest.errors.NotFoundException;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.core.type.TypeReference;
import tools.jackson.databind.json.JsonMapper;

/**
 * Rückkehr zu einer früheren Programmversion (#110, FA-PROG-18, FA-PROG-19, docs/02 §3.7.9, ADR 0083).
 *
 * <ul>
 *   <li>Grundlage ist der Inhalt der Zielversion zu ihrem Beginn ({@code program_version.content}); Versionen vor
 *       #110 haben keinen und lassen sich nicht zurückholen (409 {@code error.program.versionNotRestorable}).</li>
 *   <li>Eigene Änderungen seit Beginn der Zielversion ({@link ManualChanges}, in ihrer Reihenfolge) werden auf diesen
 *       Inhalt angewendet, wo die Position noch existiert: Übung hinzugefügt (mit ihren aktuellen Sätzen), entfernt,
 *       andere Satzzahl, dauerhaft verschobener Wochentag. Was nicht passt (Tag oder Übung gibt es in der Zielversion
 *       nicht, Übung nicht mehr verwendbar), nennt {@link Preview#notApplied}.</li>
 *   <li>Die Rückkehr erzeugt über {@link ProgramService#activate} eine neue Version mit Herkunft {@code reverted}: von
 *       der Person angenommen, kein Vorschlag. Ein laufendes Training behält seine Kopie des Plans.</li>
 * </ul>
 *
 * Die Vorschau ({@link #preview}) rechnet dasselbe, ohne zu schreiben. Kennzahl {@code gymprint.program.reverts}.
 */
@Service
public class ProgramReverts {

    public static final String ORIGIN = "reverted";

    /** Gründe, warum eine eigene Änderung nicht übernommen wurde. */
    public static final String DAY_MISSING = "day_missing";
    public static final String EXERCISE_MISSING = "exercise_missing";
    public static final String EXERCISE_UNAVAILABLE = "exercise_unavailable";

    private static final TypeReference<List<Map<String, Object>>> DAYS = new TypeReference<>() {};

    private final ProgramVersionRepository versions;
    private final ProgramDayRepository days;
    private final ProgramManualChangeRepository manualChanges;
    private final ProgramService programs;
    private final PlanReferences plans;
    private final CoachPlanService coachPlans;
    private final ExerciseService exercises;
    private final JsonMapper json;
    private final ObjectProvider<MeterRegistry> meters;

    ProgramReverts(
        ProgramVersionRepository versions,
        ProgramDayRepository days,
        ProgramManualChangeRepository manualChanges,
        ProgramService programs,
        PlanReferences plans,
        CoachPlanService coachPlans,
        ExerciseService exercises,
        JsonMapper json,
        ObjectProvider<MeterRegistry> meters
    ) {
        this.versions = versions;
        this.days = days;
        this.manualChanges = manualChanges;
        this.programs = programs;
        this.plans = plans;
        this.coachPlans = coachPlans;
        this.exercises = exercises;
        this.json = json;
        this.meters = meters;
    }

    /**
     * Eigene Änderung, die nicht übernommen wurde: {@code field} wie in {@link ManualChanges}, {@code reason}
     * {@link #DAY_MISSING}, {@link #EXERCISE_MISSING} oder {@link #EXERCISE_UNAVAILABLE}.
     */
    public record NotApplied(String field, UUID exerciseId, String dayLabel, String reason) {}

    /**
     * Folgen einer Rückkehr: {@code changedExercises} Übungen ändern sich gegenüber dem aktiven Programm (ein Austausch
     * zählt einmal), {@code applied} eigene Änderungen werden übernommen, {@code notApplied} nicht.
     */
    public record Preview(UUID targetVersionId, int targetNumber, int days, int changedExercises, int applied, List<NotApplied> notApplied) {}

    /** Ergebnis der Rückkehr mit der neuen Version. */
    public record Result(UUID versionId, int number, int targetNumber, int changedExercises, int applied, List<NotApplied> notApplied) {}

    /** Ein Tag der wiederhergestellten Fassung. */
    private record Day(String label, Integer weekday, int position, UUID planId, List<Map<String, Object>> exercises) {}

    private record Plan(ProgramVersion target, ProgramService.ActiveProgram active, List<Day> days, int applied, List<NotApplied> notApplied, int changed) {}

    @Transactional(readOnly = true)
    public Preview preview(UUID ownerId, UUID versionId) {
        Plan plan = plan(ownerId, versionId);
        return new Preview(plan.target().getId(), plan.target().getNumber(), plan.days().size(), plan.changed(), plan.applied(), plan.notApplied());
    }

    /** Kehrt zur Version {@code versionId} zurück; fremde und unbekannte Versionen ergeben 404. */
    @Transactional
    public Result revert(UUID ownerId, UUID versionId) {
        Plan plan = plan(ownerId, versionId);
        List<ProgramService.DayDraft> drafts = new ArrayList<>();
        for (Day day : plan.days()) {
            UUID planId = coachPlans.restoreProgramPlan(ownerId, day.planId(), day.label(), day.exercises()).planId();
            drafts.add(new ProgramService.DayDraft(day.label(), day.weekday(), planId));
        }
        Map<String, Object> report = new LinkedHashMap<>();
        report.put("targetNumber", plan.target().getNumber());
        report.put("applied", plan.applied());
        report.put("changedExercises", plan.changed());
        report.put("notApplied", plan.notApplied());
        ProgramVersion target = plan.target();
        ProgramService.ActiveProgram activated = programs.activate(
            ownerId,
            new ProgramService.ProgramDraft(
                plan.active().name(),
                target.getExplanation(),
                target.getSplit(),
                target.getDurationWeeks(),
                ORIGIN,
                target.getBasis(),
                List.copyOf(drafts),
                null,
                target.getId(),
                json.writeValueAsString(report)
            )
        );
        MeterRegistry registry = meters.getIfAvailable();
        if (registry != null) {
            Counter.builder("gymprint.program.reverts").description("Rückkehr zu früheren Programmversionen (#110)").register(registry).increment();
        }
        return new Result(activated.versionId(), activated.versionNumber(), target.getNumber(), plan.changed(), plan.applied(), plan.notApplied());
    }

    // --- Berechnung --------------------------------------------------------------------------------------------------

    private Plan plan(UUID ownerId, UUID versionId) {
        ProgramVersion target = versions.findByIdAndOwnerId(versionId, ownerId).orElseThrow(NotFoundException::new);
        ProgramService.ActiveProgram active = programs.active(ownerId).orElseThrow(ProgramErrors::versionNotRestorable);
        if (target.getId().equals(active.versionId())) {
            throw ProgramErrors.versionActive();
        }
        if (!target.getProgramId().equals(active.programId()) || target.getContent() == null || target.getContent().isBlank()) {
            throw ProgramErrors.versionNotRestorable();
        }
        List<Day> result = new ArrayList<>();
        for (Map<String, Object> node : json.readValue(target.getContent(), DAYS)) {
            List<Map<String, Object>> items = new ArrayList<>();
            Object list = node.get("exercises");
            if (list instanceof List<?> raw) {
                for (Object item : raw) {
                    if (item instanceof Map<?, ?> map) {
                        Map<String, Object> copy = new LinkedHashMap<>();
                        map.forEach((key, value) -> copy.put(String.valueOf(key), value));
                        items.add(copy);
                    }
                }
            }
            result.add(
                new Day(
                    String.valueOf(node.get("label")),
                    node.get("weekday") instanceof Number weekday ? weekday.intValue() : null,
                    node.get("position") instanceof Number position ? position.intValue() : result.size(),
                    uuid(node.get("planId")),
                    items
                )
            );
        }
        if (result.isEmpty()) {
            throw ProgramErrors.versionNotRestorable();
        }

        // Eigene Änderungen seit Beginn der Zielversion (FA-PROG-19)
        Map<UUID, ProgramDay> dayById = new HashMap<>();
        days.findAllByOwnerIdOrderByVersionIdAscPositionAsc(ownerId).forEach(day -> dayById.put(day.getId(), day));
        Map<UUID, List<Map<String, Object>>> currentPlans = new HashMap<>();
        int applied = 0;
        List<NotApplied> notApplied = new ArrayList<>();
        List<ProgramManualChange> since = manualChanges
            .findAllByOwnerIdOrderByChangedAtAscIdAsc(ownerId)
            .stream()
            .filter(change -> !change.getChangedAt().isBefore(target.getCreatedAt()))
            .toList();
        for (int c = 0; c < since.size(); c++) {
            ProgramManualChange change = since.get(c);
            ProgramDay source = change.getProgramDayId() == null ? null : dayById.get(change.getProgramDayId());
            if (source == null) {
                continue;
            }
            int index = dayIndex(result, source);
            String label = source.getLabel();
            if (index < 0) {
                notApplied.add(new NotApplied(change.getField(), change.getExerciseId(), label, DAY_MISSING));
                continue;
            }
            Day day = result.get(index);
            switch (change.getField()) {
                case ManualChanges.WEEKDAY -> {
                    result.set(index, new Day(day.label(), integer(change.getAfterValue()), day.position(), day.planId(), day.exercises()));
                    applied++;
                }
                case ManualChanges.EXERCISE_ADDED -> {
                    if (contains(day, change.getExerciseId())) {
                        continue;
                    }
                    List<Map<String, Object>> now = currentPlans.computeIfAbsent(source.getPlanId(), id -> coachPlans.programPlanWire(ownerId, id).orElse(List.of()));
                    Optional<Map<String, Object>> item = now.stream().filter(e -> Objects.equals(String.valueOf(e.get("exerciseId")), String.valueOf(change.getExerciseId()))).findFirst();
                    if (item.isEmpty()) {
                        // später selbst wieder entfernt: nichts zu tun; sonst (z. B. durch einen angenommenen Vorschlag
                        // ersetzt) fehlen die Sätze, und der Hinweis nennt die Übung (FA-PROG-19)
                        if (!removedLater(since, c, source, dayById)) {
                            notApplied.add(new NotApplied(change.getField(), change.getExerciseId(), label, EXERCISE_MISSING));
                        }
                        continue;
                    }
                    Map<String, Object> copy = new LinkedHashMap<>(item.get());
                    copy.put("id", UUID.randomUUID().toString());
                    copy.remove("groupId");
                    copy.remove("groupType");
                    copy.remove("groupParams");
                    day.exercises().add(copy);
                    applied++;
                }
                case ManualChanges.EXERCISE_REMOVED -> {
                    if (day.exercises().removeIf(e -> Objects.equals(String.valueOf(e.get("exerciseId")), String.valueOf(change.getExerciseId())))) {
                        applied++;
                    }
                }
                case ManualChanges.SETS -> {
                    Integer sets = integer(change.getAfterValue());
                    Optional<Map<String, Object>> item = day.exercises().stream().filter(e -> Objects.equals(String.valueOf(e.get("exerciseId")), String.valueOf(change.getExerciseId()))).findFirst();
                    if (item.isEmpty()) {
                        notApplied.add(new NotApplied(change.getField(), change.getExerciseId(), label, EXERCISE_MISSING));
                    } else if (sets != null && sets > 0) {
                        resize(item.get(), sets);
                        applied++;
                    }
                }
                default -> {
                    // unbekanntes Feld: nichts zu tun
                }
            }
        }

        // Übungen verwendbar (zusammengeführte folgen dem Ziel, gelöschte fallen weg)
        List<Day> usable = new ArrayList<>();
        for (Day day : result) {
            List<Map<String, Object>> kept = new ArrayList<>();
            Set<String> seen = new HashSet<>();
            for (Map<String, Object> item : day.exercises()) {
                UUID exerciseId = uuid(item.get("exerciseId"));
                Optional<UUID> target2 = exerciseId == null ? Optional.empty() : exercises.referenceable(ownerId, exerciseId);
                if (target2.isEmpty()) {
                    notApplied.add(new NotApplied("exercise", exerciseId, day.label(), EXERCISE_UNAVAILABLE));
                    continue;
                }
                item.put("exerciseId", target2.get().toString());
                if (seen.add(String.valueOf(item.get("id")))) {
                    kept.add(item);
                }
            }
            if (!kept.isEmpty()) {
                usable.add(new Day(day.label(), day.weekday(), day.position(), day.planId(), kept));
            }
        }
        if (usable.isEmpty()) {
            throw ProgramErrors.versionNotRestorable();
        }
        return new Plan(target, active, List.copyOf(usable), applied, List.copyOf(notApplied), changed(ownerId, active, usable));
    }

    /** Entfernt die Person die Übung von {@code changes[index]} später selbst wieder (gleicher Plan oder Tag)? */
    private static boolean removedLater(List<ProgramManualChange> changes, int index, ProgramDay source, Map<UUID, ProgramDay> dayById) {
        ProgramManualChange added = changes.get(index);
        for (int i = index + 1; i < changes.size(); i++) {
            ProgramManualChange later = changes.get(i);
            if (!ManualChanges.EXERCISE_REMOVED.equals(later.getField()) || !Objects.equals(later.getExerciseId(), added.getExerciseId())) {
                continue;
            }
            ProgramDay day = later.getProgramDayId() == null ? null : dayById.get(later.getProgramDayId());
            if (Objects.equals(later.getProgramDayId(), added.getProgramDayId()) || (day != null && source.getPlanId() != null && source.getPlanId().equals(day.getPlanId()))) {
                return true;
            }
        }
        return false;
    }

    /** Gleicher Plan wie in der Zielversion, sonst gleiche Position. */
    private static int dayIndex(List<Day> result, ProgramDay source) {
        for (int i = 0; i < result.size(); i++) {
            if (source.getPlanId() != null && source.getPlanId().equals(result.get(i).planId())) {
                return i;
            }
        }
        for (int i = 0; i < result.size(); i++) {
            if (result.get(i).position() == source.getPosition()) {
                return i;
            }
        }
        return -1;
    }

    /** Übungen, die sich gegenüber dem aktiven Programm ändern; ein Austausch zählt einmal. */
    private int changed(UUID ownerId, ProgramService.ActiveProgram active, List<Day> result) {
        int changed = 0;
        Set<Integer> matched = new HashSet<>();
        for (Day day : result) {
            ProgramService.DayView current = null;
            for (int i = 0; i < active.days().size(); i++) {
                ProgramService.DayView candidate = active.days().get(i);
                if (!matched.contains(i) && Objects.equals(candidate.planId(), day.planId())) {
                    current = candidate;
                    matched.add(i);
                    break;
                }
            }
            List<String> before = new ArrayList<>();
            if (current != null) {
                plans.content(ownerId, current.planId()).ifPresent(content -> content.exercises().forEach(e -> before.add(e.exerciseId().toString())));
            }
            List<String> after = day.exercises().stream().map(e -> String.valueOf(e.get("exerciseId"))).toList();
            Set<String> added = new LinkedHashSet<>(after);
            before.forEach(added::remove);
            Set<String> removed = new LinkedHashSet<>(before);
            after.forEach(removed::remove);
            changed += Math.max(added.size(), removed.size());
        }
        for (int i = 0; i < active.days().size(); i++) {
            if (!matched.contains(i)) {
                changed += active.days().get(i).exerciseCount();
            }
        }
        return changed;
    }

    private static boolean contains(Day day, UUID exerciseId) {
        return day.exercises().stream().anyMatch(e -> Objects.equals(String.valueOf(e.get("exerciseId")), String.valueOf(exerciseId)));
    }

    /** Satzzahl angleichen: kürzen oder die letzte Satzvorlage wiederholen. */
    @SuppressWarnings("unchecked")
    private static void resize(Map<String, Object> item, int count) {
        List<Object> sets = item.get("sets") instanceof List<?> list ? new ArrayList<>((List<Object>) list) : new ArrayList<>();
        while (sets.size() > count) {
            sets.removeLast();
        }
        while (!sets.isEmpty() && sets.size() < count) {
            Object last = sets.getLast();
            sets.add(last instanceof Map<?, ?> map ? new LinkedHashMap<>(map) : last);
        }
        item.put("sets", sets);
    }

    private static Integer integer(String value) {
        if (value == null || value.isBlank()) {
            return null;
        }
        try {
            return Integer.valueOf(value.strip());
        } catch (NumberFormatException e) {
            return null;
        }
    }

    private static UUID uuid(Object value) {
        if (value == null) {
            return null;
        }
        try {
            return UUID.fromString(String.valueOf(value));
        } catch (IllegalArgumentException e) {
            return null;
        }
    }
}
