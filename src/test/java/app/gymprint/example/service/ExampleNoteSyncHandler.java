package app.gymprint.example.service;

import app.gymprint.example.domain.ExampleNote;
import app.gymprint.example.repository.ExampleNoteRepository;
import app.gymprint.sync.service.ConflictRule;
import app.gymprint.sync.service.EntitySyncHandler;
import app.gymprint.sync.service.FieldClocks;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.sync.service.SyncProperties;
import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import java.time.Clock;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.function.Consumer;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;

/**
 * Vorlage für einen {@link app.gymprint.sync.service.SyncHandler} (#48): Notizen mit „neuester gewinnt“ je Feld. Ein
 * echtes Modul schreibt nur Laden, Speichern, Löschen und die Felder seiner Entität.
 */
@Component
public class ExampleNoteSyncHandler extends EntitySyncHandler<ExampleNote> {

    public static final String ENTITY = "example-note";

    private final ExampleNoteRepository notes;

    public ExampleNoteSyncHandler(ExampleNoteRepository notes, SyncChangeRecorder changes, Clock clock, SyncProperties properties) {
        super(changes, clock, properties);
        this.notes = notes;
    }

    @Override
    public String entity() {
        return ENTITY;
    }

    @Override
    public ConflictRule conflictRule() {
        return ConflictRule.FIELD_LATEST_WINS;
    }

    @Override
    protected Set<String> fields() {
        return Set.of("text", "color");
    }

    @Override
    protected Optional<ExampleNote> find(UUID ownerId, UUID id) {
        return notes.findByIdAndOwnerId(id, ownerId);
    }

    @Override
    protected boolean idTaken(UUID id) {
        return notes.existsById(id);
    }

    @Override
    protected ExampleNote newEntity(UUID ownerId, UUID id) {
        return new ExampleNote(id, ownerId, "");
    }

    @Override
    protected void set(ExampleNote note, String field, Object value) {
        switch (field) {
            case "text" -> {
                if (!(value instanceof String text) || text.length() > 500) {
                    throw new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.VALIDATION, "error.validation");
                }
                note.changeText(text);
            }
            case "color" -> note.changeColor(value == null ? null : value.toString());
            default -> throw new IllegalArgumentException(field);
        }
    }

    @Override
    protected Map<String, Object> fieldsOf(ExampleNote note) {
        Map<String, Object> fields = new LinkedHashMap<>();
        fields.put("text", note.getText());
        fields.put("color", note.getColor());
        return fields;
    }

    @Override
    protected FieldClocks clocks(ExampleNote note) {
        return FieldClocks.parse(note.getFieldClock());
    }

    @Override
    protected void setClocks(ExampleNote note, FieldClocks clocks) {
        note.changeFieldClock(clocks.format());
    }

    @Override
    protected ExampleNote save(ExampleNote note) {
        return notes.saveAndFlush(note);
    }

    @Override
    protected void delete(ExampleNote note) {
        notes.deleteByIdAndOwnerId(note.getId(), note.getOwnerId());
    }

    @Override
    protected void forEach(UUID ownerId, Consumer<ExampleNote> action) {
        notes.findAllByOwnerIdOrderByCreatedAtAsc(ownerId).forEach(action);
    }
}
