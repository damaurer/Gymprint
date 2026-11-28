package app.gymprint.profile.service;

import app.gymprint.profile.domain.BodyMeasurement;
import app.gymprint.profile.domain.ProfileSection;
import app.gymprint.profile.repository.BodyMeasurementRepository;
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
import java.math.BigDecimal;
import java.time.Clock;
import java.time.LocalDate;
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
 * Körpermessungen in der Synchronisation (#105, FA-FIT-05): „neuester gewinnt“ je Feld, ID aus Person und Datum
 * ({@link ProfileIds#bodyMeasurement}, sonst 404), das Datum ändert sich nie. Gewicht und Körperfett setzen nur mit
 * Einwilligung (403 {@code health-consent-required}); Leeren und Löschen gehen immer.
 */
@Component
public class BodyMeasurementSyncHandler extends ProfileEntitySyncHandler<BodyMeasurement> {

    public static final String ENTITY = "body-measurement";

    static final Set<String> FIELDS = Set.of("date", "weightKg", "bodyFatPct");

    private final BodyMeasurementRepository measurements;
    private final HealthConsents consents;
    private final SyncChangeRecorder changes;

    BodyMeasurementSyncHandler(
        BodyMeasurementRepository measurements,
        HealthConsents consents,
        ProvenanceService provenance,
        SyncChangeRecorder changes,
        Clock clock,
        SyncProperties properties,
        ApplicationEventPublisher events
    ) {
        super(changes, clock, properties, provenance, events);
        this.measurements = measurements;
        this.consents = consents;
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
        if (operation.op() == SyncOperationType.CREATE && find(ownerId, operation.id()).isEmpty()) {
            LocalDate date = ProfileValues.date(operation.patchOrEmpty().get("date"));
            if (!ProfileIds.bodyMeasurement(ownerId, date).equals(operation.id())) {
                throw new NotFoundException();
            }
        }
        return super.apply(ownerId, operation);
    }

    @Override
    protected Set<ProfileSection> sections(Collection<String> fields) {
        return Set.of(ProfileSection.BODY);
    }

    @Override
    protected Set<String> fields() {
        return FIELDS;
    }

    @Override
    protected Optional<BodyMeasurement> find(UUID ownerId, UUID id) {
        return measurements.findByIdAndOwnerId(id, ownerId);
    }

    @Override
    protected boolean idTaken(UUID id) {
        return measurements.existsById(id);
    }

    @Override
    protected BodyMeasurement newEntity(UUID ownerId, UUID id) {
        return new BodyMeasurement(id, ownerId);
    }

    @Override
    protected void set(BodyMeasurement entity, String field, Object value) {
        switch (field) {
            case "date" -> {
                LocalDate date = ProfileValues.date(value);
                if (entity.getMeasuredOn() != null && !entity.getMeasuredOn().equals(date)) {
                    throw ProfileValues.invalid();
                }
                entity.changeMeasuredOn(date);
            }
            case "weightKg" -> entity.changeWeightKg(health(entity, ProfileValues.optionalDecimal(value, ProfileValues.MIN_WEIGHT, ProfileValues.MAX_WEIGHT)));
            case "bodyFatPct" -> entity.changeBodyFatPct(health(entity, ProfileValues.optionalDecimal(value, new BigDecimal("2"), ProfileValues.MAX_BODY_FAT)));
            default -> throw new IllegalArgumentException(field);
        }
    }

    private BigDecimal health(BodyMeasurement entity, BigDecimal value) {
        if (value != null) {
            consents.require(entity.getOwnerId());
        }
        return value;
    }

    @Override
    protected Map<String, Object> fieldsOf(BodyMeasurement entity) {
        return fieldsOfMeasurement(entity);
    }

    static Map<String, Object> fieldsOfMeasurement(BodyMeasurement entity) {
        Map<String, Object> fields = new LinkedHashMap<>();
        fields.put("date", entity.getMeasuredOn().toString());
        fields.put("weightKg", ProfileValues.number(entity.getWeightKg()));
        fields.put("bodyFatPct", ProfileValues.number(entity.getBodyFatPct()));
        return fields;
    }

    @Override
    protected FieldClocks clocks(BodyMeasurement entity) {
        return FieldClocks.parse(entity.getFieldClock());
    }

    @Override
    protected void setClocks(BodyMeasurement entity, FieldClocks clocks) {
        entity.changeFieldClock(clocks.format());
    }

    @Override
    protected BodyMeasurement save(BodyMeasurement entity) {
        if (entity.getMeasuredOn() == null) {
            throw ProfileValues.invalid();
        }
        return measurements.saveAndFlush(entity);
    }

    @Override
    protected void delete(BodyMeasurement entity) {
        measurements.deleteByIdAndOwnerId(entity.getId(), entity.getOwnerId());
    }

    @Override
    protected void forEach(UUID ownerId, Consumer<BodyMeasurement> action) {
        measurements.findAllByOwnerIdOrderByMeasuredOnAsc(ownerId).forEach(action);
    }

    /** Löscht alle Messungen außerhalb der Warteschlange (Widerruf mit Löschen) und meldet es der Änderungsfolge. */
    void removeAll(UUID ownerId) {
        for (BodyMeasurement measurement : measurements.findAllByOwnerIdOrderByMeasuredOnAsc(ownerId)) {
            measurements.deleteByIdAndOwnerId(measurement.getId(), ownerId);
            changes.record(ownerId, ENTITY, measurement.getId(), SyncChangeKind.DELETED, measurement.getVersion() + 1);
        }
    }

    /** Legt eine importierte Messung an und meldet sie der Änderungsfolge. */
    void createImported(UUID ownerId, LocalDate date, BigDecimal weightKg, BigDecimal bodyFatPct) {
        BodyMeasurement measurement = new BodyMeasurement(ProfileIds.bodyMeasurement(ownerId, date), ownerId);
        measurement.changeMeasuredOn(date);
        measurement.changeWeightKg(weightKg);
        measurement.changeBodyFatPct(bodyFatPct);
        BodyMeasurement saved = measurements.saveAndFlush(measurement);
        changes.record(ownerId, ENTITY, saved.getId(), SyncChangeKind.CREATED, saved.getVersion());
    }
}
