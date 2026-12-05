package app.gymprint.program.service;

import app.gymprint.plan.service.PlanEdited;
import app.gymprint.program.domain.ProgramManualChange;
import app.gymprint.program.domain.TrainingProgram;
import app.gymprint.program.repository.ProgramDayRepository;
import app.gymprint.program.repository.ProgramManualChangeRepository;
import app.gymprint.program.repository.TrainingProgramRepository;
import java.time.Clock;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.UUID;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Protokoll manueller Änderungen an Programmtagen (#106, FA-PROG-19): Änderungen am Plan eines Programmtags
 * ({@link PlanEdited} aus dem Planeditor #59: Übung hinzugefügt, entfernt, andere Satzzahl) und dauerhafte
 * Verschiebungen (Wochentag). Nur Verweise und Zahlen, nie Freitext. Die Momentaufnahme eines Vorschlags (#107) liest
 * {@link #list}, damit der Agent bewusste Entscheidungen nur mit Begründung zurücknimmt.
 */
@Service
public class ManualChanges {

    public static final String EXERCISE_ADDED = "exercise_added";
    public static final String EXERCISE_REMOVED = "exercise_removed";
    public static final String SETS = "sets";
    public static final String WEEKDAY = "weekday";

    private final ProgramManualChangeRepository changes;
    private final ProgramDayRepository days;
    private final TrainingProgramRepository programs;
    private final Clock clock;

    ManualChanges(ProgramManualChangeRepository changes, ProgramDayRepository days, TrainingProgramRepository programs, Clock clock) {
        this.changes = changes;
        this.days = days;
        this.programs = programs;
        this.clock = clock;
    }

    /** Ein Eintrag des Protokolls für Momentaufnahmen und Tests. */
    public record Change(UUID programDayId, UUID exerciseId, String field, String before, String after, java.time.Instant changedAt) {}

    @Transactional(readOnly = true)
    public List<Change> list(UUID ownerId) {
        return changes
            .findAllByOwnerIdOrderByChangedAtAscIdAsc(ownerId)
            .stream()
            .map(c -> new Change(c.getProgramDayId(), c.getExerciseId(), c.getField(), c.getBeforeValue(), c.getAfterValue(), c.getChangedAt()))
            .toList();
    }

    void weekdayChanged(UUID ownerId, UUID dayId, Integer before, Integer after) {
        record(ownerId, dayId, null, WEEKDAY, before == null ? null : before.toString(), after == null ? null : after.toString());
    }

    /**
     * Plan eines Programmtags der aktiven Version geändert: je Übung hinzugefügt, entfernt oder andere Satzzahl. Tage
     * beendeter Versionen bleiben außen vor; sie gehen in keine Momentaufnahme mehr ein.
     */
    @EventListener
    @Transactional
    public void on(PlanEdited event) {
        UUID activeVersion = programs.findFirstByOwnerIdAndStatus(event.ownerId(), TrainingProgram.ACTIVE).map(TrainingProgram::getActiveVersionId).orElse(null);
        if (activeVersion == null) {
            return;
        }
        List<UUID> dayIds = days
            .findAllByOwnerIdAndVersionIdOrderByPositionAsc(event.ownerId(), activeVersion)
            .stream()
            .filter(day -> event.planId().equals(day.getPlanId()))
            .map(day -> day.getId())
            .toList();
        if (dayIds.isEmpty()) {
            return;
        }
        Map<UUID, Integer> before = sets(event.before());
        Map<UUID, Integer> after = sets(event.after());
        List<String[]> entries = new ArrayList<>();
        for (Map.Entry<UUID, Integer> item : before.entrySet()) {
            Integer now = after.get(item.getKey());
            if (now == null) {
                entries.add(new String[] { item.getKey().toString(), EXERCISE_REMOVED, item.getValue().toString(), null });
            } else if (!Objects.equals(now, item.getValue())) {
                entries.add(new String[] { item.getKey().toString(), SETS, item.getValue().toString(), now.toString() });
            }
        }
        for (Map.Entry<UUID, Integer> item : after.entrySet()) {
            if (!before.containsKey(item.getKey())) {
                entries.add(new String[] { item.getKey().toString(), EXERCISE_ADDED, null, item.getValue().toString() });
            }
        }
        for (UUID dayId : dayIds) {
            for (String[] entry : entries) {
                record(event.ownerId(), dayId, UUID.fromString(entry[0]), entry[1], entry[2], entry[3]);
            }
        }
    }

    private static Map<UUID, Integer> sets(List<PlanEdited.Item> items) {
        Map<UUID, Integer> result = new LinkedHashMap<>();
        items.forEach(item -> result.merge(item.exerciseId(), item.sets(), Integer::sum));
        return result;
    }

    private void record(UUID ownerId, UUID dayId, UUID exerciseId, String field, String before, String after) {
        changes.save(new ProgramManualChange(UUID.randomUUID(), ownerId, dayId, exerciseId, field, before, after, clock.instant()));
    }
}
