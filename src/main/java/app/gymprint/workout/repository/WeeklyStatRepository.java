package app.gymprint.workout.repository;

import app.gymprint.repository.OwnedRepository;
import app.gymprint.workout.domain.WeeklyStat;
import java.time.LocalDate;
import java.util.Collection;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

/** Wochenwerte einer Person (#77); nur eigentümergebundene Methoden (ADR 0018). */
public interface WeeklyStatRepository extends OwnedRepository<WeeklyStat> {
    List<WeeklyStat> findAllByOwnerIdOrderByWeekStartAsc(UUID ownerId);

    /** Mehrere Wochen auf einmal, für eine Seite der Änderungsfolge (#257). */
    List<WeeklyStat> findAllByOwnerIdAndIdIn(UUID ownerId, Collection<UUID> ids);

    List<WeeklyStat> findAllByOwnerIdAndWeekStartBetweenOrderByWeekStartAsc(UUID ownerId, LocalDate from, LocalDate to);

    /** Erste Woche; alle Wochen einer Person haben dieselbe Grundlage, daher reicht sie für die Prüfung. */
    Optional<WeeklyStat> findFirstByOwnerIdOrderByWeekStartAsc(UUID ownerId);
}
