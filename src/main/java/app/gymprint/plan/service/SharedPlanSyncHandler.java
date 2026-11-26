package app.gymprint.plan.service;

import app.gymprint.exercise.service.ExerciseService;
import app.gymprint.plan.domain.SharedPlan;
import app.gymprint.plan.domain.WorkoutPlan;
import app.gymprint.plan.repository.PlanStore;
import app.gymprint.plan.repository.SharedPlanRepository;
import app.gymprint.plan.repository.WorkoutPlanRepository;
import app.gymprint.sync.service.ConflictRule;
import app.gymprint.sync.service.EntitySyncHandler;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.sync.service.SyncProperties;
import app.gymprint.web.rest.errors.NotFoundException;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.function.Consumer;
import java.util.regex.Pattern;
import org.springframework.stereotype.Component;
import tools.jackson.databind.json.JsonMapper;

/**
 * Links auf geteilte Pläne in der Synchronisation (#62, ADR 0036). Das Gerät erzeugt Token und ID auch offline und
 * schickt nur die SHA-256-Prüfsumme des Tokens; erst nach dem Abgleich funktioniert der Link für andere.
 *
 * <ul>
 *   <li>Beim Anlegen hält der Server den Plan, wie er dann auf dem Server steht, als Momentaufnahme fest, samt
 *       Definitionen der verwendeten eigenen, nicht vorgeschlagenen Übungen. Spätere Änderungen am Plan wirken nicht
 *       auf sie (FR-10).
 *   <li>Danach ist nur {@code revoked} änderbar, und nur auf {@code true}; die übrigen Felder müssen gleich bleiben.
 *   <li>Plan, Token-Prüfsumme und Momentaufnahme stehen nicht im Stand für den Client; er kennt den Plan selbst, und
 *       das Token bleibt auf dem erzeugenden Gerät.
 * </ul>
 */
@Component
public class SharedPlanSyncHandler extends EntitySyncHandler<SharedPlan> {

    public static final String ENTITY = "shared-plan";

    /** Ablauf höchstens so weit in der Zukunft; die Oberfläche bietet 7 und 30 Tage. */
    static final Duration MAX_EXPIRY = Duration.ofDays(366);

    private static final Set<String> FIELDS = Set.of("planId", "tokenHash", "note", "expiresAt", "revoked");
    private static final Pattern TOKEN_HASH = Pattern.compile("[0-9a-f]{64}");

    private final SharedPlanRepository shares;
    private final WorkoutPlanRepository plans;
    private final PlanStore store;
    private final PlanCodec codec;
    private final ExerciseService exercises;
    private final SyncChangeRecorder changes;
    private final JsonMapper json;
    private final Clock clock;

    public SharedPlanSyncHandler(
        SharedPlanRepository shares,
        WorkoutPlanRepository plans,
        PlanStore store,
        PlanCodec codec,
        ExerciseService exercises,
        SyncChangeRecorder changes,
        JsonMapper json,
        Clock clock,
        SyncProperties properties
    ) {
        super(changes, clock, properties);
        this.shares = shares;
        this.plans = plans;
        this.store = store;
        this.codec = codec;
        this.exercises = exercises;
        this.changes = changes;
        this.json = json;
        this.clock = clock;
    }

    @Override
    public String entity() {
        return ENTITY;
    }

    /** Ohne gespeicherte Zeitpunkte: Jede Änderung wird geprüft, und nur der Widerruf ändert etwas. */
    @Override
    public ConflictRule conflictRule() {
        return ConflictRule.FIELD_LATEST_WINS;
    }

    @Override
    protected Set<String> fields() {
        return FIELDS;
    }

    @Override
    protected Optional<SharedPlan> find(UUID ownerId, UUID id) {
        return shares.findByIdAndOwnerId(id, ownerId);
    }

    @Override
    protected boolean idTaken(UUID id) {
        return shares.existsById(id);
    }

    @Override
    protected SharedPlan newEntity(UUID ownerId, UUID id) {
        return new SharedPlan(id, ownerId);
    }

    @Override
    protected void set(SharedPlan share, String field, Object value) {
        switch (field) {
            case "planId" -> {
                UUID planId = uuid(value);
                if (share.isNew()) {
                    // Nur eigene Pläne; ein fremder sieht aus wie ein unbekannter
                    plans.findByIdAndOwnerId(planId, share.getOwnerId()).orElseThrow(NotFoundException::new);
                    share.changePlanId(planId);
                } else {
                    unchanged(share.getPlanId(), planId);
                }
            }
            case "tokenHash" -> {
                if (!(value instanceof String hash) || !TOKEN_HASH.matcher(hash).matches()) {
                    throw PlanErrors.invalid();
                }
                if (share.isNew()) {
                    if (store.sharedTokenTaken(hash)) {
                        throw PlanErrors.invalid();
                    }
                    share.changeTokenHash(hash);
                } else {
                    unchanged(share.getTokenHash(), hash);
                }
            }
            case "note" -> {
                String note = note(value);
                if (share.isNew()) {
                    share.changeNote(note);
                } else {
                    unchanged(share.getNote(), note);
                }
            }
            case "expiresAt" -> {
                Instant expiresAt = instant(value);
                if (share.isNew()) {
                    if (expiresAt != null && expiresAt.isAfter(clock.instant().plus(MAX_EXPIRY))) {
                        throw PlanErrors.invalid();
                    }
                    share.changeExpiresAt(expiresAt);
                } else {
                    unchanged(share.getExpiresAt(), expiresAt);
                }
            }
            case "revoked" -> {
                if (!(value instanceof Boolean revoked)) {
                    throw PlanErrors.invalid();
                }
                // Ein Widerruf gilt endgültig; „nicht widerrufen“ von einem älteren Stand ändert nichts
                if (revoked) {
                    share.revoke();
                }
            }
            default -> throw new IllegalArgumentException(field);
        }
    }

