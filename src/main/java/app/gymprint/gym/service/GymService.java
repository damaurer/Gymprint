package app.gymprint.gym.service;

import app.gymprint.gym.domain.CoordinatesSource;
import app.gymprint.gym.domain.Gym;
import app.gymprint.gym.domain.GymKind;
import app.gymprint.gym.domain.GymSearchText;
import app.gymprint.gym.domain.GymStatus;
import app.gymprint.gym.domain.Provider;
import app.gymprint.gym.repository.GymRepository;
import app.gymprint.gym.repository.GymStore;
import app.gymprint.gym.repository.ProviderRepository;
import app.gymprint.gym.service.GymDtos.DuplicateCandidateDto;
import app.gymprint.gym.service.GymDtos.GymDto;
import app.gymprint.gym.service.GymDtos.GymPageDto;
import app.gymprint.gym.service.GymDtos.NearbyGymDto;
import app.gymprint.gym.service.GymDtos.ProviderDto;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.web.rest.errors.NotFoundException;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Clock;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Gyms als gemeinsame Daten (#80, FA-GYM-01, FA-GYM-02, ADR 0053): Suche, Detail, Anbieter, Dublettenprüfung, Anlegen
 * und Umkreis. Jede Abfrage läuft über {@link GymAccessPolicy}, jeder Schreibzugriff über {@link GymWriteGuard}; jede
 * Änderung geht mit dem Bereich {@code gym:<id>} in die Änderungsfolge.
 *
 * <p>In Logs stehen höchstens IDs; Namen, Orte und Koordinaten nie (TNFA-05, FR-21).
 */
@Service
public class GymService {

    /** Name in der Änderungsfolge und in der Warteschlange. */
    public static final String ENTITY = "gym";

    public static final int DEFAULT_PAGE_SIZE = 20;
    public static final int MAX_PAGE_SIZE = 50;

    /** Höchstzahl gemeldeter Dublettenkandidaten. */
    static final int MAX_CANDIDATES = 5;

    /** Kette zusammengeführter Gyms höchstens so weit verfolgen (schützt vor Zyklen aus fehlerhafter Pflege). */
    private static final int MAX_MERGE_HOPS = 5;

    private final GymRepository gyms;
    private final ProviderRepository providers;
    private final GymStore store;
    private final GymAccessPolicy policy;
    private final GymWriteGuard guard;
    private final GymProperties properties;
    private final SyncChangeRecorder changes;
    private final GymGeocoding geocoding;
    private final Clock clock;
    private final GymChangeService history;

    public GymService(
        GymRepository gyms,
        ProviderRepository providers,
        GymStore store,
        GymAccessPolicy policy,
        GymWriteGuard guard,
        GymProperties properties,
        SyncChangeRecorder changes,
        GymGeocoding geocoding,
        Clock clock,
        GymChangeService history
    ) {
        this.gyms = gyms;
        this.providers = providers;
        this.store = store;
        this.policy = policy;
        this.guard = guard;
        this.properties = properties;
        this.changes = changes;
        this.geocoding = geocoding;
        this.clock = clock;
        this.history = history;
    }

    /** Bereich eines Gyms in der Änderungsfolge. */
    public static String scope(UUID gymId) {
        return "gym:" + gymId;
    }

    /** Suche über Name, Anbieter und Ort (FA-GYM-17); ohne Homegyms anderer, ohne zusammengeführte Gyms. */
    @Transactional(readOnly = true)
    public GymPageDto search(UUID viewer, String query, UUID providerId, String city, int page, int size) {
        GymStore.Page result = store.search(
            policy.listedFor(viewer),
            GymSearchText.normalize(query),
            providerId,
            GymSearchText.normalize(city),
            page * size,
            size
        );
        return new GymPageDto(result.rows().stream().map(GymDto::of).toList(), page, size, result.total());
    }

    /** Ein Gym; ein zusammengeführtes liefert sein Ziel (andere ID). Nicht lesbar oder unbekannt: 404. */
    @Transactional(readOnly = true)
    public GymDto get(UUID viewer, UUID id) {
        GymStore.GymRow row = store.find(policy.visibleTo(viewer), id).orElseThrow(NotFoundException::new);
        for (int hop = 0; GymStatus.MERGED.wire().equals(row.status()) && hop < MAX_MERGE_HOPS; hop++) {
            row = store.find(policy.visibleTo(viewer), row.mergedIntoId()).orElseThrow(NotFoundException::new);
        }
        return GymDto.of(row);
    }

    /** Lesbare Gyms mit diesen IDs, ohne Umleitung (Spiegel, #82). */
    @Transactional(readOnly = true)
    public List<GymDto> readableAll(UUID viewer, java.util.Collection<UUID> ids) {
        return store.findAll(policy.visibleTo(viewer), ids).stream().map(GymDto::of).toList();
    }

    /** Lesbares Gym als Zeile, ohne Umleitung; z. B. für Spiegel und andere Module. */
    @Transactional(readOnly = true)
    public Optional<GymDto> readable(UUID viewer, UUID id) {
        return store.find(policy.visibleTo(viewer), id).map(GymDto::of);
    }

    /** Aktiver Anbieter nach ID (z. B. Auswahl im Erstgespräch, #111). */
    @Transactional(readOnly = true)
    public Optional<ProviderDto> activeProvider(UUID id) {
        return providers.findById(id).filter(Provider::isActive).map(provider -> new ProviderDto(provider.getId(), provider.getName(), provider.getWebsite()));
    }

    @Transactional(readOnly = true)
    public List<ProviderDto> providers(String query, int limit) {
        return store.providers(GymSearchText.normalize(query), limit).stream().map(ProviderDto::of).toList();
    }

    /** Mögliche Dubletten vor dem Anlegen (FA-GYM-02), ähnlichste zuerst. */
    @Transactional(readOnly = true)
    public List<DuplicateCandidateDto> duplicateCheck(UUID viewer, GymInput input) {
        return candidates(viewer, input.validated());
    }

    /**
     * Legt ein öffentliches Gym an. Gibt es mögliche Dubletten und fehlt die Bestätigung „trotzdem anlegen“, ergibt das
     * 409 mit den Kandidaten. Die Person steht nur intern als „angelegt von“ am Gym.
     */
    @Transactional
    public GymDto create(UUID viewer, GymInput request) {
        GymInput input = request.validated();
        guard.check(viewer);
        Provider provider = provider(input.providerId());
        if (!input.createDespiteDuplicates()) {
            List<DuplicateCandidateDto> candidates = candidates(viewer, input);
            if (!candidates.isEmpty()) {
                throw GymErrors.duplicate(candidates);
            }
        }
        return insert(viewer, UUID.randomUUID(), input, provider);
    }

    /**
     * Anlegen aus der Warteschlange (Gemeinschaftsoperation): Der Aufrufer hat {@link #validatedForSync} und die
     * Dublettenprüfung schon gemacht. Zählt für das Tageslimit und meldet die Änderung.
     */
    @Transactional(propagation = org.springframework.transaction.annotation.Propagation.MANDATORY)
    GymDto insertFromSync(UUID viewer, UUID id, GymInput input) {
        return insert(viewer, id, input, provider(input.providerId()));
    }

    /** Prüft Angaben und Schreibrecht für eine Gemeinschaftsoperation, ohne zu zählen. */
    @Transactional(propagation = org.springframework.transaction.annotation.Propagation.MANDATORY)
    GymInput validatedForSync(UUID viewer, GymInput request) {
        GymInput input = request.validated();
        guard.check(viewer);
        provider(input.providerId());
        return input;
    }

    @Transactional(readOnly = true)
    List<DuplicateCandidateDto> candidates(UUID viewer, GymInput input) {
        Double latitude = input.latitude();
        Double longitude = input.longitude();
        return store
            .duplicates(
                policy.listedFor(viewer),
                GymSearchText.normalize(input.name()),
                GymSearchText.normalize(input.city()),
                input.postalCode(),
                latitude,
                longitude,
                properties.duplicateNameThreshold(),
                properties.duplicateRadiusMeters(),
                MAX_CANDIDATES
            )
            .stream()
            .map(candidate -> DuplicateCandidateDto.of(candidate, properties.duplicateRadiusMeters()))
            .toList();
    }

    /**
     * Gyms im Umkreis eines übergebenen Standorts (E-22: nur Rückfall, wenn der lokale Abgleich nichts findet). Die
     * Koordinaten werden auf {@code coordinate-decimals} gerundet, nur für diese Abfrage verwendet und weder
     * gespeichert noch protokolliert (FR-21). Umkreis = gewünschter Radius plus Ortungsgenauigkeit, begrenzt.
     */
    @Transactional(readOnly = true)
    public List<NearbyGymDto> nearby(UUID viewer, double latitude, double longitude, Double accuracyMeters, Integer radiusMeters, Integer limit) {
        double lat = round(latitude);
        double lon = round(longitude);
        double radius = Math.min(
            properties.nearbyMaxRadiusMeters(),
            (radiusMeters == null ? 1000 : radiusMeters) + (accuracyMeters == null ? 0 : Math.max(0, accuracyMeters))
        );
        int max = Math.min(limit == null ? properties.nearbyMaxResults() : limit, properties.nearbyMaxResults());
        return store
            .nearby(policy.listedFor(viewer), lat, lon, radius, max)
            .stream()
            .map(near -> new NearbyGymDto(GymDto.of(near.gym()), Math.round(near.distanceMeters())))
            .toList();
    }

    /** Auf {@code coordinate-decimals} Nachkommastellen gerundet (Client rundet schon, der Server noch einmal). */
    double round(double coordinate) {
        return BigDecimal.valueOf(coordinate).setScale(properties.coordinateDecimals(), RoundingMode.HALF_UP).doubleValue();
    }

    /** Stammdaten, die jedes Mitglied ändern kann (#88); Land, Koordinaten und Zeitzone nicht. */
    static final List<String> MASTER_FIELDS = List.of("name", "providerId", "address", "postalCode", "city");

    /**
     * Ändert Stammdaten eines aktiven Gyms (#88, FA-GYM-14): angegebene Felder aus {@link #MASTER_FIELDS}; Name und Ort
     * dürfen nicht leer werden. Schreibt den Verlauf ({@code reverts}: der Eintrag, den die Änderung zurücknimmt) und
     * zählt für das Tageslimit; ohne tatsächliche Änderung zählt nichts. Ändert sich die Adresse eines Gyms, dessen
     * Koordinaten nicht vom Gerät stammen, ermittelt der Server sie neu aus der Adresse (ADR 0054).
     */
    @Transactional
    public GymDto update(UUID viewer, UUID gymId, Map<String, Object> fields, UUID reverts) {
        GymStore.GymRow row = store.find(policy.visibleTo(viewer), gymId).orElseThrow(NotFoundException::new);
        Gym gym = gyms.findById(gymId).orElseThrow(NotFoundException::new);
        if (gym.getStatus() != GymStatus.ACTIVE) {
            throw EquipmentErrors.gymNotActive();
        }
        GymAccessPolicy.requireMaintain(row);
        for (String field : fields.keySet()) {
            if (!MASTER_FIELDS.contains(field)) {
                throw GymErrors.invalid();
            }
        }
        boolean home = gym.getKind() == GymKind.HOME;
        if (home && fields.keySet().stream().anyMatch(field -> !"name".equals(field))) {
            // Homegyms haben nur einen Namen (FA-GYM-18)
            throw GymErrors.invalid();
        }
        guard.check(viewer);
        Map<String, Object> before = master(gym);
        GymInput current = home ? GymInput.home(text(fields, "name", gym.getName()), gym.getTimeZone()).validatedHome() : new GymInput(
            text(fields, "name", gym.getName()),
            fields.containsKey("providerId") ? GymSyncHandler.uuid(fields.get("providerId")) : gym.getProviderId(),
            text(fields, "address", gym.getAddress()),
            text(fields, "postalCode", gym.getPostalCode()),
            text(fields, "city", gym.getCity()),
            gym.getCountry(),
            null,
            null,
            gym.getTimeZone(),
            false
        ).validated();
        Provider provider = Objects.equals(current.providerId(), gym.getProviderId()) && current.providerId() != null
            ? providers.findById(current.providerId()).orElse(null)
            : provider(current.providerId());
        gym.changeName(current.name());
        if (!home) {
            gym.changeProviderId(current.providerId());
            gym.changeAddress(current.address());
            gym.changePostalCode(current.postalCode());
            gym.changeCity(current.city());
        }
        Map<String, Object> after = master(gym);
        if (before.equals(after)) {
            return store.find(policy.visibleTo(viewer), gymId).map(GymDto::of).orElseThrow();
        }
        guard.count(viewer);
        gym.indexSearch(provider == null ? null : provider.getName());
        boolean addressChanged = !Objects.equals(before.get("address"), after.get("address")) ||
            !Objects.equals(before.get("postalCode"), after.get("postalCode")) ||
            !Objects.equals(before.get("city"), after.get("city"));
        boolean geocode = addressChanged && gym.getCoordinatesSource() != CoordinatesSource.DEVICE && gym.getAddress() != null;
        if (geocode) {
            gym.changeCoordinates(null, null, clock.instant());
        }
        Gym saved = gyms.saveAndFlush(gym);
        changes.recordScoped(scope(saved.getId()), ENTITY, saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
        Map<String, Object> oldValue = new java.util.LinkedHashMap<>();
        Map<String, Object> newValue = new java.util.LinkedHashMap<>();
        before.forEach((key, value) -> {
            if (!Objects.equals(value, after.get(key))) {
                oldValue.put(key, value);
                newValue.put(key, after.get(key));
            }
        });
        history.record(viewer, new GymChangeService.Change(saved.getId(), null, null, GymChangeService.GYM_CHANGED, oldValue, newValue, reverts));
        if (geocode) {
            geocoding.requestAfterCommit(saved.getId());
        }
        return store.find(policy.visibleTo(viewer), saved.getId()).map(GymDto::of).orElseThrow();
    }

    /** Stammdaten für Vergleich und Verlauf (IDs als Text wie im JSON des Verlaufs). */
    static Map<String, Object> master(Gym gym) {
        Map<String, Object> values = new java.util.LinkedHashMap<>();
        values.put("name", gym.getName());
        values.put("providerId", gym.getProviderId() == null ? null : gym.getProviderId().toString());
        values.put("address", gym.getAddress());
        values.put("postalCode", gym.getPostalCode());
        values.put("city", gym.getCity());
        return values;
    }

    private static String text(Map<String, Object> fields, String field, String current) {
        if (!fields.containsKey(field)) {
            return current;
        }
        Object value = fields.get(field);
        if (value == null || value instanceof String) {
            return (String) value;
        }
        throw GymErrors.invalid();
    }

    /**
     * Legt ein Homegym an (#89, FA-GYM-18): nur Name und Zeitzone, Eigentümer die Person; keine Dublettenprüfung, keine
     * Geokodierung, nie in der Suche. Zählt für das Tageslimit wie jede Gym-Änderung.
     */
    @Transactional(propagation = org.springframework.transaction.annotation.Propagation.MANDATORY)
    GymDto insertHomeFromSync(UUID viewer, UUID id, GymInput request) {
        GymInput input = request.validatedHome();
        guard.count(viewer);
        Gym saved = gyms.saveAndFlush(Gym.home(id, input.name(), input.deviceTimeZone(), viewer));
        changes.recordScoped(scope(saved.getId()), ENTITY, saved.getId(), SyncChangeKind.CREATED, saved.getVersion());
        Map<String, Object> created = new java.util.LinkedHashMap<>();
        created.put("name", saved.getName());
        created.put("kind", GymKind.HOME.wire());
        history.record(viewer, new GymChangeService.Change(saved.getId(), null, null, GymChangeService.GYM_CREATED, null, created));
        return store.find(policy.visibleTo(viewer), saved.getId()).map(GymDto::of).orElseThrow();
    }

    /**
     * Homegym aus einer Sicherung (#94): wie {@link #insertHomeFromSync}, aber ohne Tageslimit, weil die Person nur
     * ihre eigenen Daten zurückholt. Ohne eigene Transaktion, damit ungültige Angaben (Ausnahme) nur diesen Datensatz
     * verwerfen; der Aufrufer läuft im Import.
     */
    UUID insertHomeFromImport(UUID viewer, UUID id, String name, String timeZone) {
        GymInput input = new GymInput(name, null, null, null, null, null, null, null, timeZone, false).validatedHome();
        Gym saved = gyms.saveAndFlush(Gym.home(id, input.name(), input.deviceTimeZone(), viewer));
        changes.recordScoped(scope(saved.getId()), ENTITY, saved.getId(), SyncChangeKind.CREATED, saved.getVersion());
        Map<String, Object> created = new java.util.LinkedHashMap<>();
        created.put("name", saved.getName());
        created.put("kind", GymKind.HOME.wire());
        history.record(viewer, new GymChangeService.Change(saved.getId(), null, null, GymChangeService.GYM_CREATED, null, created));
        return saved.getId();
    }

    private GymDto insert(UUID viewer, UUID id, GymInput input, Provider provider) {
        guard.count(viewer);
        Gym gym = new Gym(
            id,
            input.name(),
            input.city(),
            input.country(),
            GymTimeZones.of(input.country(), input.latitude(), input.longitude(), input.deviceTimeZone()),
            viewer
        );
        gym.changeProviderId(provider == null ? null : provider.getId());
        gym.changeAddress(input.address());
        gym.changePostalCode(input.postalCode());
        // Ohne Koordinaten, aber mit Adresse: nach dem Commit aus der Adresse ermitteln (#81)
        boolean geocode = input.latitude() == null && input.address() != null;
        gym.changeCoordinates(input.latitude(), input.longitude(), geocode ? clock.instant() : null);
        gym.indexSearch(provider == null ? null : provider.getName());
        Gym saved = gyms.saveAndFlush(gym);
        changes.recordScoped(scope(saved.getId()), ENTITY, saved.getId(), SyncChangeKind.CREATED, saved.getVersion());
        Map<String, Object> created = new java.util.LinkedHashMap<>();
        created.put("name", saved.getName());
        created.put("providerId", saved.getProviderId());
        created.put("address", saved.getAddress());
        created.put("postalCode", saved.getPostalCode());
        created.put("city", saved.getCity());
        created.put("country", saved.getCountry());
        history.record(viewer, new GymChangeService.Change(saved.getId(), null, null, GymChangeService.GYM_CREATED, null, created));
        if (geocode) {
            geocoding.requestAfterCommit(saved.getId());
        }
        return store.find(policy.visibleTo(viewer), saved.getId()).map(GymDto::of).orElseThrow();
    }

    private Provider provider(UUID providerId) {
        if (providerId == null) {
            return null;
        }
        return providers.findById(providerId).filter(Provider::isActive).orElseThrow(GymErrors::providerUnavailable);
    }
}
