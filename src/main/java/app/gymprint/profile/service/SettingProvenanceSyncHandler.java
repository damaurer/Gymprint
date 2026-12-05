package app.gymprint.profile.service;

import app.gymprint.profile.domain.SettingProvenance;
import app.gymprint.profile.repository.SettingProvenanceRepository;
import app.gymprint.sync.service.ConflictRule;
import app.gymprint.sync.service.SyncErrors;
import app.gymprint.sync.service.SyncHandler;
import app.gymprint.sync.service.SyncOperation;
import app.gymprint.sync.service.SyncOutcome;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import java.util.function.Consumer;
import org.springframework.stereotype.Component;

/** Herkunft je Abschnitt (#105, E-28): schreibt nur der Server, Geräte spiegeln sie für „aus dem Gespräch“. */
@Component
public class SettingProvenanceSyncHandler implements SyncHandler {

    public static final String ENTITY = "setting-provenance";

    private final SettingProvenanceRepository provenances;

    SettingProvenanceSyncHandler(SettingProvenanceRepository provenances) {
        this.provenances = provenances;
    }

    @Override
    public String entity() {
        return ENTITY;
    }

    @Override
    public ConflictRule conflictRule() {
        return ConflictRule.SERVER_ONLY;
    }

    @Override
    public SyncOutcome apply(UUID ownerId, SyncOperation operation) {
        throw SyncErrors.operationNotAllowed();
    }

    @Override
    public Optional<Map<String, Object>> read(UUID ownerId, UUID id) {
        return provenances.findByIdAndOwnerId(id, ownerId).map(SettingProvenanceSyncHandler::state);
    }

    @Override
    public void snapshot(UUID ownerId, Consumer<Map<String, Object>> sink) {
        provenances.findAllByOwnerIdOrderBySectionAsc(ownerId).forEach(provenance -> sink.accept(state(provenance)));
    }

    static Map<String, Object> state(SettingProvenance provenance) {
        Map<String, Object> state = new LinkedHashMap<>();
        state.put("id", provenance.getId());
        state.put("version", provenance.getVersion());
        state.put("section", provenance.getSection());
        state.put("origin", provenance.getOrigin());
        state.put("recordedAt", provenance.getRecordedAt().toString());
        state.put("quote", provenance.getQuote());
        return state;
    }
}