    @Override
    protected Map<String, Object> fieldsOf(SharedPlan share) {
        Map<String, Object> fields = new LinkedHashMap<>();
        fields.put("planId", share.getPlanId());
        fields.put("note", share.getNote());
        fields.put("expiresAt", share.getExpiresAt());
        fields.put("revoked", share.isRevoked());
        fields.put("createdAt", share.getCreatedAt());
        return fields;
    }

    @Override
    protected SharedPlan save(SharedPlan share) {
        if (share.isNew()) {
            if (share.getPlanId() == null || share.getTokenHash() == null) {
                throw PlanErrors.invalid();
            }
            WorkoutPlan plan = plans.findByIdAndOwnerId(share.getPlanId(), share.getOwnerId()).orElseThrow(NotFoundException::new);
            share.changeSnapshot(json.writeValueAsString(snapshot(plan)));
        }
        return shares.saveAndFlush(share);
    }

    /**
     * Momentaufnahme: Name, Beschreibung, Tags, geschätzte Dauer und Übungen wie im Protokoll, dazu unter
     * {@code ownExercises} die Definitionen der eigenen Übungen nach ihrer ID. Herkunft und Archiv gehören nicht dazu.
     */
    private Map<String, Object> snapshot(WorkoutPlan plan) {
        Map<String, Object> wire = codec.toWire(codec.state(plan));
        Map<String, Object> snapshot = new LinkedHashMap<>();
        snapshot.put("name", wire.get("name"));
        snapshot.put("description", wire.get("description"));
        snapshot.put("tags", wire.get("tags"));
        snapshot.put("estimatedDurationSeconds", plan.getEstimatedDurationSeconds());
        snapshot.put("exercises", wire.get("exercises"));
        Set<UUID> ids = new LinkedHashSet<>();
        plan.getExercises().forEach(exercise -> ids.add(exercise.getExerciseId()));
        Map<String, Object> own = new LinkedHashMap<>();
        for (UUID id : ids) {
            exercises.sharedDefinition(plan.getOwnerId(), id).ifPresent(definition -> own.put(id.toString(), definition));
        }
        snapshot.put("ownExercises", own);
        return snapshot;
    }

    @Override
    protected void delete(SharedPlan share) {
        shares.deleteByIdAndOwnerId(share.getId(), share.getOwnerId());
    }

    @Override
    protected void forEach(UUID ownerId, Consumer<SharedPlan> action) {
        shares.findAllByOwnerIdOrderByIdAsc(ownerId).forEach(action);
    }

    /**
     * Vor dem Löschen eines Plans: Seine Links verschwinden mit ihm (Fremdschlüssel); die Geräte erfahren es über die
     * Änderungsfolge.
     */
    void planDeleted(UUID ownerId, UUID planId) {
        List<SharedPlan> gone = shares.findAllByOwnerIdAndPlanIdOrderByIdAsc(ownerId, planId);
        for (SharedPlan share : gone) {
            changes.record(ownerId, ENTITY, share.getId(), SyncChangeKind.DELETED, share.getVersion() + 1);
        }
    }

    private static void unchanged(Object current, Object incoming) {
        if (!Objects.equals(current, incoming)) {
            throw PlanErrors.invalid();
        }
    }

    private static UUID uuid(Object value) {
        if (value instanceof String text) {
            try {
                return UUID.fromString(text);
            } catch (IllegalArgumentException e) {
                throw PlanErrors.invalid();
            }
        }
        throw PlanErrors.invalid();
    }

    private static String note(Object value) {
        if (value == null) {
            return null;
        }
        if (value instanceof String text && text.strip().length() <= SharedPlan.MAX_NOTE) {
            return text.isBlank() ? null : text.strip();
        }
        throw PlanErrors.invalid();
    }

    private static Instant instant(Object value) {
        if (value == null) {
            return null;
        }
        if (value instanceof String text) {
            try {
                return Instant.parse(text);
            } catch (DateTimeParseException e) {
                throw PlanErrors.invalid();
            }
        }
        throw PlanErrors.invalid();
    }
}
