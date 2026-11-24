package app.gymprint.example.service;

import app.gymprint.example.domain.ExampleNote;
import app.gymprint.example.repository.ExampleNoteRepository;
import java.util.Optional;
import java.util.UUID;
import org.springframework.orm.ObjectOptimisticLockingFailureException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** Der Eigentümer kommt immer vom Aufrufer aus dem Sicherheitskontext, nie aus dem Request-Inhalt. */
@Service
@Transactional(readOnly = true)
public class ExampleNoteService {

    private final ExampleNoteRepository notes;

    public ExampleNoteService(ExampleNoteRepository notes) {
        this.notes = notes;
    }

    /** Legt eine Notiz an; die ID darf der Client vorgeben (Offline-Erfassung), sonst erzeugt sie der Server. */
    @Transactional
    public ExampleNoteDto create(UUID ownerId, UUID id, String text) {
        UUID noteId = id != null ? id : UUID.randomUUID();
        return ExampleNoteDto.of(notes.save(new ExampleNote(noteId, ownerId, text)));
    }

    public Optional<ExampleNoteDto> find(UUID ownerId, UUID id) {
        return notes.findByIdAndOwnerId(id, ownerId).map(ExampleNoteDto::of);
    }

    /** Ändert den Text, wenn {@code expectedVersion} dem gespeicherten Stand entspricht; sonst Konflikt. */
    @Transactional
    public Optional<ExampleNoteDto> changeText(UUID ownerId, UUID id, long expectedVersion, String text) {
        return notes
            .findByIdAndOwnerId(id, ownerId)
            .map(note -> {
                if (note.getVersion() != expectedVersion) {
                    throw new ObjectOptimisticLockingFailureException(ExampleNote.class, id);
                }
                note.changeText(text);
                return ExampleNoteDto.of(notes.saveAndFlush(note));
            });
    }
}
