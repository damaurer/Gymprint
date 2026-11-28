package app.gymprint.gym.service;

import app.gymprint.gym.domain.GymStatus;
import app.gymprint.gym.domain.Provider;
import app.gymprint.gym.domain.UserGymPreference;
import app.gymprint.gym.repository.ProviderRepository;
import app.gymprint.gym.repository.UserGymPreferenceRepository;
import app.gymprint.gym.service.GymDtos.GymDto;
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
import java.time.Clock;
import java.time.Instant;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.function.Consumer;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Component;

/**
 * Festes Gym, Anbieter, Favoriten und zuletzt genutzte Standorte in der Synchronisation (#80, FA-GYM-17, ADR 0053).
 * „Neuester gewinnt“ je Feld; die ID ist die Profil-ID. Festes Gym und Anbieter schließen sich aus und gelten deshalb
 * als ein Paar mit gemeinsamem Zeitpunkt: Wer zuletzt eins von beiden gewählt hat, gewinnt, und das andere wird leer.
 * Verweise müssen auf lesbare Gyms bzw. aktive Anbieter zeigen; ein zusammengeführtes Gym wird durch sein Ziel ersetzt.
 */
@Component
public class GymPreferenceSyncHandler extends EntitySyncHandler<UserGymPreference> {

    public static final String ENTITY = "gym-preference";

    static final String HOME_GYM = "homeGymId";
    static final String PROVIDER = "providerId";
    static final String FAVORITES = "favorites";
    static final String LAST_USED = "lastUsed";
    static final Set<String> FIELDS = Set.of(HOME_GYM, PROVIDER, FAVORITES, LAST_USED);

    private final UserGymPreferenceRepository preferences;
    private final ProviderRepository providers;
    private final GymService gyms;
    private final SyncChangeRecorder changes;
    private final Clock clock;
    private final ApplicationEventPublisher events;

