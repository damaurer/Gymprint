package app.gymprint.program.service;

import app.gymprint.program.domain.ProgramDay;
import app.gymprint.program.repository.ProgramDayRepository;
import app.gymprint.sync.service.ConflictRule;
import app.gymprint.sync.service.EntitySyncHandler;
import app.gymprint.sync.service.FieldClocks;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.sync.service.SyncErrors;
import app.gymprint.sync.service.SyncOperation;
import app.gymprint.sync.service.SyncOperationType;
import app.gymprint.sync.service.SyncOutcome;
import app.gymprint.sync.service.SyncProperties;
import app.gymprint.sync.service.SyncStatus;
import app.gymprint.workout.service.WorkoutCodec;
import java.time.Clock;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.function.Consumer;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Component;

/**
 * Trainingstage in der Synchronisation (#106): Geräte ändern nur den Wochentag („Dauerhaft verschieben“ bzw. dauerhaft
 * tauschen, FA-DAY-02), „neuester gewinnt“. Anlegen und Löschen nur über {@link ProgramService#activate}. Jede
 * dauerhafte Verschiebung landet im Protokoll manueller Änderungen (FA-PROG-19) und plant die Erinnerungen neu.
 */
@Component
public class ProgramDaySyncHandler extends EntitySyncHandler<ProgramDay> {

    public static final String ENTITY = "program-day";

    static final Set<String> FIELDS = Set.of("weekday");

    private final ProgramDayRepository days;
    private final ManualChanges manualChanges;
    private final ApplicationEventPublisher publisher;

    ProgramDaySyncHandler(ProgramDayRepository days, ManualChanges manualChanges, ApplicationEventPublisher publisher, SyncChangeRecorder changes, Clock clock, SyncProperties properties) {
        super(changes, clock, properties);
        this.days = days;
        this.manualChanges = manualChanges;
        this.publisher = publisher;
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
        if (operation.op() == SyncOperationType.DELETE || operation.op() == SyncOperationType.COMMUNITY) {
            throw SyncErrors.operationNotAllowed();
        }
        Integer before = find(ownerId, operation.id()).map(ProgramDay::getWeekday).orElse(null);
        SyncOutcome outcome = super.apply(ownerId, operation);
        if (outcome.status() == SyncStatus.APPLIED) {
            Integer after = find(ownerId, operation.id()).map(ProgramDay::getWeekday).orElse(null);
            if (!Objects.equals(before, after)) {
                manualChanges.weekdayChanged(ownerId, operation.id(), before, after);
                publisher.publishEvent(new ProgramScheduleChanged(ownerId));
            }
        }
        return outcome;
    }

    @Override
    protected Set<String> fields() {
        return FIELDS;
    }

    @Override
    protected Optional<ProgramDay> find(UUID ownerId, UUID id) {
        return days.findByIdAndOwnerId(id, ownerId);
    }

    @Override
    protected boolean idTaken(UUID id) {
        return days.existsById(id);
    }

    @Override
    protected ProgramDay newEntity(UUID ownerId, UUID id) {
        throw SyncErrors.operationNotAllowed();
    }

    @Override
    protected void set(ProgramDay day, String field, Object value) {
        if (!"weekday".equals(field)) {
            throw new IllegalArgumentException(field);
        }
        day.changeWeekday(value == null ? null : WorkoutCodec.integer(value, 1, 7));
    }

    @Override
    protected Map<String, Object> fieldsOf(ProgramDay day) {
        Map<String, Object> fields = new LinkedHashMap<>();
        fields.put("versionId", day.getVersionId());
        fields.put("planId", day.getPlanId());
        fields.put("label", day.getLabel());
        fields.put("weekday", day.getWeekday());
        fields.put("position", day.getPosition());
        return fields;
    }

    @Override
    protected FieldClocks clocks(ProgramDay day) {
        return FieldClocks.parse(day.getFieldClock());
    }

    @Override
    protected void setClocks(ProgramDay day, FieldClocks clocks) {
        day.changeFieldClock(clocks.format());
    }

    @Override
    protected ProgramDay save(ProgramDay day) {
        return days.saveAndFlush(day);
    }

    @Override
    protected void delete(ProgramDay day) {
        throw SyncErrors.operationNotAllowed();
    }

    @Override
    protected void forEach(UUID ownerId, Consumer<ProgramDay> action) {
        days.findAllByOwnerIdOrderByVersionIdAscPositionAsc(ownerId).forEach(action);
    }
}
