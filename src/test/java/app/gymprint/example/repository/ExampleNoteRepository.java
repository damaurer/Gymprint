package app.gymprint.example.repository;

import app.gymprint.example.domain.ExampleNote;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.repository.Repository;

/**
 * Nur eigentümergebundene Methoden. Bewusst {@link Repository} statt {@code JpaRepository}, damit kein
 * {@code findById} oder {@code findAll} ohne Eigentümer angeboten wird (Eigentümerprinzip, docs/02 §3.2).
 */
public interface ExampleNoteRepository extends Repository<ExampleNote, UUID> {
    ExampleNote save(ExampleNote note);

    /** Schreibt sofort, damit Version und {@code updatedAt} in der Antwort schon den neuen Stand zeigen. */
    ExampleNote saveAndFlush(ExampleNote note);

    Optional<ExampleNote> findByIdAndOwnerId(UUID id, UUID ownerId);

    List<ExampleNote> findAllByOwnerIdOrderByCreatedAtAsc(UUID ownerId);

    long deleteByIdAndOwnerId(UUID id, UUID ownerId);
}
