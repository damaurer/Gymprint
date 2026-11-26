package app.gymprint.workout.repository;

import app.gymprint.repository.OwnedRepository;
import app.gymprint.workout.domain.LoggedSet;

/** Sätze einer Person für Korrekturen je Satz (#64); gelesen und gelöscht werden sie sonst mit ihrer Einheit. */
public interface LoggedSetRepository extends OwnedRepository<LoggedSet> {}
