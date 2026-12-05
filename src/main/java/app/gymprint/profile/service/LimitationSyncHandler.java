package app.gymprint.profile.service;

import app.gymprint.profile.domain.AvoidedMovement;
import app.gymprint.profile.domain.BodyArea;
import app.gymprint.profile.domain.Limitation;
import app.gymprint.profile.domain.ProfileSection;
import app.gymprint.profile.repository.LimitationRepository;
import app.gymprint.sync.service.ConflictRule;
import app.gymprint.sync.service.FieldClocks;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.sync.service.SyncErrors;
import app.gymprint.sync.service.SyncOperation;
import app.gymprint.sync.service.SyncOperationType;
import app.gymprint.sync.service.SyncOutcome;
import app.gymprint.sync.service.SyncProperties;
import app.gymprint.web.rest.errors.NotFoundException;
import java.time.Clock;
import java.time.LocalDate;
import java.time.ZoneOffset;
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
 * Einschränkungen in der Synchronisation (#105, FA-FIT-07): genau ein Datensatz je Person (ID = Profil-ID, sonst 404),
 * „neuester gewinnt“ je Feld. Setzen nur mit Einwilligung (403 {@code health-consent-required}); Leeren und Löschen
 * gehen immer. {@code activeSince} setzt der Server, sobald etwas eingetragen ist.
 */
@Component
public class LimitationSyncHandler extends ProfileEntitySyncHandler<Limitation> {

    public static final String ENTITY = "limitation";

    static final Set<String> FIELDS = Set.of("bodyAreas", "avoidedMovements", "note");

    private final LimitationRepository limitations;
    private final HealthConsents consents;
    private final SyncChangeRecorder changes;
    private final Clock clock;

    LimitationSyncHandler(
        LimitationRepository limitations,
        HealthConsents consents,
        ProvenanceService provenance,
        SyncChangeRecorder changes,
        Clock clock,
        SyncProperties properties,
        ApplicationEventPublisher events
    ) {
        super(changes, clock, properties, provenance, events);
        this.limitations = limitations;
        this.consents = consents;
        this.changes = changes;
        this.clock = clock;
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
        if (!ownerId.equals(operation.id())) {
            throw new NotFoundException();
        }
        return super.apply(ownerId, operation);
    }

    @Override
    protected Set<ProfileSection> sections(Collection<String> fields) {
        return Set.of(ProfileSection.LIMITATIONS);
    }

    /** Einschränkungen (setzbar nur mit Einwilligung) sind wesentlich für das Programm (#109). */
    @Override
    protected boolean essential(SyncOperation operation, Set<String> applied) {
        return operation.op() == SyncOperationType.DELETE || applied.contains("bodyAreas") || applied.contains("avoidedMovements");
    }

    @Override
    protected Set<String> fields() {
        return FIELDS;
    }

    @Override
    protected Optional<Limitation> find(UUID ownerId, UUID id) {
        return limitations.findByIdAndOwnerId(id, ownerId);
    }

    @Override
    protected boolean idTaken(UUID id) {
        return limitations.existsById(id);
    }

    @Override
    protected Limitation newEntity(UUID ownerId, UUID id) {
        return new Limitation(ownerId);
    }

    @Override
    protected void set(Limitation entity, String field, Object value) {
        switch (field) {
            case "bodyAreas" -> entity.changeBodyAreas(health(entity, ProfileValues.wireList(BodyArea.class, value)));
            case "avoidedMovements" -> entity.changeAvoidedMovements(health(entity, ProfileValues.wireList(AvoidedMovement.class, value)));
            case "note" -> entity.changeNote(health(entity, ProfileValues.optionalText(value, ProfileValues.MAX_LIMITATION_NOTE)));
            default -> throw new IllegalArgumentException(field);
        }
    }

    private String health(Limitation entity, String value) {
        if (value != null) {
            consents.require(entity.getOwnerId());
        }
        return value;
    }

    @Override
    protected Map<String, Object> fieldsOf(Limitation entity) {
        return fieldsOfLimitation(entity);
    }

    static Map<String, Object> fieldsOfLimitation(Limitation entity) {
        Map<String, Object> fields = new LinkedHashMap<>();
        fields.put("bodyAreas", ProfileValues.list(entity.getBodyAreas()));
        fields.put("avoidedMovements", ProfileValues.list(entity.getAvoidedMovements()));
        fields.put("note", entity.getNote());
        fields.put("activeSince", entity.getActiveSince() == null ? null : entity.getActiveSince().toString());
        return fields;
    }

    @Override
    protected FieldClocks clocks(Limitation entity) {
        return FieldClocks.parse(entity.getFieldClock());
    }

    @Override
    protected void setClocks(Limitation entity, FieldClocks clocks) {
        entity.changeFieldClock(clocks.format());
    }

    @Override
    protected Limitation save(Limitation entity) {
        if (entity.isEmpty()) {
            entity.changeActiveSince(null);
        } else if (entity.getActiveSince() == null) {
            entity.changeActiveSince(LocalDate.ofInstant(clock.instant(), ZoneOffset.UTC));
        }
        return limitations.saveAndFlush(entity);
    }

    @Override
    protected void delete(Limitation entity) {
        limitations.deleteByIdAndOwnerId(entity.getId(), entity.getOwnerId());
    }

    @Override
    protected void forEach(UUID ownerId, Consumer<Limitation> action) {
        limitations.findByIdAndOwnerId(ownerId, ownerId).ifPresent(action);
    }

    /** Löscht die Einschränkungen außerhalb der Warteschlange (Widerruf mit Löschen). */
    void removeAll(UUID ownerId) {
        limitations
            .findByIdAndOwnerId(ownerId, ownerId)
            .ifPresent(limitation -> {
                limitations.deleteByIdAndOwnerId(limitation.getId(), ownerId);
                changes.record(ownerId, ENTITY, limitation.getId(), SyncChangeKind.DELETED, limitation.getVersion() + 1);
            });
    }

    /** Legt importierte Einschränkungen an (nur mit Einwilligung, prüft der Aufrufer). */
    void createImported(UUID ownerId, Map<String, Object> fields) {
        Limitation limitation = new Limitation(ownerId);
        fields.forEach((field, value) -> set(limitation, field, value));
        Limitation saved = save(limitation);
        changes.record(ownerId, ENTITY, saved.getId(), SyncChangeKind.CREATED, saved.getVersion());
    }
}
