package app.gymprint.program.repository;

import app.gymprint.program.domain.ProgramSettings;
import app.gymprint.repository.OwnedRepository;

/** Einstellungen zum Programm (#106), genau eine je Person. */
public interface ProgramSettingsRepository extends OwnedRepository<ProgramSettings> {}
