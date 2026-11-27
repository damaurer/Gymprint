package app.gymprint.gym.service;

import app.gymprint.gym.domain.GymMember;
import app.gymprint.gym.repository.GymMemberRepository;
import app.gymprint.sync.service.ConflictRule;
import app.gymprint.sync.service.EntitySyncHandler;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.sync.service.SyncErrors;
import app.gymprint.sync.service.SyncOperation;
import app.gymprint.sync.service.SyncOperationType;
import app.gymprint.sync.service.SyncOutcome;
import app.gymprint.sync.service.SyncProperties;
import java.time.Clock;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.function.Consumer;
import org.springframework.stereotype.Component;

/**
 * Eigene Mitnutzungen von Homegyms in der Synchronisation (#89, ADR 0062). Entstehen nur über „Mitnutzen“
 * ({@code POST /api/gym-shares/join}); aus der Warteschlange kommt nur das Löschen („Nicht mehr mitnutzen“, auch
 * offline). Endet der Zugriff auf dem Server, erfährt das Gerät es als gelöschte Mitnutzung und lädt seinen Spiegel nach.
 */
@Component
public class GymMemberSyncHandler extends EntitySyncHandler<GymMember> {

    public static final String ENTITY = "gym-member";

    private final GymMemberRepository members;
    private final HomegymSharing sharing;

    public GymMemberSyncHandler(GymMemberRepository members, HomegymSharing sharing, SyncChangeRecorder changes, Clock clock, SyncProperties properties) {
        super(changes, clock, properties);
        this.members = members;
        this.sharing = sharing;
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
        if (operation.op() != SyncOperationType.DELETE) {
            throw SyncErrors.operationNotAllowed();
        }
        if (members.findByIdAndOwnerId(operation.id(), ownerId).isEmpty()) {
            // Schon beendet (z. B. vom Eigentümer): nichts mehr zu tun
            return SyncOutcome.deleted();
        }
        return super.apply(ownerId, operation);
    }

    @Override
    protected Set<String> fields() {
        return Set.of();
    }

    @Override
    protected Optional<GymMember> find(UUID ownerId, UUID id) {
        return members.findByIdAndOwnerId(id, ownerId);
    }

    @Override
    protected boolean idTaken(UUID id) {
        return members.existsById(id);
    }

    @Override
    protected GymMember newEntity(UUID ownerId, UUID id) {
        throw SyncErrors.operationNotAllowed();
    }

    @Override
    protected void set(GymMember entity, String field, Object value) {
        throw SyncErrors.operationNotAllowed();
    }

    @Override
    protected Map<String, Object> fieldsOf(GymMember member) {
        Map<String, Object> fields = new LinkedHashMap<>();
        fields.put("gymId", member.getGymId());
        fields.put("permission", member.getPermission().wire());
        fields.put("joinedAt", member.getJoinedAt());
        return fields;
    }

    @Override
    protected GymMember save(GymMember member) {
        return members.saveAndFlush(member);
    }

    /** „Nicht mehr mitnutzen“: Mitgliedschaft weg, Vorlieben vergessen das Homegym. */
    @Override
    protected void delete(GymMember member) {
        members.deleteByIdAndOwnerId(member.getId(), member.getOwnerId());
        sharing.left(member.getOwnerId(), member.getGymId());
    }

    @Override
    protected void forEach(UUID ownerId, Consumer<GymMember> action) {
        members.findAllByOwnerIdOrderByIdAsc(ownerId).forEach(action);
    }
}
