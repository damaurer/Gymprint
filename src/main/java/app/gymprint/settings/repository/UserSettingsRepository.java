package app.gymprint.settings.repository;

import app.gymprint.repository.OwnedRepository;
import app.gymprint.settings.domain.UserSettings;

/** Einstellungen; je Person höchstens ein Datensatz mit ID = Profil-ID (#51). */
public interface UserSettingsRepository extends OwnedRepository<UserSettings> {}
