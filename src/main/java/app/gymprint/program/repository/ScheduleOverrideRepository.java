package app.gymprint.program.repository;

import app.gymprint.program.domain.ScheduleOverride;
import app.gymprint.repository.OwnedRepository;
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

/** Änderungen nur für eine Woche (#106). */
public interface ScheduleOverrideRepository extends OwnedRepository<ScheduleOverride> {
    List<ScheduleOverride> findAllByOwnerIdOrderByWeekStartAscIdAsc(UUID ownerId);

    List<ScheduleOverride> findAllByOwnerIdAndWeekStartGreaterThanEqual(UUID ownerId, LocalDate from);
}
