package app.gymprint.profile.repository;

import app.gymprint.profile.domain.TrainingNote;
import app.gymprint.repository.OwnedRepository;
import java.util.List;
import java.util.UUID;

/** Notizen zum Training (#105). */
public interface TrainingNoteRepository extends OwnedRepository<TrainingNote> {
    List<TrainingNote> findAllByOwnerIdOrderByCreatedAtAscIdAsc(UUID ownerId);
}
