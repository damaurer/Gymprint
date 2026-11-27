package app.gymprint.nutrition.repository;

import app.gymprint.nutrition.domain.NutritionDay;
import app.gymprint.repository.OwnedRepository;
import java.time.LocalDate;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

/** Ernährungstage (#93); je Person und Datum höchstens einer. */
public interface NutritionDayRepository extends OwnedRepository<NutritionDay> {
    Optional<NutritionDay> findByOwnerIdAndDate(UUID ownerId, LocalDate date);

    List<NutritionDay> findAllByOwnerIdOrderByDateAsc(UUID ownerId);

    List<NutritionDay> findAllByOwnerIdAndDateBetweenOrderByDateAsc(UUID ownerId, LocalDate from, LocalDate to);
}