    public GymPreferenceSyncHandler(
        UserGymPreferenceRepository preferences,
        ProviderRepository providers,
        GymService gyms,
        SyncChangeRecorder changes,
        Clock clock,
        SyncProperties properties,
        ApplicationEventPublisher events
    ) {
        super(changes, clock, properties);
        this.events = events;
        this.preferences = preferences;
        this.providers = providers;
        this.gyms = gyms;
        this.changes = changes;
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
    public SyncOutcome apply(UUID ownerId, SyncOperation operation) {
        if (!ownerId.equals(operation.id())) {
            throw new NotFoundException();
        }
        if (operation.op() == SyncOperationType.DELETE) {
            throw SyncErrors.operationNotAllowed();
        }
        Map<String, Object> patch = operation.patchOrEmpty();
        if (patch.get(HOME_GYM) != null && patch.get(PROVIDER) != null) {
            // genau eins oder keins
            throw GymErrors.invalid();
        }
        Optional<UserGymPreference> before = find(ownerId, operation.id());
        UUID homeBefore = before.map(UserGymPreference::getHomeGymId).orElse(null);
        UUID providerBefore = before.map(UserGymPreference::getProviderId).orElse(null);
        SyncOutcome outcome = super.apply(ownerId, operation);
        Optional<UserGymPreference> after = find(ownerId, operation.id());
        UUID homeAfter = after.map(UserGymPreference::getHomeGymId).orElse(null);
        UUID providerAfter = after.map(UserGymPreference::getProviderId).orElse(null);
        // Wechsel des festen Gyms oder Anbieters (#109, FA-PROG-08); ohne aktives Programm verwirft program das Ereignis
        if (!Objects.equals(homeBefore, homeAfter) || !Objects.equals(providerBefore, providerAfter)) {
            events.publishEvent(new GymPreferenceChanged(ownerId));
        }
        return outcome;
    }

    @Override
    protected Set<String> fields() {
        return FIELDS;
    }

    @Override
    protected Optional<UserGymPreference> find(UUID ownerId, UUID id) {
        return preferences.findByIdAndOwnerId(id, ownerId);
    }

    @Override
    protected boolean idTaken(UUID id) {
        return preferences.existsById(id);
    }

    @Override
    protected UserGymPreference newEntity(UUID ownerId, UUID id) {
        return new UserGymPreference(ownerId);
    }

    @Override
    protected void set(UserGymPreference entity, String field, Object value) {
        UUID ownerId = entity.getOwnerId();
        switch (field) {
            case HOME_GYM -> entity.changeHomeGymId(value == null ? null : gym(ownerId, GymSyncHandler.uuid(value)).id());
            case PROVIDER -> entity.changeProviderId(value == null ? null : provider(GymSyncHandler.uuid(value)));
            case FAVORITES -> entity.changeFavorites(favorites(ownerId, value));
            case LAST_USED -> entity.changeLastUsed(lastUsed(ownerId, value));
            default -> throw new IllegalArgumentException(field);
        }
    }

    @Override
    protected Map<String, Object> fieldsOf(UserGymPreference entity) {
        return fieldsOfPreference(entity);
    }

    /** Felder wie im Sync-Protokoll; auch für den Export. */
    static Map<String, Object> fieldsOfPreference(UserGymPreference entity) {
        Map<String, Object> fields = new LinkedHashMap<>();
        fields.put(HOME_GYM, entity.getHomeGymId());
        fields.put(PROVIDER, entity.getProviderId());
        fields.put(FAVORITES, entity.getFavorites());
        Map<String, UUID> lastUsed = new java.util.TreeMap<>();
        entity.getLastUsed().forEach((provider, gym) -> lastUsed.put(provider.toString(), gym));
        fields.put(LAST_USED, lastUsed);
        return fields;
    }

    /** Festes Gym und Anbieter teilen sich den jüngeren Zeitpunkt der beiden. */
    @Override
    protected FieldClocks clocks(UserGymPreference entity) {
        return paired(FieldClocks.parse(entity.getFieldClock()));
    }

    @Override
    protected void setClocks(UserGymPreference entity, FieldClocks clocks) {
        entity.changeFieldClock(paired(clocks).format());
    }

    private static FieldClocks paired(FieldClocks clocks) {
        Instant home = clocks.get(HOME_GYM);
        Instant provider = clocks.get(PROVIDER);
        if (home == null && provider == null) {
            return clocks;
        }
        Instant latest = home == null ? provider : provider == null ? home : home.isAfter(provider) ? home : provider;
        return clocks.with(HOME_GYM, latest).with(PROVIDER, latest);
    }

    @Override
    protected UserGymPreference save(UserGymPreference entity) {
        return preferences.saveAndFlush(entity);
    }

    @Override
    protected void delete(UserGymPreference entity) {
        throw SyncErrors.operationNotAllowed();
    }

    @Override
    protected void forEach(UUID ownerId, Consumer<UserGymPreference> action) {
        preferences.findByIdAndOwnerId(ownerId, ownerId).ifPresent(action);
    }

    /** Legt die Vorlieben außerhalb der Warteschlange an (Import) und meldet sie. */
    UserGymPreference create(UUID ownerId, Map<String, Object> fields) {
        UserGymPreference entity = new UserGymPreference(ownerId);
        FieldClocks clocks = FieldClocks.empty();
        Instant now = clock.instant();
        for (Map.Entry<String, Object> field : fields.entrySet()) {
            set(entity, field.getKey(), field.getValue());
            clocks = clocks.with(field.getKey(), now);
        }
        setClocks(entity, clocks);
        UserGymPreference saved = preferences.saveAndFlush(entity);
        changes.record(ownerId, ENTITY, saved.getId(), app.gymprint.sync.service.SyncChangeKind.CREATED, saved.getVersion());
        return saved;
    }

    /**
     * Die Person kann ein Gym nicht mehr lesen (Ende der Mitnutzung eines Homegyms, #89, FA-GYM-18c): War es das feste
     * Gym, wird es zurückgesetzt; aus Favoriten und zuletzt genutzten Standorten fällt es heraus. Meldet die neue
     * Version, damit das Gerät seinen Spiegel nachlädt.
     */
    void forgetGym(UUID ownerId, UUID gymId) {
        preferences
            .findByIdAndOwnerId(ownerId, ownerId)
            .ifPresent(entity -> {
                boolean changed = false;
                if (gymId.equals(entity.getHomeGymId())) {
                    entity.changeHomeGymId(null);
                    changed = true;
                }
                if (entity.getFavorites().contains(gymId)) {
                    entity.changeFavorites(entity.getFavorites().stream().filter(id -> !gymId.equals(id)).toList());
                    changed = true;
                }
                if (entity.getLastUsed().containsValue(gymId)) {
                    Map<UUID, UUID> lastUsed = new LinkedHashMap<>(entity.getLastUsed());
                    lastUsed.values().removeIf(gymId::equals);
                    entity.changeLastUsed(lastUsed);
                    changed = true;
                }
                if (changed) {
                    UserGymPreference saved = preferences.saveAndFlush(entity);
                    changes.record(ownerId, ENTITY, saved.getId(), app.gymprint.sync.service.SyncChangeKind.UPDATED, saved.getVersion());
                }
            });
    }

    /**
     * Zusammenführen (#90): ersetzt das Gym in festem Gym, Favoriten und „zuletzt genutzt“ durch das Ziel; doppelte
     * Favoriten fallen weg. Liefert, ob sich etwas geändert hat.
     */
    boolean reassignGym(UUID ownerId, UUID fromGymId, UUID toGymId) {
        return preferences
            .findByIdAndOwnerId(ownerId, ownerId)
            .map(entity -> {
                boolean changed = false;
                if (fromGymId.equals(entity.getHomeGymId())) {
                    entity.changeHomeGymId(toGymId);
                    changed = true;
                }
                if (entity.getFavorites().contains(fromGymId)) {
                    entity.changeFavorites(new ArrayList<>(new LinkedHashSet<>(entity.getFavorites().stream().map(id -> fromGymId.equals(id) ? toGymId : id).toList())));
                    changed = true;
                }
                if (entity.getLastUsed().containsValue(fromGymId)) {
                    Map<UUID, UUID> lastUsed = new LinkedHashMap<>(entity.getLastUsed());
                    lastUsed.replaceAll((provider, gym) -> fromGymId.equals(gym) ? toGymId : gym);
                    entity.changeLastUsed(lastUsed);
                    changed = true;
                }
                if (changed) {
                    UserGymPreference saved = preferences.saveAndFlush(entity);
                    changes.record(ownerId, ENTITY, saved.getId(), app.gymprint.sync.service.SyncChangeKind.UPDATED, saved.getVersion());
                }
                return changed;
            })
            .orElse(false);
    }

    /** Lesbares Gym; ein zusammengeführtes wird durch sein Ziel ersetzt. */
    private GymDto gym(UUID ownerId, UUID id) {
        try {
            GymDto gym = gyms.get(ownerId, id);
            if (GymStatus.MERGED.wire().equals(gym.status())) {
                throw GymErrors.invalid();
            }
            return gym;
        } catch (NotFoundException e) {
            throw GymErrors.invalid();
        }
    }

    private UUID provider(UUID id) {
        return providers.findById(id).filter(Provider::isActive).map(Provider::getId).orElseThrow(GymErrors::providerUnavailable);
    }

    private List<UUID> favorites(UUID ownerId, Object value) {
        if (value == null) {
            return List.of();
        }
        if (!(value instanceof List<?> list) || list.size() > UserGymPreference.MAX_FAVORITES) {
            throw GymErrors.invalid();
        }
        Set<UUID> ids = new LinkedHashSet<>();
        for (Object item : list) {
            ids.add(gym(ownerId, GymSyncHandler.uuid(item)).id());
        }
        return new ArrayList<>(ids);
    }

    private Map<UUID, UUID> lastUsed(UUID ownerId, Object value) {
        if (value == null) {
            return Map.of();
        }
        if (!(value instanceof Map<?, ?> map) || map.size() > UserGymPreference.MAX_FAVORITES) {
            throw GymErrors.invalid();
        }
        Map<UUID, UUID> result = new LinkedHashMap<>();
        for (Map.Entry<?, ?> entry : map.entrySet()) {
            UUID provider = GymSyncHandler.uuid(entry.getKey());
            GymDto gym = gym(ownerId, GymSyncHandler.uuid(entry.getValue()));
            if (!provider.equals(gym.providerId())) {
                throw GymErrors.invalid();
            }
            result.put(provider, gym.id());
        }
        return result;
    }
}
