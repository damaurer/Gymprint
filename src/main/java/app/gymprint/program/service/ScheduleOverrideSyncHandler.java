package app.gymprint.program.service;

import app.gymprint.program.domain.ScheduleOverride;
import app.gymprint.program.repository.ProgramDayRepository;
import app.gymprint.program.repository.ScheduleOverrideRepository;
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
import app.gymprint.web.rest.errors.NotFoundException;
import app.gymprint.workout.service.WorkoutCodec;
import java.time.Clock;
import java.time.LocalDate;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.function.Consumer;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Component;

/**
 * Verschieben, Tauschen und Auslassen nur für eine Woche in der Synchronisation (#106, FA-DAY-02), auch offline:
 * „neuester gewinnt“ je Feld, Löschen nimmt die Änderung zurück. ID aus Person, Tag und Woche
 * ({@link ProgramIds#scheduleOverride}); Tag und Woche ändern sich danach nicht. Das neue Datum liegt in derselben
 * Woche; ausgelassen hat keins.
 */
@Component
public class ScheduleOverrideSyncHandler extends EntitySyncHandler<ScheduleOverride> {

    public static final String ENTITY = "schedule-override";

    static final Set<String> FIELDS = Set.of("programDayId", "weekStart", "kind", "newDate");
    private static final Set<String> CREATE_ONLY = Set.of("programDayId", "weekStart");

    private final ScheduleOverrideRepository overrides;
    private final ProgramDayRepository days;
    private final ApplicationEventPublisher publisher;

    ScheduleOverrideSyncHandler(
        ScheduleOverrideRepository overrides,
        ProgramDayRepository days,
        ApplicationEventPublisher publisher,
        SyncChangeRecorder changes,
        Clock clock,
        SyncProperties properties
    ) {
        super(changes, clock, properties);
        this.overrides = overrides;
        this.days = days;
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
        if (operation.op() == SyncOperationType.COMMUNITY) {
            throw SyncErrors.operationNotAllowed();
        }
        SyncOutcome outcome = super.apply(ownerId, operation);
        if (outcome.status() == SyncStatus.APPLIED) {
            publisher.publishEvent(new ProgramScheduleChanged(ownerId));
        }
        return outcome;
    }

    @Override
    protected Set<String> fields() {
        return FIELDS;
    }

    @Override
    protected Optional<ScheduleOverride> find(UUID ownerId, UUID id) {
        return overrides.findByIdAndOwnerId(id, ownerId);
    }

    @Override
    protected boolean idTaken(UUID id) {
        return overrides.existsById(id);
    }

    @Override
    protected ScheduleOverride newEntity(UUID ownerId, UUID id) {
        return new ScheduleOverride(id, ownerId);
    }

    @Override
    protected void set(ScheduleOverride override, String field, Object value) {
        if (CREATE_ONLY.contains(field)) {
            Object current = "programDayId".equals(field) ? override.getProgramDayId() : override.getWeekStart();
            if (!override.isNew()) {
                // Unverändert mitgeschickt (z. B. nach verlorener Quittung) ist erlaubt
                if (current != null && current.toString().equals(String.valueOf(value))) {
                    return;
                }
                throw SyncErrors.operationNotAllowed();
            }
        }
        switch (field) {
            case "programDayId" -> {
                UUID dayId = WorkoutCodec.uuid(value, true);
                if (!days.existsByIdAndOwnerId(dayId, override.getOwnerId())) {
                    throw new NotFoundException();
                }
                override.changeProgramDayId(dayId);
            }
            case "weekStart" -> override.changeWeekStart(WorkoutCodec.date(value));
            case "kind" -> {
                try {
                    override.changeKind(ScheduleRules.OverrideKind.parse(String.valueOf(value)).wire());
                } catch (IllegalArgumentException e) {
                    throw ProgramErrors.invalid();
                }
            }
            case "newDate" -> override.changeNewDate(value == null ? null : WorkoutCodec.date(value));
            default -> throw new IllegalArgumentException(field);
        }
    }

    @Override
    protected Map<String, Object> fieldsOf(ScheduleOverride override) {
        Map<String, Object> fields = new LinkedHashMap<>();
        fields.put("programDayId", override.getProgramDayId());
        fields.put("weekStart", override.getWeekStart() == null ? null : override.getWeekStart().toString());
        fields.put("kind", override.getKind());
        fields.put("newDate", override.getNewDate() == null ? null : override.getNewDate().toString());
        return fields;
    }

    @Override
    protected FieldClocks clocks(ScheduleOverride override) {
        return FieldClocks.parse(override.getFieldClock());
    }

    @Override
    protected void setClocks(ScheduleOverride override, FieldClocks clocks) {
        override.changeFieldClock(clocks.format());
    }

    @Override
    protected ScheduleOverride save(ScheduleOverride override) {
        LocalDate week = override.getWeekStart();
        if (override.getProgramDayId() == null || week == null || override.getKind() == null) {
            throw ProgramErrors.invalid();
        }
        if (!override.getId().equals(ProgramIds.scheduleOverride(override.getOwnerId(), override.getProgramDayId(), week))) {
            throw ProgramErrors.invalid();
        }
        boolean skipped = ScheduleRules.OverrideKind.SKIPPED.wire().equals(override.getKind());
        LocalDate date = override.getNewDate();
        if (skipped) {
            override.changeNewDate(null);
        } else if (date == null || date.isBefore(week) || date.isAfter(week.plusDays(6))) {
            throw ProgramErrors.invalid();
        }
        return overrides.saveAndFlush(override);
    }

    @Override
    protected void delete(ScheduleOverride override) {
        overrides.deleteByIdAndOwnerId(override.getId(), override.getOwnerId());
    }

    @Override
    protected void forEach(UUID ownerId, Consumer<ScheduleOverride> action) {
        overrides.findAllByOwnerIdOrderByWeekStartAscIdAsc(ownerId).forEach(action);
    }
}
