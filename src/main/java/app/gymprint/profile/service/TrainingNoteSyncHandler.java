package app.gymprint.profile.service;

import app.gymprint.profile.domain.NoteOrigin;
import app.gymprint.profile.domain.ProfileSection;
import app.gymprint.profile.domain.TrainingNote;
import app.gymprint.profile.repository.TrainingNoteRepository;
import app.gymprint.sync.service.ConflictRule;
import app.gymprint.sync.service.FieldClocks;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.sync.service.SyncErrors;
import app.gymprint.sync.service.SyncOperation;
import app.gymprint.sync.service.SyncOperationType;
import app.gymprint.sync.service.SyncOutcome;
import app.gymprint.sync.service.SyncProperties;
import java.time.Clock;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.function.Consumer;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Component;

/**
 * Notizen zum Training in der Synchronisation (#105): Text und „aktiv“, „neuester gewinnt“ je Feld. Selbst angelegte
 * Notizen haben die Herkunft {@code manual}; Notizen aus dem Gespräch legt der Server an (#112).
 */
@Component
public class TrainingNoteSyncHandler extends ProfileEntitySyncHandler<TrainingNote> {

    public static final String ENTITY = "training-note";

    static final Set<String> FIELDS = Set.of("text", "active");

    private final TrainingNoteRepository notes;
    private final SyncChangeRecorder changes;

    TrainingNoteSyncHandler(TrainingNoteRepository notes, ProvenanceService provenance, SyncChangeRecorder changes, Clock clock, SyncProperties properties, ApplicationEventPublisher events) {
        super(changes, clock, properties, provenance, events);
        this.notes = notes;
        this.changes = changes;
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
    public SyncOutcome apply(UUID ownerId, SyncOperation operation) {
        if (operation.op() == SyncOperationType.COMMUNITY) {
            throw SyncErrors.operationNotAllowed();
        }
        return super.apply(ownerId, operation);
    }

    @Override
    protected Set<ProfileSection> sections(Collection<String> fields) {
        return Set.of(ProfileSection.NOTES);
    }

    @Override
    protected Set<String> fields() {
        return FIELDS;
    }

    @Override
    protected Optional<TrainingNote> find(UUID ownerId, UUID id) {
        return notes.findByIdAndOwnerId(id, ownerId);
    }

    @Override
    protected boolean idTaken(UUID id) {
        return notes.existsById(id);
    }

    @Override
    protected TrainingNote newEntity(UUID ownerId, UUID id) {
        TrainingNote note = new TrainingNote(id, ownerId);
        note.changeOrigin(NoteOrigin.MANUAL.wire());
        return note;
    }

    @Override
    protected void set(TrainingNote entity, String field, Object value) {
        switch (field) {
            case "text" -> entity.changeText(ProfileValues.requiredText(value, ProfileValues.MAX_NOTE));
            case "active" -> entity.changeActive(ProfileValues.bool(value));
            default -> throw new IllegalArgumentException(field);
        }
    }

    @Override
    protected Map<String, Object> fieldsOf(TrainingNote entity) {
        return fieldsOfNote(entity);
    }

    static Map<String, Object> fieldsOfNote(TrainingNote entity) {
        Map<String, Object> fields = new LinkedHashMap<>();
        fields.put("text", entity.getText());
        fields.put("origin", entity.getOrigin());
        fields.put("active", entity.isActive());
        fields.put("createdAt", entity.getCreatedAt() == null ? null : entity.getCreatedAt().toString());
        return fields;
    }

    @Override
    protected FieldClocks clocks(TrainingNote entity) {
        return FieldClocks.parse(entity.getFieldClock());
    }

    @Override
    protected void setClocks(TrainingNote entity, FieldClocks clocks) {
        entity.changeFieldClock(clocks.format());
    }

    @Override
    protected TrainingNote save(TrainingNote entity) {
        if (entity.getText() == null) {
            throw ProfileValues.invalid();
        }
        return notes.saveAndFlush(entity);
    }

    @Override
    protected void delete(TrainingNote entity) {
        notes.deleteByIdAndOwnerId(entity.getId(), entity.getOwnerId());
    }

    @Override
    protected void forEach(UUID ownerId, Consumer<TrainingNote> action) {
        notes.findAllByOwnerIdOrderByCreatedAtAscIdAsc(ownerId).forEach(action);
    }

    /** Legt eine Notiz außerhalb der Warteschlange an (Gespräch #112, Import). */
    TrainingNote create(UUID ownerId, UUID id, String text, String origin, boolean active) {
        TrainingNote note = new TrainingNote(id, ownerId);
        note.changeText(text);
        note.changeOrigin(origin);
        note.changeActive(active);
        TrainingNote saved = notes.saveAndFlush(note);
        changes.record(ownerId, ENTITY, saved.getId(), SyncChangeKind.CREATED, saved.getVersion());
        return saved;
    }
}
