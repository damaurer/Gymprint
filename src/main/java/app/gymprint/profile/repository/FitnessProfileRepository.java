package app.gymprint.profile.repository;

import app.gymprint.profile.domain.FitnessProfile;
import app.gymprint.repository.OwnedRepository;

/** Fitnessprofil (#105); genau ein Datensatz je Person, ID = Profil-ID. */
public interface FitnessProfileRepository extends OwnedRepository<FitnessProfile> {}
