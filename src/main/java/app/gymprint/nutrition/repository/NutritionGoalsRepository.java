package app.gymprint.nutrition.repository;

import app.gymprint.nutrition.domain.NutritionGoals;
import app.gymprint.repository.OwnedRepository;

/** Tagesziele (#93); genau ein Datensatz je Person, ID = Profil-ID ({@code findByIdAndOwnerId(ownerId, ownerId)}). */
public interface NutritionGoalsRepository extends OwnedRepository<NutritionGoals> {}
