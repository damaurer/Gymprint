package app.gymprint.gym.service;

import app.gymprint.account.data.ImportIds;
import app.gymprint.account.data.ImportMode;
import app.gymprint.account.data.ImportResult;
import app.gymprint.account.data.UserDataContributor;
import app.gymprint.account.data.UserDataOrder;
import app.gymprint.account.data.UserDataReader;
import app.gymprint.account.data.UserDataWriter;
import app.gymprint.gym.domain.EquipmentModel;
import app.gymprint.gym.domain.Gym;
import app.gymprint.gym.domain.GymContributionBan;
import app.gymprint.gym.domain.GymKind;
import app.gymprint.gym.domain.GymMember;
import app.gymprint.gym.domain.GymSearchText;
import app.gymprint.gym.domain.GymShare;
import app.gymprint.gym.domain.UserGymPreference;
import app.gymprint.gym.repository.EquipmentModelRepository;
import app.gymprint.gym.repository.EquipmentStore;
import app.gymprint.gym.repository.GymChangeStore;
import app.gymprint.gym.repository.GymContributionBanRepository;
import app.gymprint.gym.repository.GymContributionCounter;
import app.gymprint.gym.repository.GymMemberRepository;
import app.gymprint.gym.repository.GymRepository;
import app.gymprint.gym.repository.GymShareRepository;
import app.gymprint.gym.repository.UserGymPreferenceRepository;
import app.gymprint.web.rest.errors.GymprintException;
import java.time.Instant;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;
import org.springframework.stereotype.Component;

/**
 * Datenvertrag der Gyms (#80, #83): Export der Vorlieben, der Ausschlüsse, der selbst angelegten Gyms und Gerätedatensätze (Datenauskunft
 * über „angelegt von“). Der Import legt nur die Vorlieben an, wenn es noch keine gibt, und übernimmt nur Verweise auf
 * Gyms und Anbieter, die es gibt und die die Person lesen darf. Bei der Kontolöschung bleiben die Gyms; nur der
 * Personenbezug wird entfernt (FA-GYM-01, E-19).
 */
@Component
class GymDataContributor implements UserDataContributor {

    static final String SECTION = "gyms";
    static final String PREFERENCE = "gymPreference";
    static final String CREATED_GYM = "createdGym";
    static final String BAN = "contributionBan";
    static final String CREATED_EQUIPMENT_MODEL = "createdEquipmentModel";
    static final String ABUSE_REPORT = "gymAbuseReport";
    static final String HOMEGYM = "homegym";
    static final String HOMEGYM_SHARE = "homegymShare";
    static final String HOMEGYM_MEMBERSHIP = "homegymMembership";
    static final String HOMEGYM_EQUIPMENT = "homegymEquipment";

    private final UserGymPreferenceRepository preferences;
    private final GymContributionBanRepository bans;
    private final GymContributionCounter counter;
    private final GymRepository gyms;
    private final GymPreferenceSyncHandler handler;
    private final EquipmentModelRepository models;
    private final EquipmentStore equipment;
    private final GymChangeStore history;
    private final GymShareRepository shares;
    private final GymMemberRepository members;
    private final HomegymSharing sharing;
    private final GymService service;
    private final GymEquipmentService gymEquipment;

    GymDataContributor(
        UserGymPreferenceRepository preferences,
        GymContributionBanRepository bans,
        GymContributionCounter counter,
        GymRepository gyms,
        GymPreferenceSyncHandler handler,
        EquipmentModelRepository models,
        EquipmentStore equipment,
        GymChangeStore history,
        GymShareRepository shares,
        GymMemberRepository members,
        HomegymSharing sharing,
        GymService service,
        GymEquipmentService gymEquipment
    ) {
        this.service = service;
        this.gymEquipment = gymEquipment;
        this.preferences = preferences;
        this.bans = bans;
        this.counter = counter;
        this.gyms = gyms;
        this.handler = handler;
        this.models = models;
        this.equipment = equipment;
        this.history = history;
        this.shares = shares;
        this.members = members;
        this.sharing = sharing;
    }

