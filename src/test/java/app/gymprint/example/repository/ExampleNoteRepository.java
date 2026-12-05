package app.gymprint.example.repository;

import app.gymprint.example.domain.ExampleNote;
import app.gymprint.repository.OwnedRepository;
import java.util.List;
import java.util.UUID;

/**
 * Nur eigentümergebundene Methoden: Die Basis {@link OwnedRepository} bietet bewusst kein {@code findById} oder
 * {@code findAll}; eigene Methoden tragen {@code OwnerId} im Namen (Eigentümerprinzip, docs/02 §3.2, #43).
 */
public interface ExampleNoteRepository extends OwnedRepository<ExampleNote> {
    List<ExampleNote> findAllByOwnerIdOrderByCreatedAtAsc(UUID ownerId);
}
