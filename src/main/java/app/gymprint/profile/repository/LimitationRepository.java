package app.gymprint.profile.repository;

import app.gymprint.profile.domain.Limitation;
import app.gymprint.repository.OwnedRepository;

/** Einschränkungen (#105); Gesundheitsangaben, nur das Modul {@code profile} greift zu (ArchUnit). */
public interface LimitationRepository extends OwnedRepository<Limitation> {}
