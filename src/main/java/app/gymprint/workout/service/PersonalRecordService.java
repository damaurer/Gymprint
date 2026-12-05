package app.gymprint.workout.service;

import app.gymprint.exercise.domain.TrackingType;
import app.gymprint.exercise.domain.WireValue;
import app.gymprint.workout.domain.PersonalRecord;
import app.gymprint.workout.domain.SetType;
import app.gymprint.workout.repository.PersonalRecordRepository;
import app.gymprint.workout.repository.WorkoutStore;
import java.math.BigDecimal;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Aktuelle Bestwerte je Person, Übung, Erfassungsart und Art (FA-RES-04, {@link PersonalRecord}, #67). Abgeleitet aus
 * allen Sätzen ohne Aufwärmsätze; je Wert zählt der Satz, der ihn zuerst erreicht hat. Beim schwersten Gewicht gibt es
 * einen Wert je Wiederholungszahl. Neu berechnet werden nur die betroffenen Übungen.
 */
@Service
public class PersonalRecordService {

    private final WorkoutStore store;
    private final PersonalRecordRepository records;

    PersonalRecordService(WorkoutStore store, PersonalRecordRepository records) {
        this.store = store;
        this.records = records;
    }

    /** Berechnet die Bestwerte der Person für diese Übungen neu (Abschluss, Korrektur, Löschen). */
    @Transactional
    public void refresh(UUID ownerId, Collection<UUID> exerciseIds) {
        if (exerciseIds.isEmpty()) {
            return;
        }
        records.deleteForExercises(ownerId, exerciseIds);
        Map<String, Best> best = new LinkedHashMap<>();
        List<WorkoutStore.SetRow> rows = store.setsOf(ownerId, exerciseIds, null, null);
        for (WorkoutStore.SetRow row : rows) {
            TrackingType type = WireValue.parse(TrackingType.class, row.trackingType());
            WorkoutMetrics.Set set = new WorkoutMetrics.Set(
                row.setId().toString(),
                WireValue.parse(SetType.class, row.setType()),
                row.weightKg(),
                row.reps(),
                row.durationSeconds(),
                row.distanceMeters(),
                row.rounds(),
                null,
                null,
                null
            );
            for (WorkoutMetrics.Candidate candidate : WorkoutMetrics.candidates(type, set)) {
                int reps = candidate.reps() == null ? 0 : candidate.reps();
                String key = row.exerciseId() + "/" + row.trackingType() + "/" + candidate.kind().wire() + "/" + reps;
                Best current = best.get(key);
                if (current == null || betterThan(candidate, current.value())) {
                    best.put(key, new Best(row, candidate, reps));
                }
            }
        }
        // Meiste Runden im AMRAP je Zeitfenster (#70): je Gruppe einer Einheit an ihrer ersten Übung
        Map<String, WorkoutStore.SetRow> rowOfSet = new LinkedHashMap<>();
        rows.forEach(row -> rowOfSet.put(row.setId().toString(), row));
        for (WorkoutMetrics.GroupBest group : WorkoutMetrics.groupBests(SessionCalculator.amrapExercisesOf(rows))) {
            WorkoutStore.SetRow row = rowOfSet.get(group.setId());
            WorkoutMetrics.Candidate candidate = group.candidate();
            int reps = candidate.reps() == null ? 0 : candidate.reps();
            String key = row.exerciseId() + "/" + row.trackingType() + "/" + candidate.kind().wire() + "/" + reps;
            Best current = best.get(key);
            if (current == null || betterThan(candidate, current.value())) {
                best.put(key, new Best(row, candidate, reps));
            }
        }
        for (Best entry : best.values()) {
            records.save(
                new PersonalRecord(
                    UUID.randomUUID(),
                    ownerId,
                    entry.row().exerciseId(),
                    entry.row().trackingType(),
                    entry.candidate().kind().wire(),
                    entry.reps(),
                    entry.value(),
                    entry.candidate().kind().unit(),
                    entry.row().sessionId(),
                    entry.row().setId(),
                    entry.row().sessionStartedAt()
                )
            );
        }
    }

    /** Alle Bestwerte der Person neu, z. B. nach Import oder Zusammenführen. */
    @Transactional
    public void rebuild(UUID ownerId) {
        records.deleteAllByOwnerId(ownerId);
        refresh(ownerId, store.exercisesOf(ownerId));
    }

    public List<PersonalRecord> of(UUID ownerId) {
        return records.findAllByOwnerIdOrderByExerciseIdAscKindAscRepsAsc(ownerId);
    }

    private static boolean betterThan(WorkoutMetrics.Candidate candidate, BigDecimal current) {
        return candidate.kind().better(candidate.value(), current);
    }

    private record Best(WorkoutStore.SetRow row, WorkoutMetrics.Candidate candidate, int reps) {
        BigDecimal value() {
            return candidate.value();
        }
    }
}
