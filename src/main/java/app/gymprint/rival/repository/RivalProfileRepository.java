package app.gymprint.rival.repository;

import app.gymprint.repository.OwnedRepository;
import app.gymprint.rival.domain.RivalProfile;

/** Kontrahentenprofile (#115); je Person höchstens eines, ID = Profil-ID. */
public interface RivalProfileRepository extends OwnedRepository<RivalProfile> {}
