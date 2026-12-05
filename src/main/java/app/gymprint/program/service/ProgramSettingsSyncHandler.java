package app.gymprint.program.service;

import app.gymprint.program.domain.ProgramSettings;
import app.gymprint.program.repository.ProgramSettingsRepository;
import app.gymprint.sync.service.ConflictRule;
import app.gymprint.sync.service.EntitySyncHandler;
import app.gymprint.sync.service.FieldClocks;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.sync.service.SyncErrors;
import app.gymprint.sync.service.SyncOperation;
import app.gymprint.sync.service.SyncOperationType;
import app.gymprint.sync.service.SyncOutcome;
import app.gymprint.sync.service.SyncProperties;
import app.gymprint.web.rest.errors.NotFoundException;
import app.gymprint.workout.service.WorkoutCodec;
import java.time.Clock;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.function.Consumer;
import org.springframework.stereotype.Component;

/**
 * Einstellungen zum Programm in der Synchronisation (#106): Geräte ändern nur „Automatisch nach Leistung“
 * (FA-PROG-20), „neuester gewinnt“. Genau ein Datensatz je Person (ID = Profil-ID); anlegen darf ihn auch das Gerät.
 * Entscheidung, Anlass und Zähler schreibt nur der Server (#107 ff.).
 */
@Component
public class ProgramSettingsSyncHandler extends EntitySyncHandler<ProgramSettings> {

    public static final String ENTITY = "program-settings";

    static final Set<String> FIELDS = Set.of("autoUpdate");

    private final ProgramSettingsRepository settings;
    private final ProgramRulesService rules;

    ProgramSettingsSyncHandler(ProgramSettingsRepository settings, ProgramRulesService rules, SyncChangeRecorder changes, Clock clock, SyncProperties properties) {
        super(changes, clock, properties);
        this.settings = settings;
        this.rules = rules;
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
        if (!ownerId.equals(operation.id())) {
            throw new NotFoundException();
        }
        return super.apply(ownerId, operation);
    }

    @Override
    protected Set<String> fields() {
        return FIELDS;
    }

    @Override
    protected Optional<ProgramSettings> find(UUID ownerId, UUID id) {
        return settings.findByIdAndOwnerId(id, ownerId);
    }

    @Override
    protected boolean idTaken(UUID id) {
        return settings.existsById(id);
    }

    @Override
    protected ProgramSettings newEntity(UUID ownerId, UUID id) {
        return new ProgramSettings(ownerId);
    }

    @Override
    protected void set(ProgramSettings entity, String field, Object value) {
        entity.changeAutoUpdate(WorkoutCodec.bool(value));
    }

    @Override
    protected Map<String, Object> fieldsOf(ProgramSettings entity) {
        Map<String, Object> fields = new LinkedHashMap<>();
        fields.put("autoUpdate", entity.isAutoUpdate());
        fields.put("lastDecision", entity.getLastDecision());
        fields.put("lastDecisionOutcome", entity.getLastDecisionOutcome());
        fields.put("lastDecisionSignals", entity.getLastDecisionSignals());
        fields.put("lastDecisionAt", entity.getLastDecisionAt() == null ? null : entity.getLastDecisionAt().toString());
        fields.put("lastAutoProposalAt", entity.getLastAutoProposalAt() == null ? null : entity.getLastAutoProposalAt().toString());
        fields.put("manualTriggers", entity.getManualTriggers());
        fields.put("manualTriggersOn", entity.getManualTriggersOn() == null ? null : entity.getManualTriggersOn().toString());
        fields.put("gymId", entity.getGymId());
        // Höchstzahl je Tag aus der Administration (#110), Stand beim Lesen
        fields.put("manualLimit", rules.current().manualLimit());
        return fields;
    }

    @Override
    protected FieldClocks clocks(ProgramSettings entity) {
        return FieldClocks.parse(entity.getFieldClock());
    }

    @Override
    protected void setClocks(ProgramSettings entity, FieldClocks clocks) {
        entity.changeFieldClock(clocks.format());
    }

    @Override
    protected ProgramSettings save(ProgramSettings entity) {
        return settings.saveAndFlush(entity);
    }

    @Override
    protected void delete(ProgramSettings entity) {
        throw SyncErrors.operationNotAllowed();
    }

    @Override
    protected void forEach(UUID ownerId, Consumer<ProgramSettings> action) {
        settings.findByIdAndOwnerId(ownerId, ownerId).ifPresent(action);
    }
}
