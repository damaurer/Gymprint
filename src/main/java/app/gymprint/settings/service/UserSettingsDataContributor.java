package app.gymprint.settings.service;

import app.gymprint.account.data.ImportMode;
import app.gymprint.account.data.ImportResult;
import app.gymprint.account.data.UserDataContributor;
import app.gymprint.account.data.UserDataOrder;
import app.gymprint.account.data.UserDataReader;
import app.gymprint.account.data.UserDataWriter;
import app.gymprint.settings.domain.UserSettings;
import app.gymprint.settings.repository.UserSettingsRepository;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.web.rest.errors.GymprintException;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Component;

/**
 * Datenvertrag der Einstellungen (#51): Export ohne Eigentümer und Feld-Uhren; der Import legt die Einstellungen nur an,
 * wenn es noch keine gibt, damit eine alte Sicherung keine neueren Einstellungen überschreibt (#94, ADR 0026).
 */
@Component
class UserSettingsDataContributor implements UserDataContributor {

    static final String SECTION = "settings";
    static final String TYPE = "settings";

    private final UserSettingsRepository settings;
    private final UserSettingsSyncHandler handler;
    private final SyncChangeRecorder changes;
    private final ApplicationEventPublisher events;

    UserSettingsDataContributor(
        UserSettingsRepository settings,
        UserSettingsSyncHandler handler,
        SyncChangeRecorder changes,
        ApplicationEventPublisher events
    ) {
        this.settings = settings;
        this.handler = handler;
        this.changes = changes;
        this.events = events;
    }

    /** Format im Export; Feldnamen wie im Sync-Protokoll. */
    record SettingsRecord(
        String weightUnit,
        String theme,
        String language,
        Boolean reduceMotion,
        Integer weekStart,
        Boolean aiEnabled,
        Boolean logEffort,
        Boolean logNote,
        Integer undoSeconds,
        Boolean reminderEnabled,
        String reminderTime,
        Integer reminderDays,
        Boolean notifyPlanProposal,
        Boolean notifyProposalExpiring,
        Boolean notifyCoachAnswer,
        Boolean singleKeyShortcuts
    ) {
        static SettingsRecord of(UserSettings entity) {
            return new SettingsRecord(
                entity.getWeightUnit(),
                entity.getTheme(),
                entity.getLanguage(),
                entity.getReduceMotion(),
                entity.getWeekStart(),
                entity.getAiEnabled(),
                entity.getLogEffort(),
                entity.getLogNote(),
                entity.getUndoSeconds(),
                entity.getReminderEnabled(),
                entity.getReminderTime(),
                entity.getReminderDays(),
                entity.getNotifyPlanProposal(),
                entity.getNotifyProposalExpiring(),
                entity.getNotifyCoachAnswer(),
                entity.getSingleKeyShortcuts()
            );
        }
    }

    @Override
    public int getOrder() {
        return UserDataOrder.SETTINGS;
    }

    @Override
    public String section() {
        return SECTION;
    }

    @Override
    public Set<Class<?>> entities() {
        return Set.of(UserSettings.class);
    }

    @Override
    public void export(UUID ownerId, UserDataWriter writer) {
        settings.findByIdAndOwnerId(ownerId, ownerId).map(SettingsRecord::of).ifPresent(record -> writer.write(TYPE, record));
    }

    @Override
    public ImportResult importData(UUID ownerId, UserDataReader reader, ImportMode mode) {
        long created = 0;
        long existing = 0;
        long conflicts = 0;
        for (SettingsRecord record : reader.read(TYPE, SettingsRecord.class)) {
            var current = settings.findByIdAndOwnerId(ownerId, ownerId);
            if (current.isPresent()) {
                if (SettingsRecord.of(current.get()).equals(record)) {
                    existing++;
                } else {
                    conflicts++;
                }
                continue;
            }
            UserSettings entity = new UserSettings(ownerId);
            Map<String, Object> fields = new java.util.LinkedHashMap<>();
            fields.put("weightUnit", record.weightUnit());
            fields.put("theme", record.theme());
            fields.put("language", record.language());
            fields.put("reduceMotion", record.reduceMotion());
            fields.put("weekStart", record.weekStart());
            fields.put("aiEnabled", record.aiEnabled());
            fields.put("logEffort", record.logEffort());
            fields.put("logNote", record.logNote());
            fields.put("undoSeconds", record.undoSeconds());
            fields.put("reminderEnabled", record.reminderEnabled());
            fields.put("reminderTime", record.reminderTime());
            fields.put("reminderDays", record.reminderDays());
            fields.put("notifyPlanProposal", record.notifyPlanProposal());
            fields.put("notifyProposalExpiring", record.notifyProposalExpiring());
            fields.put("notifyCoachAnswer", record.notifyCoachAnswer());
            fields.put("singleKeyShortcuts", record.singleKeyShortcuts());
            // Gleiche Prüfung wie bei der Synchronisation, damit keine ungültigen Werte aus Dateien kommen
            try {
                fields.entrySet().stream().filter(field -> Objects.nonNull(field.getValue())).forEach(field -> handler.set(entity, field.getKey(), field.getValue()));
            } catch (GymprintException e) {
                conflicts++;
                continue;
            }
            UserSettings saved = settings.saveAndFlush(entity);
            changes.record(ownerId, UserSettingsSyncHandler.ENTITY, saved.getId(), SyncChangeKind.CREATED, saved.getVersion());
            events.publishEvent(new UserSettingsChangedEvent(ownerId));
            created++;
        }
        return new ImportResult(SECTION, created, existing, conflicts);
    }

    @Override
    public void deleteAll(UUID ownerId) {
        settings.deleteAllByOwnerId(ownerId);
    }

    @Override
    public long count(UUID ownerId) {
        return settings.countByOwnerId(ownerId);
    }
}