    /** Feldnamen wie im Sync-Protokoll; {@code lastUsed}: Anbieter-ID → Gym-ID. */
    record GymPreferenceRecord(UUID homeGymId, UUID providerId, List<UUID> favorites, Map<String, UUID> lastUsed) {
        @SuppressWarnings("unchecked")
        static GymPreferenceRecord of(UserGymPreference entity) {
            Map<String, Object> fields = GymPreferenceSyncHandler.fieldsOfPreference(entity);
            return new GymPreferenceRecord(
                entity.getHomeGymId(),
                entity.getProviderId(),
                entity.getFavorites(),
                (Map<String, UUID>) fields.get(GymPreferenceSyncHandler.LAST_USED)
            );
        }
    }

    record CreatedGymRecord(UUID id, String name, String city, String country, Instant createdAt) {}

    /** Von der Person erfasster Gerätedatensatz (#83); Beiträge bleiben bei der Kontolöschung ohne Personenbezug. */
    record CreatedEquipmentModelRecord(UUID id, String name, String typeId, Instant createdAt) {}

    /** Missbrauchsmeldung der Person (#88); bleibt bei der Kontolöschung ohne Personenbezug für die Moderation. */
    record AbuseReportRecord(UUID id, UUID gymId, UUID changeId, String reason, String text, String status, Instant createdAt) {}

    /** Eigenes Homegym (#89); bei der Kontolöschung gelöscht. */
    record HomegymRecord(UUID id, String name, String timeZone, Instant createdAt) {}

    /** Teilen-Link eines eigenen Homegyms (#89), ohne Prüfsumme. */
    record HomegymShareRecord(UUID id, UUID gymId, String permission, Instant expiresAt, boolean revoked, Instant createdAt) {}

    /** Mitnutzung eines fremden Homegyms (#89), ohne Eigentümer. */
    record HomegymMembershipRecord(UUID id, UUID gymId, String permission, Instant joinedAt) {}

    record ContributionBanRecord(String reason, Instant until, Instant createdAt) {}

    @Override
    public int getOrder() {
        return UserDataOrder.GYMS;
    }

    @Override
    public String section() {
        return SECTION;
    }

    @Override
    public Set<Class<?>> entities() {
        return Set.of(UserGymPreference.class, GymContributionBan.class, GymShare.class, GymMember.class);
    }

    @Override
    public void export(UUID ownerId, UserDataWriter writer) {
        preferences.findByIdAndOwnerId(ownerId, ownerId).map(GymPreferenceRecord::of).ifPresent(record -> writer.write(PREFERENCE, record));
        for (Gym gym : gyms.findAllByCreatedByOrderByIdAsc(ownerId)) {
            if (gym.getKind() == GymKind.PUBLIC) {
                writer.write(CREATED_GYM, new CreatedGymRecord(gym.getId(), gym.getName(), gym.getCity(), gym.getCountry(), gym.getCreatedAt()));
            }
        }
        for (EquipmentModel model : models.findAllByCreatedByOrderByIdAsc(ownerId)) {
            writer.write(CREATED_EQUIPMENT_MODEL, new CreatedEquipmentModelRecord(model.getId(), model.getName(), model.getType().id(), model.getCreatedAt()));
        }
        for (GymChangeStore.AbuseReportRow report : history.abuseReportsBy(ownerId)) {
            writer.write(ABUSE_REPORT, new AbuseReportRecord(report.id(), report.gymId(), report.changeId(), report.reason(), report.text(), report.status(), report.createdAt()));
        }
        for (Gym gym : gyms.findAllByHomeOwnerIdOrderByIdAsc(ownerId)) {
            if (!gym.isDeleted()) {
                writer.write(HOMEGYM, new HomegymRecord(gym.getId(), gym.getName(), gym.getTimeZone(), gym.getCreatedAt()));
            }
        }
        for (Gym gym : gyms.findAllByHomeOwnerIdOrderByIdAsc(ownerId)) {
            if (!gym.isDeleted()) {
                gymEquipment.homeEquipment(gym.getId()).forEach(item -> writer.write(HOMEGYM_EQUIPMENT, item));
            }
        }
        for (GymShare share : shares.findAllByOwnerIdOrderByIdAsc(ownerId)) {
            writer.write(
                HOMEGYM_SHARE,
                new HomegymShareRecord(share.getId(), share.getGymId(), share.getPermission().wire(), share.getExpiresAt(), share.isRevoked(), share.getCreatedAt())
            );
        }
        for (GymMember member : members.findAllByOwnerIdOrderByIdAsc(ownerId)) {
            writer.write(HOMEGYM_MEMBERSHIP, new HomegymMembershipRecord(member.getId(), member.getGymId(), member.getPermission().wire(), member.getJoinedAt()));
        }
        for (GymContributionBan ban : bans.findAllByOwnerIdOrderByIdAsc(ownerId)) {
            writer.write(BAN, new ContributionBanRecord(ban.getReason(), ban.getUntil(), ban.getCreatedAt()));
        }
    }

