package app.gymprint.program.repository;

import app.gymprint.program.domain.TodayWorkout;
import app.gymprint.repository.OwnedRepository;
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

/** Kurze Trainings für heute (#106). */
public interface TodayWorkoutRepository extends OwnedRepository<TodayWorkout> {
    List<TodayWorkout> findAllByOwnerIdOrderByForDateAscIdAsc(UUID ownerId);

    List<TodayWorkout> findAllByOwnerIdAndForDateLessThan(UUID ownerId, LocalDate before);
}
