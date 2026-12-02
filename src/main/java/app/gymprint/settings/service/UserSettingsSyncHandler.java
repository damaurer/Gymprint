package app.gymprint.settings.service;

import app.gymprint.settings.domain.UserSettings;
import app.gymprint.settings.repository.UserSettingsRepository;
import app.gymprint.sync.service.ConflictRule;
import app.gymprint.sync.service.EntitySyncHandler;
import app.gymprint.sync.service.FieldClocks;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.sync.service.SyncErrors;
import app.gymprint.sync.service.SyncOperation;
import app.gymprint.sync.service.SyncOperationType;
import app.gymprint.sync.service.SyncOutcome;
import app.gymprint.sync.service.SyncProperties;
import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.NotFoundException;
import app.gymprint.web.rest.errors.ProblemTypes;
import java.time.Clock;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.function.Consumer;
import java.util.regex.Pattern;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;

/**
 * Erste echte synchronisierte Entität (#51): Einstellungen mit „neuester gewinnt“ je Feld. Die ID ist immer die
 * Profil-ID; jede andere ID ergibt 404, auch wenn sie einer anderen Person gehört. Ein Gerät ohne Serverstand legt
 * die Einstellungen mit {@code CREATE} an; gibt es sie schon, gilt das als Änderung (EntitySyncHandler). Löschen ist
 * nicht vorgesehen: Ein Feld zurücksetzen heißt, es auf {@code null} zu setzen.
 */
@Component
public class UserSettingsSyncHandler extends EntitySyncHandler<UserSettings> {

    public static final String ENTITY = "settings";

    static final Set<String> FIELDS = Set.of(
        "weightUnit",
        "theme",
        "language",
        "reduceMotion",
        "weekStart",
        "aiEnabled",
        "logEffort",
        "logNote",
        "undoSeconds",
        "reminderEnabled",
        "reminderTime",
        "reminderDays",
        "notifyPlanProposal",
        "notifyProposalExpiring",
        "notifyCoachAnswer",
        "singleKeyShortcuts"
    );
    private static final Set<String> WEIGHT_UNITS = Set.of("kg", "lb");
    private static final Set<String> THEMES = Set.of("system", "light", "dark");
    private static final Set<String> LANGUAGES = Set.of("de", "en");
    private static final Set<Integer> UNDO_SECONDS = Set.of(5, 10, 20);
    /** Ortszeit {@code HH:mm}, 00:00 bis 23:59. */
    private static final Pattern TIME = Pattern.compile("([01]\\d|2[0-3]):[0-5]\\d");

    private final UserSettingsRepository settings;
    private final ApplicationEventPublisher events;

    public UserSettingsSyncHandler(
        UserSettingsRepository settings,
        SyncChangeRecorder changes,
        Clock clock,
        SyncProperties properties,
        ApplicationEventPublisher events
    ) {
        super(changes, clock, properties);
        this.settings = settings;
        this.events = events;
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
        if (!ownerId.equals(operation.id())) {
            // Einstellungen anderer Personen gibt es für diesen Aufrufer nicht
            throw new NotFoundException();
        }
        if (operation.op() == SyncOperationType.DELETE) {
            throw SyncErrors.operationNotAllowed();
        }
        return super.apply(ownerId, operation);
    }

    @Override
    protected Set<String> fields() {
        return FIELDS;
    }

    @Override
    protected Optional<UserSettings> find(UUID ownerId, UUID id) {
        return settings.findByIdAndOwnerId(id, ownerId);
    }

    @Override
    protected boolean idTaken(UUID id) {
        return settings.existsById(id);
    }

    @Override
    protected UserSettings newEntity(UUID ownerId, UUID id) {
        return new UserSettings(ownerId);
    }

