package app.gymprint.rival.service;

import app.gymprint.rival.domain.RivalProfile;
import app.gymprint.rival.repository.RivalProfileRepository;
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
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;

/**
 * Einstellungen des Kontrahenten-Modus über die Warteschlange (#115, FA-SET-13): Modus an oder aus (pausieren), Werte
 * mitteilen, Details verbergen, Ruhezeit. „Neuester gewinnt“ je Feld; die ID ist die Profil-ID. Anlegen geht nur mit der
 * Einwilligung ({@code POST /api/rivals/consent}), Löschen nur mit der Kontolöschung.
 *
 * <p>Jede Änderung prüft die Einwilligung ({@link RivalAccessPolicy}): Ohne gültige Einwilligung oder mit Ausschluss
 * lässt sich nur noch ausschalten; einschalten setzt eine Einwilligung in der aktuellen Fassung voraus. Einwilligung und
 * Ausschluss stehen im Stand nur zum Lesen ({@code consentVersion}, {@code consentedAt}, {@code excludedAt}).
 */
@Component
public class RivalProfileSyncHandler extends EntitySyncHandler<RivalProfile> {

    public static final String ENTITY = "rival-profile";

    static final Set<String> FIELDS = Set.of("active", "shareValues", "hideDetails", "quietFrom", "quietTo", "readAt");
    /** Ortszeit {@code HH:mm}, 00:00 bis 23:59. */
    private static final Pattern TIME = Pattern.compile("([01]\\d|2[0-3]):[0-5]\\d");

    private final RivalProfileRepository profiles;
    private final RivalAccessPolicy access;

    RivalProfileSyncHandler(RivalProfileRepository profiles, RivalAccessPolicy access, SyncChangeRecorder changes, Clock clock, SyncProperties properties) {
        super(changes, clock, properties);
        this.profiles = profiles;
        this.access = access;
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
            throw new NotFoundException();
        }
        if (operation.op() != SyncOperationType.UPDATE) {
            throw SyncErrors.operationNotAllowed();
        }
        if (profiles.findByIdAndOwnerId(ownerId, ownerId).isEmpty()) {
            // Das Profil entsteht erst mit der Einwilligung
            throw RivalErrors.consentRequired();
        }
        return super.apply(ownerId, operation);
    }

    @Override
    protected Set<String> fields() {
        return FIELDS;
    }

    @Override
    protected Optional<RivalProfile> find(UUID ownerId, UUID id) {
        return profiles.findByIdAndOwnerId(id, ownerId);
    }

    @Override
    protected boolean idTaken(UUID id) {
        return profiles.existsById(id);
    }

    @Override
    protected RivalProfile newEntity(UUID ownerId, UUID id) {
        throw RivalErrors.consentRequired();
    }

    @Override
    protected void set(RivalProfile entity, String field, Object value) {
        boolean turnsOff = "active".equals(field) && Boolean.FALSE.equals(value);
        if (!turnsOff) {
            // Ausschalten geht immer (auch ohne Einwilligung oder mit Ausschluss), alles andere nur mit gültiger
            RivalAccessPolicy.check(access.status(entity));
        }
        switch (field) {
            case "active" -> entity.changeActive(required(bool(value)));
            case "shareValues" -> entity.changeShareValues(required(bool(value)));
            case "hideDetails" -> entity.changeHideDetails(required(bool(value)));
            case "quietFrom" -> entity.changeQuietFrom(time(value));
            case "quietTo" -> entity.changeQuietTo(time(value));
            case "readAt" -> entity.changeReadAt(instant(value));
            default -> throw new IllegalArgumentException(field);
        }
    }

    @Override
    protected Map<String, Object> fieldsOf(RivalProfile entity) {
        return fieldsOfProfile(entity);
    }

    /** Felder wie im Sync-Protokoll; Einwilligung und Ausschluss nur zum Lesen. */
    static Map<String, Object> fieldsOfProfile(RivalProfile entity) {
        Map<String, Object> fields = new LinkedHashMap<>();
        fields.put("active", entity.isActive());
        fields.put("shareValues", entity.isShareValues());
        fields.put("hideDetails", entity.isHideDetails());
        fields.put("quietFrom", entity.getQuietFrom());
        fields.put("quietTo", entity.getQuietTo());
        fields.put("readAt", entity.getReadAt() == null ? null : entity.getReadAt().toString());
        fields.put("consentVersion", entity.getConsentVersion());
        fields.put("consentedAt", entity.getConsentedAt() == null ? null : entity.getConsentedAt().toString());
        fields.put("excludedAt", entity.getExcludedAt() == null ? null : entity.getExcludedAt().toString());
        fields.put("excludedUntil", entity.getExcludedUntil() == null ? null : entity.getExcludedUntil().toString());
        return fields;
    }

    @Override
    protected FieldClocks clocks(RivalProfile entity) {
        return FieldClocks.parse(entity.getFieldClock());
    }

    @Override
    protected void setClocks(RivalProfile entity, FieldClocks clocks) {
        entity.changeFieldClock(clocks.format());
    }

    @Override
    protected RivalProfile save(RivalProfile entity) {
        return profiles.saveAndFlush(entity);
    }

    @Override
    protected void delete(RivalProfile entity) {
        throw SyncErrors.operationNotAllowed();
    }

    @Override
    protected void forEach(UUID ownerId, Consumer<RivalProfile> action) {
        profiles.findByIdAndOwnerId(ownerId, ownerId).ifPresent(action);
    }

    private static Boolean bool(Object value) {
        if (value == null || value instanceof Boolean) {
            return (Boolean) value;
        }
        throw invalid();
    }

    private static boolean required(Boolean value) {
        if (value == null) {
            throw invalid();
        }
        return value;
    }

    /** Lesestand als ISO-Zeitpunkt; leer ist nicht erlaubt (der Stand geht nur vorwärts). */
    static java.time.Instant instant(Object value) {
        if (value instanceof String text) {
            try {
                return java.time.Instant.parse(text);
            } catch (java.time.format.DateTimeParseException e) {
                throw invalid();
            }
        }
        throw invalid();
    }

    static String time(Object value) {
        if (value == null) {
            return null;
        }
        if (value instanceof String text && TIME.matcher(text).matches()) {
            return text;
        }
        throw invalid();
    }

    private static GymprintException invalid() {
        return new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.VALIDATION, "error.validation");
    }
}