    /**
     * Import (#94): eigene Homegyms werden neu angelegt, wenn es sie bei der Person weder unter ihrer ID noch unter
     * ihrem Namen gibt, samt ihren Geräten (Gerätedatensätze über ihre ID); vorhandene Homegyms behalten ihren Stand.
     * Danach die Vorlieben, wenn es noch keine gibt, mit Verweisen auf die importierten Homegyms. Öffentliche Gyms,
     * Gerätedatensätze, Meldungen, Teilen-Links, Mitnutzungen und Ausschlüsse kommen nicht aus einer Datei.
     */
    @Override
    public ImportResult importData(UUID ownerId, UserDataReader reader, ImportMode mode) {
        long created = 0;
        long existing = 0;
        long conflicts = 0;
        ImportIds ids = reader.ids();
        Map<String, UUID> ownByName = new HashMap<>();
        Set<UUID> own = new HashSet<>();
        for (Gym gym : gyms.findAllByHomeOwnerIdOrderByIdAsc(ownerId)) {
            if (!gym.isDeleted()) {
                ownByName.putIfAbsent(GymSearchText.normalize(gym.getName()), gym.getId());
                own.add(gym.getId());
            }
        }
        Set<UUID> fresh = new HashSet<>();
        for (HomegymRecord record : reader.read(HOMEGYM, HomegymRecord.class)) {
            if (record.id() != null && own.contains(record.id())) {
                existing++;
                continue;
            }
            UUID sameName = record.name() == null ? null : ownByName.get(GymSearchText.normalize(record.name()));
            if (sameName != null) {
                ids.map(record.id(), sameName);
                existing++;
                continue;
            }
            UUID id = record.id() == null ? UUID.randomUUID() : record.id();
            if (gyms.findById(id).isPresent()) {
                id = ImportIds.replacement(ownerId, id);
            }
            if (gyms.findById(id).isPresent()) {
                id = UUID.randomUUID();
            }
            try {
                id = service.insertHomeFromImport(ownerId, id, record.name(), record.timeZone());
            } catch (GymprintException e) {
                conflicts++;
                continue;
            }
            ids.map(record.id(), id);
            ownByName.putIfAbsent(GymSearchText.normalize(record.name()), id);
            own.add(id);
            fresh.add(id);
            created++;
        }
        for (GymEquipmentService.HomeEquipment record : reader.read(HOMEGYM_EQUIPMENT, GymEquipmentService.HomeEquipment.class)) {
            UUID gymId = ids.resolve(record.gymId());
            if (gymId == null || !own.contains(gymId)) {
                conflicts++;
                continue;
            }
            if (!fresh.contains(gymId)) {
                // Vorhandenes Homegym: dessen Stand bleibt
                existing++;
                continue;
            }
            try {
                gymEquipment.importHome(ownerId, gymId, record);
            } catch (GymprintException e) {
                conflicts++;
                continue;
            }
            created++;
        }
        for (GymPreferenceRecord file : reader.read(PREFERENCE, GymPreferenceRecord.class)) {
            GymPreferenceRecord record = resolved(file, ids);
            var current = preferences.findByIdAndOwnerId(ownerId, ownerId);
            if (current.isPresent()) {
                if (GymPreferenceRecord.of(current.get()).equals(record)) {
                    existing++;
                } else {
                    conflicts++;
                }
                continue;
            }
            created++;
            handler.create(ownerId, usable(ownerId, record));
        }
        return new ImportResult(SECTION, created, existing, conflicts);
    }

