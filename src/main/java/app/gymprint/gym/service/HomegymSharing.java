package app.gymprint.gym.service;

import app.gymprint.gym.domain.Gym;
import app.gymprint.gym.domain.GymKind;
import app.gymprint.gym.domain.GymMember;
import app.gymprint.gym.domain.GymPermission;
import app.gymprint.gym.repository.GymMemberRepository;
import app.gymprint.gym.repository.GymRepository;
import app.gymprint.gym.repository.GymStore;
import app.gymprint.gym.repository.HomegymStore;
import app.gymprint.gym.repository.HomegymStore.MemberRef;
import app.gymprint.gym.repository.HomegymStore.ShareRef;
import app.gymprint.gym.service.EquipmentDtos.GymEquipmentListDto;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.web.rest.errors.NotFoundException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Clock;
import java.util.HexFormat;
import java.util.Optional;
import java.util.UUID;
import java.util.regex.Pattern;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Homegyms teilen und mitnutzen (#89, FA-GYM-18a bis FA-GYM-18c, ADR 0062). Links legt das Gerät des Eigentümers über
 * die Synchronisation an ({@code gym-share}); hier gibt es Vorschau und Mitnutzen über das Token (nur online und
 * angemeldet), die Anzahl der Mitnutzenden, „Zugriff für alle beenden“, „Nicht mehr mitnutzen“ und das Löschen eines
 * Homegyms.
 *
 * <ul>
 *   <li>Unbekannte, abgelaufene und widerrufene Tokens und gelöschte Homegyms ergeben dieselbe neutrale Antwort
 *       ({@link GymErrors#shareUnavailable()}). Die Vorschau nennt weder Eigentümer noch andere Mitglieder.
 *   <li>Endet ein Zugriff, erfährt das Gerät der Person es über die Änderungsfolge ({@code gym-member} gelöscht); ihre
 *       Vorlieben vergessen das Homegym ({@link GymPreferenceSyncHandler#forgetGym}). Pläne und Trainingsdaten bleiben.
 * </ul>
 *
 * <p>In Logs stehen weder Tokens noch Namen (TNFA-05).
 */
@Service
public class HomegymSharing {

    /** Name von {@link GymShareSyncHandler} in der Änderungsfolge. */
    static final String SHARE_ENTITY = GymShareSyncHandler.ENTITY;

    /** Name von {@link GymMemberSyncHandler} in der Änderungsfolge. */
    static final String MEMBER_ENTITY = GymMemberSyncHandler.ENTITY;

    /** Base64url, mindestens 128 Bit (22 Zeichen), wie bei Plänen (#62). */
    private static final Pattern TOKEN = Pattern.compile("[A-Za-z0-9_-]{22,128}");

    /** Name eines gelöschten Homegyms; der eigentliche Name ist persönlich und geht mit. */
    static final String DELETED_NAME = "Homegym";

    /** Nicht gelöschte Homegyms, unabhängig von der Person (nur für die Vorschau über einen gültigen Link). */
    private static final String SHARED_HOME = "(g.kind = 'home' and g.deleted_at is null)";

    private final GymRepository gyms;
    private final GymStore store;
    private final GymAccessPolicy policy;
    private final GymMemberRepository members;
    private final HomegymStore homegyms;
    private final GymEquipmentService equipment;
    private final GymPreferenceSyncHandler preferences;
    private final SyncChangeRecorder changes;
    private final Clock clock;

    public HomegymSharing(
        GymRepository gyms,
        GymStore store,
        GymAccessPolicy policy,
        GymMemberRepository members,
        HomegymStore homegyms,
        GymEquipmentService equipment,
        GymPreferenceSyncHandler preferences,
        SyncChangeRecorder changes,
        Clock clock
    ) {
        this.gyms = gyms;
        this.store = store;
        this.policy = policy;
        this.members = members;
        this.homegyms = homegyms;
        this.equipment = equipment;
        this.preferences = preferences;
        this.changes = changes;
        this.clock = clock;
    }

    /**
     * Vorschau eines geteilten Homegyms: Name, Gerätebestand nach Bereichen und die Berechtigung des Links, ohne
     * Eigentümer, Adresse oder Standort. {@code access} sagt, ob die Person es schon nutzt ({@code owner},
     * {@code edit}, {@code view}) oder nicht (leer).
     */
    public record PreviewDto(UUID gymId, String name, String permission, String access, GymEquipmentListDto equipment) {}

    /** Ergebnis von „Mitnutzen“: das Homegym und die Berechtigung der Person. */
    public record JoinedDto(UUID gymId, String access) {}

    /** Mitnutzende eines eigenen Homegyms, nur als Anzahl (FA-GYM-18b). */
    public record SharingDto(long members) {}

    @Transactional(readOnly = true)
    public PreviewDto preview(UUID viewer, String token) {
        ShareRef share = usable(token);
        GymStore.GymRow gym = store
            .find(new GymStore.Visibility(SHARED_HOME, new MapSqlParameterSource("gymViewer", viewer)), share.gymId())
            .orElseThrow(GymErrors::shareUnavailable);
        return new PreviewDto(gym.id(), gym.name(), share.permission(), gym.access(), equipment.previewList(viewer, gym.id()));
    }

    /**
     * Mitnutzen (FA-GYM-18a): legt die Mitgliedschaft mit der Berechtigung des Links an. Eine Wiederholung ändert
     * nichts; ein Link mit „Mitpflegen“ hebt eine bestehende „Nur ansehen“ an, nie umgekehrt. Der Eigentümer selbst
     * wird kein Mitglied.
     */
    @Transactional
    public JoinedDto join(UUID viewer, String token) {
        ShareRef share = usable(token);
        Gym gym = gyms.findById(share.gymId()).filter(found -> found.getKind() == GymKind.HOME && !found.isDeleted()).orElseThrow(GymErrors::shareUnavailable);
        if (viewer.equals(gym.getHomeOwnerId())) {
            return new JoinedDto(gym.getId(), GymAccessPolicy.OWNER);
        }
        GymPermission permission = GymPermission.parse(share.permission());
        Optional<GymMember> existing = members.findByOwnerIdAndGymId(viewer, gym.getId());
        if (existing.isPresent()) {
            GymMember member = existing.get();
            if (permission == GymPermission.EDIT && member.getPermission() != GymPermission.EDIT) {
                member.changePermission(GymPermission.EDIT);
                GymMember saved = members.saveAndFlush(member);
                // Das Gerät lädt danach seinen Spiegel nach und sieht die neue Berechtigung am Gym (access)
                changes.record(viewer, MEMBER_ENTITY, saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
            }
            return new JoinedDto(gym.getId(), member.getPermission().wire());
        }
        GymMember saved = members.saveAndFlush(new GymMember(UUID.randomUUID(), viewer, gym.getId(), permission, clock.instant()));
        changes.record(viewer, MEMBER_ENTITY, saved.getId(), SyncChangeKind.CREATED, saved.getVersion());
        return new JoinedDto(gym.getId(), permission.wire());
    }

    /** Anzahl der Mitnutzenden, nur für den Eigentümer; sonst 404. */
    @Transactional(readOnly = true)
    public SharingDto sharing(UUID viewer, UUID gymId) {
        ownHome(viewer, gymId);
        return new SharingDto(homegyms.countMembers(gymId));
    }

    /** „Zugriff für alle beenden“ (FA-GYM-18b): widerruft alle Links und entfernt alle Mitnutzenden. */
    @Transactional
    public SharingDto endAll(UUID viewer, UUID gymId) {
        ownHome(viewer, gymId);
        ended(gymId, false);
        return new SharingDto(0);
    }

    /** Homegym löschen, nur der Eigentümer (FA-GYM-18c); eine Wiederholung ändert nichts. */
    @Transactional
    public void delete(UUID viewer, UUID gymId) {
        Gym gym = gyms.findById(gymId).orElseThrow(NotFoundException::new);
        if (gym.getKind() == GymKind.HOME && gym.isDeleted() && gym.getHomeOwnerId() == null) {
            return;
        }
        if (gym.getKind() != GymKind.HOME || !viewer.equals(gym.getHomeOwnerId())) {
            throw new NotFoundException();
        }
        markDeleted(gym, false);
    }

    /** Die Person nutzt ein Homegym nicht mehr mit („Nicht mehr mitnutzen“ oder Ende des Zugriffs). */
    void left(UUID memberId, UUID gymId) {
        preferences.forgetGym(memberId, gymId);
    }

    /** Kontolöschung: eigene Homegyms gelöscht (Mitnutzende verlieren den Zugriff), eigene Mitnutzungen beendet. */
    void deleteAllFor(UUID ownerId) {
        for (Gym gym : gyms.findAllByHomeOwnerIdOrderByIdAsc(ownerId)) {
            markDeleted(gym, true);
        }
        for (GymMember member : members.findAllByOwnerIdOrderByIdAsc(ownerId)) {
            members.deleteByIdAndOwnerId(member.getId(), ownerId);
        }
    }

    /**
     * Beendet jeden fremden Zugriff: Links widerrufen, alle Mitglieder entfernen und ihre Geräte über die Änderungsfolge
     * informieren. Bei der Kontolöschung ({@code accountDeleted}) werden die Links gelöscht, und für den Eigentümer
     * entsteht keine Änderung mehr (seine Daten gehen gerade).
     */
    void ended(UUID gymId, boolean accountDeleted) {
        if (accountDeleted) {
            homegyms.deleteShares(gymId);
        } else {
            for (MemberRef share : homegyms.revokeShares(gymId, clock.instant())) {
                changes.record(share.ownerId(), SHARE_ENTITY, share.id(), SyncChangeKind.UPDATED, share.version());
            }
        }
        for (MemberRef member : homegyms.members(gymId)) {
            homegyms.deleteMember(member.id());
            changes.record(member.ownerId(), MEMBER_ENTITY, member.id(), SyncChangeKind.DELETED, member.version() + 1);
            left(member.ownerId(), gymId);
        }
    }

    private void markDeleted(Gym gym, boolean accountDeleted) {
        UUID owner = gym.getHomeOwnerId();
        ended(gym.getId(), accountDeleted);
        gym.markDeleted(clock.instant(), DELETED_NAME);
        Gym saved = gyms.saveAndFlush(gym);
        if (!accountDeleted) {
            preferences.forgetGym(owner, saved.getId());
            // Nur an die Geräte des Eigentümers: Ein gelöschtes Homegym gehört zu keinem Spiegel mehr
            changes.record(owner, GymService.ENTITY, saved.getId(), SyncChangeKind.DELETED, saved.getVersion());
        }
    }

    private GymStore.GymRow ownHome(UUID viewer, UUID gymId) {
        GymStore.GymRow gym = store.find(policy.visibleTo(viewer), gymId).orElseThrow(NotFoundException::new);
        if (!GymAccessPolicy.isOwner(gym)) {
            throw new NotFoundException();
        }
        return gym;
    }

    private ShareRef usable(String token) {
        if (token == null || !TOKEN.matcher(token).matches()) {
            throw GymErrors.shareUnavailable();
        }
        return homegyms.findShare(hash(token)).filter(share -> share.usable(clock.instant())).orElseThrow(GymErrors::shareUnavailable);
    }

    /** SHA-256 des Tokens als Hex in Kleinbuchstaben, wie es das Gerät beim Anlegen schickt. */
    static String hash(String token) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(token.getBytes(StandardCharsets.UTF_8)));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }
}