    @Override
    protected void set(UserSettings entity, String field, Object value) {
        switch (field) {
            case "weightUnit" -> entity.changeWeightUnit(oneOf(value, WEIGHT_UNITS));
            case "theme" -> entity.changeTheme(oneOf(value, THEMES));
            case "language" -> entity.changeLanguage(oneOf(value, LANGUAGES));
            case "reduceMotion" -> entity.changeReduceMotion(bool(value));
            case "weekStart" -> entity.changeWeekStart(number(value, Set.of(1, 2, 3, 4, 5, 6, 7)));
            case "aiEnabled" -> entity.changeAiEnabled(bool(value));
            case "logEffort" -> entity.changeLogEffort(bool(value));
            case "logNote" -> entity.changeLogNote(bool(value));
            case "undoSeconds" -> entity.changeUndoSeconds(number(value, UNDO_SECONDS));
            case "reminderEnabled" -> entity.changeReminderEnabled(bool(value));
            case "reminderTime" -> entity.changeReminderTime(time(value));
            case "reminderDays" -> entity.changeReminderDays(days(value));
            case "notifyPlanProposal" -> entity.changeNotifyPlanProposal(bool(value));
            case "notifyProposalExpiring" -> entity.changeNotifyProposalExpiring(bool(value));
            case "notifyCoachAnswer" -> entity.changeNotifyCoachAnswer(bool(value));
            case "singleKeyShortcuts" -> entity.changeSingleKeyShortcuts(bool(value));
            default -> throw new IllegalArgumentException(field);
        }
    }

    @Override
    protected Map<String, Object> fieldsOf(UserSettings entity) {
        return fieldsOfSettings(entity);
    }

    /** Felder wie im Sync-Protokoll; auch für den Export. */
    static Map<String, Object> fieldsOfSettings(UserSettings entity) {
        Map<String, Object> fields = new LinkedHashMap<>();
        fields.put("weightUnit", entity.getWeightUnit());
        fields.put("theme", entity.getTheme());
        fields.put("language", entity.getLanguage());
        fields.put("reduceMotion", entity.getReduceMotion());
        fields.put("weekStart", entity.getWeekStart());
        fields.put("aiEnabled", entity.getAiEnabled());
        fields.put("logEffort", entity.getLogEffort());
        fields.put("logNote", entity.getLogNote());
        fields.put("undoSeconds", entity.getUndoSeconds());
        fields.put("reminderEnabled", entity.getReminderEnabled());
        fields.put("reminderTime", entity.getReminderTime());
        fields.put("reminderDays", entity.getReminderDays());
        fields.put("notifyPlanProposal", entity.getNotifyPlanProposal());
        fields.put("notifyProposalExpiring", entity.getNotifyProposalExpiring());
        fields.put("notifyCoachAnswer", entity.getNotifyCoachAnswer());
        fields.put("singleKeyShortcuts", entity.getSingleKeyShortcuts());
        return fields;
    }

    @Override
    protected FieldClocks clocks(UserSettings entity) {
        return FieldClocks.parse(entity.getFieldClock());
    }

    @Override
    protected void setClocks(UserSettings entity, FieldClocks clocks) {
        entity.changeFieldClock(clocks.format());
    }

    @Override
    protected UserSettings save(UserSettings entity) {
        UserSettings saved = settings.saveAndFlush(entity);
        // Z. B. für den nächsten Erinnerungszeitpunkt (#92); in derselben Transaktion
        events.publishEvent(new UserSettingsChangedEvent(saved.getOwnerId()));
        return saved;
    }

    @Override
    protected void delete(UserSettings entity) {
        throw SyncErrors.operationNotAllowed();
    }

    @Override
    protected void forEach(UUID ownerId, Consumer<UserSettings> action) {
        settings.findByIdAndOwnerId(ownerId, ownerId).ifPresent(action);
    }

    private static String oneOf(Object value, Set<String> allowed) {
        if (value == null) {
            return null;
        }
        if (value instanceof String text && allowed.contains(text)) {
            return text;
        }
        throw invalid();
    }

    private static Boolean bool(Object value) {
        if (value == null || value instanceof Boolean) {
            return (Boolean) value;
        }
        throw invalid();
    }

    private static Integer number(Object value, Set<Integer> allowed) {
        if (value == null) {
            return null;
        }
        if (value instanceof Number number && number.doubleValue() == number.intValue() && allowed.contains(number.intValue())) {
            return number.intValue();
        }
        throw invalid();
    }

    private static String time(Object value) {
        if (value == null) {
            return null;
        }
        if (value instanceof String text && TIME.matcher(text).matches()) {
            return text;
        }
        throw invalid();
    }

    private static Integer days(Object value) {
        if (value == null) {
            return null;
        }
        if (value instanceof Number number && number.doubleValue() == number.intValue() && number.intValue() >= 0 && number.intValue() <= 127) {
            return number.intValue();
        }
        throw invalid();
    }

    private static GymprintException invalid() {
        return new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.VALIDATION, "error.validation");
    }
}