    private static GymPreferenceRecord resolved(GymPreferenceRecord record, ImportIds ids) {
        List<UUID> favorites = record.favorites() == null ? null : record.favorites().stream().map(ids::resolve).toList();
        Map<String, UUID> lastUsed = null;
        if (record.lastUsed() != null) {
            lastUsed = new LinkedHashMap<>();
            for (Map.Entry<String, UUID> entry : record.lastUsed().entrySet()) {
                lastUsed.put(entry.getKey(), ids.resolve(entry.getValue()));
            }
        }
        return new GymPreferenceRecord(ids.resolve(record.homeGymId()), record.providerId(), favorites, lastUsed);
    }

    /** Nur Verweise, die die Person heute noch setzen dürfte; der Rest fällt weg, statt den Import scheitern zu lassen. */
    private Map<String, Object> usable(UUID ownerId, GymPreferenceRecord record) {
        Map<String, Object> fields = new LinkedHashMap<>();
        UserGymPreference probe = new UserGymPreference(ownerId);
        if (record.homeGymId() != null && accepted(probe, GymPreferenceSyncHandler.HOME_GYM, record.homeGymId().toString())) {
            fields.put(GymPreferenceSyncHandler.HOME_GYM, record.homeGymId().toString());
        } else if (record.providerId() != null && accepted(probe, GymPreferenceSyncHandler.PROVIDER, record.providerId().toString())) {
            fields.put(GymPreferenceSyncHandler.PROVIDER, record.providerId().toString());
        }
        List<String> favorites = record.favorites() == null
            ? List.of()
            : record
                .favorites()
                .stream()
                .filter(Objects::nonNull)
                .map(UUID::toString)
                .filter(id -> accepted(probe, GymPreferenceSyncHandler.FAVORITES, List.of(id)))
                .limit(UserGymPreference.MAX_FAVORITES)
                .toList();
        fields.put(GymPreferenceSyncHandler.FAVORITES, favorites);
        Map<String, String> lastUsed = new LinkedHashMap<>();
        if (record.lastUsed() != null) {
            record
                .lastUsed()
                .forEach((provider, gym) -> {
                    if (gym != null && accepted(probe, GymPreferenceSyncHandler.LAST_USED, Map.of(provider, gym.toString()))) {
                        lastUsed.put(provider, gym.toString());
                    }
                });
        }
        fields.put(GymPreferenceSyncHandler.LAST_USED, lastUsed);
        return fields;
    }

    private boolean accepted(UserGymPreference probe, String field, Object value) {
        try {
            handler.set(probe, field, value);
            return true;
        } catch (GymprintException rejected) {
            return false;
        }
    }

    @Override
    public void deleteAll(UUID ownerId) {
        // Zuerst die Homegyms (#89): gelöscht markiert, Mitnutzende verlieren den Zugriff; eigene Mitnutzungen enden
        sharing.deleteAllFor(ownerId);
        shares.deleteAllByOwnerId(ownerId);
        gyms.anonymize(ownerId);
        equipment.anonymize(ownerId);
        history.anonymize(ownerId);
        preferences.deleteAllByOwnerId(ownerId);
        bans.deleteAllByOwnerId(ownerId);
        counter.deleteAllByOwnerId(ownerId);
    }

    @Override
    public long count(UUID ownerId) {
        return preferences.countByOwnerId(ownerId) + bans.countByOwnerId(ownerId) + shares.countByOwnerId(ownerId) + members.countByOwnerId(ownerId);
    }
}
