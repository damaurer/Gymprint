package app.gymprint.nutrition.repository;

import app.gymprint.nutrition.domain.FoodEntry;
import app.gymprint.repository.OwnedRepository;
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

/** Ernährungseinträge (#93). */
public interface FoodEntryRepository extends OwnedRepository<FoodEntry> {
    List<FoodEntry> findAllByOwnerIdOrderByDateAscIdAsc(UUID ownerId);

    List<FoodEntry> findAllByOwnerIdAndDateBetweenOrderByDateAscIdAsc(UUID ownerId, LocalDate from, LocalDate to);
}
