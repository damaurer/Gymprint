package app.gymprint.gym.service;

import app.gymprint.gym.domain.Gym;
import app.gymprint.gym.domain.GymKind;
import app.gymprint.gym.domain.GymPermission;
import app.gymprint.gym.domain.GymShare;
import app.gymprint.gym.repository.GymRepository;
import app.gymprint.gym.repository.GymShareRepository;
import app.gymprint.gym.repository.HomegymStore;
import app.gymprint.sync.service.ConflictRule;
import app.gymprint.sync.service.EntitySyncHandler;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.sync.service.SyncErrors;
import app.gymprint.sync.service.SyncProperties;
import app.gymprint.web.rest.errors.NotFoundException;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.function.Consumer;
import java.util.regex.Pattern;
import org.springframework.stereotype.Component;

/**
 * Teilen-Links eigener Homegyms in der Synchronisation (#89, ADR 0062), wie Links auf Pläne (#62): Das Gerät erzeugt
 * Token und ID auch offline und schickt nur die SHA-256-Prüfsumme; erst nach dem Abgleich funktioniert der Link für
 * andere. Nur für eigene, nicht gelöschte Homegyms; danach ist nur {@code revoked} änderbar, und nur auf {@code true}.
 * Die Prüfsumme steht nicht im Stand für den Client.
 */
@Component
public class GymShareSyncHandler extends EntitySyncHandler<GymShare> {

    public static final String ENTITY = "gym-share";

    /** Ablauf höchstens so weit in der Zukunft; die Oberfläche bietet 7 und 30 Tage. */
    static final Duration MAX_EXPIRY = Duration.ofDays(366);

    private static final Set<String> FIELDS = Set.of("gymId", "tokenHash", "permission", "expiresAt", "revoked");
    private static final Pattern TOKEN_HASH = Pattern.compile("[0-9a-f]{64}");

    private final GymShareRepository shares;
    private final GymRepository gyms;
    private final HomegymStore homegyms;
    private final Clock clock;

    public GymShareSyncHandler(
        GymShareRepository shares,
        GymRepository gyms,
        HomegymStore homegyms,
        SyncChangeRecorder changes,
        Clock clock,
        SyncProperties properties
    ) {
        super(changes, clock, properties);
        this.shares = shares;
        this.gyms = gyms;
        this.homegyms = homegyms;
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
    protected Set<String> fields() {
        return FIELDS;
    }

    @Override
    protected Optional<GymShare> find(UUID ownerId, UUID id) {
        return shares.findByIdAndOwnerId(id, ownerId);
    }

    @Override
    protected boolean idTaken(UUID id) {
        return shares.existsById(id);
    }

    @Override
    protected GymShare newEntity(UUID ownerId, UUID id) {
        return new GymShare(id, ownerId);
    }

    @Override
    protected void set(GymShare share, String field, Object value) {
        switch (field) {
            case "gymId" -> {
                UUID gymId = GymSyncHandler.uuid(value);
                if (gymId == null) {
                    throw GymErrors.invalid();
                }
                if (share.isNew()) {
                    ownHome(share.getOwnerId(), gymId);
                    share.changeGymId(gymId);
                } else {
                    unchanged(share.getGymId(), gymId);
                }
            }
            case "tokenHash" -> {
                if (!(value instanceof String hash) || !TOKEN_HASH.matcher(hash).matches()) {
                    throw GymErrors.invalid();
                }
                if (share.isNew()) {
                    if (homegyms.tokenTaken(hash)) {
                        throw GymErrors.invalid();
                    }
                    share.changeTokenHash(hash);
                } else {
                    unchanged(share.getTokenHash(), hash);
                }
            }
            case "permission" -> {
                GymPermission permission;
                try {
                    permission = GymPermission.parse(value instanceof String text ? text : null);
                } catch (IllegalArgumentException e) {
                    throw GymErrors.invalid();
                }
                if (share.isNew()) {
                    share.changePermission(permission);
                } else {
                    unchanged(share.getPermission(), permission);
                }
            }
            case "expiresAt" -> {
                Instant expiresAt = instant(value);
                if (share.isNew()) {
                    if (expiresAt != null && expiresAt.isAfter(clock.instant().plus(MAX_EXPIRY))) {
                        throw GymErrors.invalid();
                    }
                    share.changeExpiresAt(expiresAt);
                } else {
                    unchanged(share.getExpiresAt(), expiresAt);
                }
            }
            case "revoked" -> {
                if (!(value instanceof Boolean revoked)) {
                    throw GymErrors.invalid();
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
    protected Map<String, Object> fieldsOf(GymShare share) {
        Map<String, Object> fields = new LinkedHashMap<>();
        fields.put("gymId", share.getGymId());
        fields.put("permission", share.getPermission().wire());
        fields.put("expiresAt", share.getExpiresAt());
        fields.put("revoked", share.isRevoked());
        fields.put("createdAt", share.getCreatedAt());
        return fields;
    }

    @Override
    protected GymShare save(GymShare share) {
        if (share.isNew() && (share.getGymId() == null || share.getTokenHash() == null)) {
            throw GymErrors.invalid();
        }
        return shares.saveAndFlush(share);
    }

    /** Links werden widerrufen, nicht gelöscht. */
    @Override
    protected void delete(GymShare share) {
        throw SyncErrors.operationNotAllowed();
    }

    @Override
    protected void forEach(UUID ownerId, Consumer<GymShare> action) {
        shares.findAllByOwnerIdOrderByIdAsc(ownerId).forEach(action);
    }

    /** Eigenes, nicht gelöschtes Homegym; alles andere sieht aus wie unbekannt. */
    private Gym ownHome(UUID ownerId, UUID gymId) {
        return gyms
            .findById(gymId)
            .filter(gym -> gym.getKind() == GymKind.HOME && !gym.isDeleted() && ownerId.equals(gym.getHomeOwnerId()))
            .orElseThrow(NotFoundException::new);
    }

    private static void unchanged(Object current, Object incoming) {
        if (!Objects.equals(current, incoming)) {
            throw GymErrors.invalid();
        }
    }

    private static Instant instant(Object value) {
        if (value == null) {
            return null;
        }
        if (value instanceof String text) {
            try {
                return Instant.parse(text);
            } catch (DateTimeParseException e) {
                throw GymErrors.invalid();
            }
        }
        throw GymErrors.invalid();
    }
}
