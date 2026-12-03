package app.gymprint.gym.service.catalog;

import app.gymprint.admin.service.AdminAuditService;
import app.gymprint.exercise.domain.Equipment;
import app.gymprint.exercise.service.ExerciseLibraryService;
import app.gymprint.gym.domain.EquipmentEnums;
import app.gymprint.gym.domain.EquipmentEnums.WeightKind;
import app.gymprint.gym.domain.GymSearchText;
import app.gymprint.gym.repository.EquipmentCatalogStore;
import app.gymprint.gym.repository.EquipmentCatalogStore.AssignmentRow;
import app.gymprint.gym.repository.EquipmentCatalogStore.ManufacturerRow;
import app.gymprint.gym.repository.EquipmentCatalogStore.SuggestionRow;
import app.gymprint.gym.repository.EquipmentCatalogStore.TypeRow;
import app.gymprint.gym.repository.EquipmentStore;
import app.gymprint.gym.repository.ExecutabilityStore;
import app.gymprint.gym.repository.ManufacturerSourceStore;
import app.gymprint.gym.service.GymEquipmentService;
import app.gymprint.gym.service.GymExecutability;
import app.gymprint.gym.service.GymService;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.web.rest.errors.NotFoundException;
import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.TreeMap;
import java.util.UUID;
import java.util.stream.Collectors;
import net.javacrumbs.shedlock.spring.annotation.SchedulerLock;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.ConnectionCallback;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.databind.json.JsonMapper;

/**
 * Gerätekatalog (#132, FA-ADM-07, FA-HERST-01, FR-11, ADR 0104).
 *
 * <ul>
 *   <li><b>Spiegel:</b> {@link #catalog()} liefert aktive Gerätetypen und ihre Zuordnung für alle angemeldeten Personen;
 *       der Client spiegelt sie (ETag = Revision), damit Erfassen und Ausführbarkeit offline gehen.
 *   <li><b>Pflege:</b> Gerätetypen ändern, Zuordnungen setzen und entfernen, Hersteller anlegen und ändern. Eine
 *       Zuordnung ändert viele Gyms auf einmal: {@link #assignmentImpact} nennt vorher, wie viele Gyms und Sportler
 *       betroffen sind; danach rechnen die Gyms entprellt neu ({@code GymExecutability.markDue}), und Programmvorschläge
 *       folgen über {@code GymExecutabilityChanged} der Entprellung aus #109 (vorgemerkt, nachts verarbeitet).
 *   <li><b>Übernahme der MVP-Daten:</b> {@link #suggestDeviceTypes} schlägt für Gerätedatensätze ohne feinen Typ einen
 *       vor ({@link DeviceTypeMatcher}) und ordnet freie Herstellertexte zu; alles Unsichere wird ein Prüfpunkt. Bis zur
 *       Freigabe bleibt die grobe Art.
 * </ul>
 *
 * Personen erscheinen nur als Anzahl; im Protokoll der Administration stehen nur Verweise und Zählungen.
 */
@Service
public class EquipmentCatalogService {

    private static final Logger LOG = LoggerFactory.getLogger(EquipmentCatalogService.class);
    private static final JsonMapper JSON = JsonMapper.builder().build();
    public static final int MAX_SUGGESTIONS = 500;
    static final String TARGET_TYPE = "device-type";
    static final String TARGET_MANUFACTURER = "manufacturer";
    static final String TARGET_REVIEW = "catalog-review-item";

    private final EquipmentCatalogStore store;
    private final ManufacturerSourceStore sourceStore;
    private final EquipmentStore equipment;
    private final ExecutabilityStore executabilityStore;
    private final JdbcTemplate jdbc;
    private final GymExecutability executability;
    private final ExerciseLibraryService library;
    private final SyncChangeRecorder changes;
    private final AdminAuditService audit;
    private final Clock clock;
    private final int batch;

    public EquipmentCatalogService(
        EquipmentCatalogStore store,
        ManufacturerSourceStore sourceStore,
        EquipmentStore equipment,
        ExecutabilityStore executabilityStore,
        JdbcTemplate jdbc,
        GymExecutability executability,
        ExerciseLibraryService library,
        SyncChangeRecorder changes,
        AdminAuditService audit,
        Clock clock,
        @Value("${gymprint.gym.catalog.suggestion-batch:500}") int batch
    ) {
        this.store = store;
        this.sourceStore = sourceStore;
        this.equipment = equipment;
        this.executabilityStore = executabilityStore;
        this.jdbc = jdbc;
        this.executability = executability;
        this.library = library;
        this.changes = changes;
        this.audit = audit;
        this.clock = clock;
        this.batch = batch;
    }

    public record AdjustmentDto(String nameDe, String nameEn) {}

    /** Gerätetyp im Spiegel. */
    public record DeviceTypeDto(
        String id,
        String kindId,
        String nameDe,
        String nameEn,
        List<String> libraryEquipment,
        String weightKind,
        BigDecimal weightMin,
        BigDecimal weightMax,
        BigDecimal weightStep,
        List<AdjustmentDto> adjustments,
        List<String> synonyms
    ) {}

    /**
     * Spiegel des Katalogs: aktive Typen und je Typ die Übungen, die er ausführbar macht ({@code required}) bzw. als
     * Zubehör unterstützt ({@code optional}).
     */
    public record CatalogDto(
        long revision,
        String version,
        List<DeviceTypeDto> deviceTypes,
        Map<String, List<UUID>> required,
        Map<String, List<UUID>> optional,
        List<SourceDto> sources,
        List<TemplateDto> templates,
        List<ManufacturerRefDto> manufacturers
    ) {}

    /**
     * Gym-Vorlage im Spiegel (#135, ADR 0107): Gerätetypen mit Standardanzahl und Bereich je Sprache; {@code modelId} ist
     * das Typmodell, das ein Gym übernimmt ({@link TypeModels#modelId}).
     */
    public record TemplateDto(String id, String nameDe, String nameEn, String descriptionDe, String descriptionEn, List<TemplateItemDto> items) {}

    public record TemplateItemDto(String deviceTypeId, UUID modelId, int quantity, String areaDe, String areaEn) {}

    /** Hersteller für Suche und Auswahl beim Einrichten (#135), auch offline aus dem Spiegel. */
    public record ManufacturerRefDto(UUID id, String name, List<String> aliases, long models) {}

    /**
     * Herstellerquelle mit Quellenangabe (#133, FA-HERST-07, ADR 0103): erscheint am Gerät neben „Herstellerdaten,
     * Stand …“ und unter „Hilfe und Rechtliches“.
     */
    public record SourceDto(UUID id, String manufacturer, String attribution) {}

    /** Wirkung einer Änderung: Gyms, deren ausführbare Übungen sich ändern können, und Sportler dieser Gyms. */
    public record ImpactDto(long gyms, long athletes) {}

    public record AdminTypeDto(DeviceTypeDto type, long version, int position, boolean active, Instant curatedAt, int required, int optional, int models) {}

    public record AssignmentDto(UUID exerciseId, String role, String origin) {}

    public record AdminTypeDetailDto(AdminTypeDto type, List<AssignmentDto> assignments) {}

    public record AssignmentResultDto(String deviceTypeId, UUID exerciseId, String role, ImpactDto impact) {}

    public record ManufacturerDto(UUID id, long version, String slug, String name, String country, String website, String wikidataId, String source, List<String> aliases, boolean active, boolean curated, long models) {}

    public record SuggestionDto(UUID id, String kind, Instant createdAt, UUID modelId, String modelName, String modelText, String manufacturerText, String kindId, String suggestedDeviceTypeId, UUID suggestedManufacturerId, long gyms) {}

    public record SuggestionRunDto(int deviceTypes, int withSuggestion, int manufacturersAssigned, int manufacturerReview) {}

    // --- Spiegel ---

    @Transactional(readOnly = true)
    public long revision() {
        return store.state().revision();
    }

    @Transactional(readOnly = true)
    public CatalogDto catalog() {
        EquipmentCatalogStore.State state = store.state();
        List<DeviceTypeDto> types = store.types(true).stream().map(EquipmentCatalogService::dto).toList();
        Map<String, List<UUID>> required = new TreeMap<>();
        Map<String, List<UUID>> optional = new TreeMap<>();
        for (AssignmentRow row : store.assignments(null)) {
            if (!"required".equals(row.role()) && !"optional".equals(row.role())) {
                continue;
            }
            ("required".equals(row.role()) ? required : optional).computeIfAbsent(row.deviceTypeId(), key -> new ArrayList<>()).add(row.exerciseId());
        }
        String version = String.valueOf(state.deviceTypesVersion()) + "/" + state.assignmentsVersion();
        List<SourceDto> sources = sourceStore.attributions().stream().map(row -> new SourceDto(row.sourceId(), row.manufacturerName(), row.attribution())).toList();
        List<TemplateDto> templates = store
            .templates(true)
            .stream()
            .map(row ->
                new TemplateDto(
                    row.id(),
                    row.nameDe(),
                    row.nameEn(),
                    row.descriptionDe(),
                    row.descriptionEn(),
                    row.items().stream().map(item -> new TemplateItemDto(item.deviceTypeId(), TypeModels.modelId(item.deviceTypeId()), item.quantity(), item.areaDe(), item.areaEn())).toList()
                )
            )
            .toList();
        List<ManufacturerRefDto> manufacturers = store
            .manufacturers("", 5000)
            .stream()
            .filter(ManufacturerRow::active)
            .map(row -> new ManufacturerRefDto(row.id(), row.name(), strings(row.aliases()), row.models()))
            .toList();
        version += "/" + state.templatesVersion();
        return new CatalogDto(state.revision(), version, types, required, optional, sources, templates, manufacturers);
    }

    // --- Geräteerkennung per Foto (#253) ---

    /** Herstellermodell, das zu einem erkannten Kandidaten passt. */
    public record PhotoMatchDto(UUID id, String name, String manufacturer) {}

    /** Aktive Gerätetypen für die Liste im Prompt der Geräteerkennung. */
    @Transactional(readOnly = true)
    public List<DeviceTypeDto> activeTypes() {
        return store.types(true).stream().map(EquipmentCatalogService::dto).toList();
    }

    /**
     * Gleicht Hersteller und Modell, die das Modell auf einem Foto gelesen hat, gegen den Katalog ab (#253, ADR 0109):
     * Hersteller über Name oder Alias, Modell über Name oder Modelltext, jeweils als ganzer Text nach
     * {@link GymSearchText}. Ein Modell mit anderem Gerätetyp passt nicht; ohne eindeutigen Treffer bleibt es beim
     * Gerätetyp (leer). Nichts wird geraten.
     */
    @Transactional(readOnly = true)
    public Optional<PhotoMatchDto> matchModel(String deviceTypeId, String manufacturerText, String modelText) {
        String maker = GymSearchText.normalize(manufacturerText == null ? "" : manufacturerText);
        String model = GymSearchText.normalize(modelText == null ? "" : modelText);
        if (maker.isEmpty() || model.isEmpty()) {
            return Optional.empty();
        }
        List<ManufacturerRow> makers = store
            .manufacturers("", 5000)
            .stream()
            .filter(ManufacturerRow::active)
            .filter(row -> GymSearchText.normalize(row.name()).equals(maker) || strings(row.aliases()).stream().map(GymSearchText::normalize).anyMatch(maker::equals))
            .toList();
        if (makers.size() != 1) {
            return Optional.empty();
        }
        ManufacturerRow manufacturer = makers.getFirst();
        List<EquipmentCatalogStore.ManufacturerModelRow> hits = store
            .manufacturerModels(manufacturer.id(), 2000)
            .stream()
            .filter(row -> row.deviceTypeId() == null || row.deviceTypeId().equals(deviceTypeId))
            .filter(row -> model.equals(GymSearchText.normalize(row.name())) || (row.modelText() != null && model.equals(GymSearchText.normalize(row.modelText()))))
            .toList();
        if (hits.size() != 1) {
            return Optional.empty();
        }
        return Optional.of(new PhotoMatchDto(hits.getFirst().id(), hits.getFirst().name(), manufacturer.name()));
    }

    // --- Gerätetypen ---

    @Transactional(readOnly = true)
    public List<AdminTypeDto> types() {
        return store.types(false).stream().map(EquipmentCatalogService::admin).toList();
    }

    @Transactional(readOnly = true)
    public AdminTypeDetailDto type(String id) {
        TypeRow row = store.type(id).orElseThrow(NotFoundException::new);
        List<AssignmentDto> assignments = store.assignments(id).stream().map(item -> new AssignmentDto(item.exerciseId(), item.role(), item.origin())).toList();
        return new AdminTypeDetailDto(admin(row), assignments);
    }

    /**
     * Ändert Namen, Equipment-Klassen, Gewichtsangaben, Synonyme und den Schalter „aktiv“. Danach lässt der Dateiimport
     * den Typ stehen. Ein deaktivierter Typ macht nichts mehr ausführbar; die Gyms rechnen neu.
     */
    @Transactional
    public AdminTypeDto updateType(
        UUID adminId,
        String id,
        long version,
        String nameDe,
        String nameEn,
        List<String> libraryEquipment,
        String weightKind,
        BigDecimal weightMin,
        BigDecimal weightMax,
        BigDecimal weightStep,
        List<String> synonyms,
        boolean active
    ) {
        store.lock();
        TypeRow before = store.type(id).orElseThrow(NotFoundException::new);
        String de = name(nameDe, 100);
        String en = name(nameEn, 100);
        Set<String> valid = Arrays.stream(Equipment.values()).map(Equipment::wire).collect(Collectors.toSet());
        if (libraryEquipment == null || libraryEquipment.isEmpty() || !valid.containsAll(libraryEquipment)) {
            throw CatalogErrors.invalid();
        }
        String kind = null;
        if (weightKind != null) {
            try {
                kind = EquipmentEnums.parse(WeightKind.class, weightKind).wire();
            } catch (IllegalArgumentException e) {
                throw CatalogErrors.invalid();
            }
        }
        for (BigDecimal value : new BigDecimal[] { weightMin, weightMax, weightStep }) {
            if (value != null && (value.signum() < 0 || value.compareTo(EquipmentCatalogFiles.MAX_WEIGHT) > 0 || value.stripTrailingZeros().scale() > 2)) {
                throw CatalogErrors.invalid();
            }
        }
        if (weightMin != null && weightMax != null && weightMin.compareTo(weightMax) > 0) {
            throw CatalogErrors.invalid();
        }
        List<String> cleanSynonyms = new ArrayList<>(new LinkedHashSet<>(synonyms == null ? List.<String>of() : synonyms.stream().map(value -> name(value, 100)).toList()));
        if (cleanSynonyms.size() > 30) {
            throw CatalogErrors.invalid();
        }
        Set<String> taken = new java.util.HashSet<>();
        for (TypeRow other : store.types(false)) {
            if (!other.id().equals(id)) {
                strings(other.synonyms()).forEach(value -> taken.add(GymSearchText.normalize(value)));
            }
        }
        if (cleanSynonyms.stream().map(GymSearchText::normalize).anyMatch(key -> key.isEmpty() || taken.contains(key))) {
            throw CatalogErrors.invalid();
        }
        Instant now = clock.instant();
        boolean updated = store.updateType(
            id,
            version,
            de,
            en,
            String.join(",", new LinkedHashSet<>(libraryEquipment)),
            kind,
            weightMin,
            weightMax,
            weightStep,
            JSON.writeValueAsString(cleanSynonyms),
            active,
            now
        );
        if (!updated) {
            throw CatalogErrors.conflict();
        }
        if (before.active() != active) {
            executability.markDue(equipmentGyms(Set.of(id)));
        }
        TypeModels.sync(new NamedParameterJdbcTemplate(jdbc), now);
        store.bumpRevision();
        audit.record(adminId, "device-type.change", TARGET_TYPE, null, "type=" + id + ";active=" + active);
        return admin(store.type(id).orElseThrow());
    }

    /**
     * Wirkung einer Zuordnung vor dem Aktivieren: {@code role} {@code required} (oder vorher nicht ausführbar machend)
     * fügt hinzu, alles andere nimmt eine notwendige Zuordnung weg. Ändert sich an der Ausführbarkeit nichts, sind es 0.
     */
    @Transactional(readOnly = true)
    public ImpactDto assignmentImpact(String deviceTypeId, UUID exerciseId, String role) {
        store.type(deviceTypeId).orElseThrow(NotFoundException::new);
        String before = store.assignment(deviceTypeId, exerciseId).orElse(null);
        boolean wasRequired = "required".equals(before);
        boolean willBeRequired = "required".equals(role);
        if (wasRequired == willBeRequired) {
            return new ImpactDto(0, 0);
        }
        List<UUID> gyms = store.gymsChangedBy(deviceTypeId, exerciseId, willBeRequired);
        return new ImpactDto(gyms.size(), store.athletesOf(gyms));
    }

    /**
     * Setzt ({@code required}, {@code optional}) oder entfernt ({@code null}) eine Zuordnung als Entscheidung der
     * Administration; der Dateiimport lässt sie danach stehen. Liefert die Wirkung, wie sie vorher gezeigt wurde.
     */
    @Transactional
    public AssignmentResultDto setAssignment(UUID adminId, String deviceTypeId, UUID exerciseId, String role) {
        if (role != null && !Set.of("required", "optional").contains(role)) {
            throw CatalogErrors.invalid();
        }
        store.lock();
        store.type(deviceTypeId).orElseThrow(NotFoundException::new);
        if (role != null && library.listedFacts(Set.of(exerciseId), false).isEmpty()) {
            throw CatalogErrors.invalid();
        }
        ImpactDto impact = assignmentImpact(deviceTypeId, exerciseId, role);
        String before = store.assignment(deviceTypeId, exerciseId).orElse(null);
        if (java.util.Objects.equals(before, role)) {
            return new AssignmentResultDto(deviceTypeId, exerciseId, role, new ImpactDto(0, 0));
        }
        store.setAssignment(deviceTypeId, exerciseId, role, clock.instant());
        TypeModels.sync(new NamedParameterJdbcTemplate(jdbc), clock.instant());
        if ("required".equals(before) || "required".equals(role)) {
            executability.markDue(equipmentGyms(Set.of(deviceTypeId)));
        }
        store.bumpRevision();
        audit.record(adminId, role == null ? "device-type.unassign" : "device-type.assign", TARGET_TYPE, exerciseId, "type=" + deviceTypeId + ";role=" + role + ";gyms=" + impact.gyms());
        return new AssignmentResultDto(deviceTypeId, exerciseId, role, impact);
    }

    // --- Hersteller ---

    @Transactional(readOnly = true)
    public List<ManufacturerDto> manufacturers(String query) {
        return store.manufacturers(GymSearchText.normalize(query), 500).stream().map(EquipmentCatalogService::dto).toList();
    }

    @Transactional
    public ManufacturerDto createManufacturer(UUID adminId, String name, String country, String website) {
        String clean = name(name, EquipmentCatalogFiles.MAX_MANUFACTURER_NAME);
        String search = GymSearchText.normalize(clean);
        validateMasterData(search, country, website);
        store.lock();
        if (store.nameTaken(search, null)) {
            throw CatalogErrors.manufacturerDuplicate();
        }
        UUID id = UUID.randomUUID();
        store.createManufacturer(id, clean, search, blank(country), blank(website), clock.instant());
        store.bumpRevision();
        audit.record(adminId, "manufacturer.create", TARGET_MANUFACTURER, id, null);
        return dto(store.manufacturer(id).orElseThrow());
    }

    @Transactional
    public ManufacturerDto updateManufacturer(UUID adminId, UUID id, long version, String name, String country, String website, boolean active) {
        store.manufacturer(id).orElseThrow(NotFoundException::new);
        String clean = name(name, EquipmentCatalogFiles.MAX_MANUFACTURER_NAME);
        String search = GymSearchText.normalize(clean);
        validateMasterData(search, country, website);
        store.lock();
        if (store.nameTaken(search, id)) {
            throw CatalogErrors.manufacturerDuplicate();
        }
        if (!store.updateManufacturer(id, version, clean, search, blank(country), blank(website), active, clock.instant())) {
            throw CatalogErrors.conflict();
        }
        store.bumpRevision();
        audit.record(adminId, "manufacturer.change", TARGET_MANUFACTURER, id, "active=" + active);
        return dto(store.manufacturer(id).orElseThrow());
    }

    // --- Prüfpunkte für Typ und Hersteller ---

    @Transactional(readOnly = true)
    public long openSuggestions() {
        return store.countOpenSuggestions();
    }

    @Transactional(readOnly = true)
    public List<SuggestionDto> suggestions() {
        return store.openSuggestions(MAX_SUGGESTIONS).stream().map(EquipmentCatalogService::dto).toList();
    }

    /**
     * Gibt einen Vorschlag frei: Gerätetyp ({@code deviceTypeId}, sonst der vorgeschlagene) bzw. Hersteller
     * ({@code manufacturerId}, sonst der vorgeschlagene). Ein Typ wirkt sofort in allen Gyms mit dem Datensatz.
     */
    @Transactional
    public SuggestionDto approveSuggestion(UUID adminId, UUID id, String deviceTypeId, UUID manufacturerId) {
        SuggestionRow row = store.openSuggestion(id).orElseThrow(NotFoundException::new);
        Instant now = clock.instant();
        if ("unknown-type".equals(row.kind())) {
            String type = deviceTypeId != null ? deviceTypeId : row.suggestedDeviceTypeId();
            TypeRow chosen = type == null ? null : store.type(type).filter(TypeRow::active).orElse(null);
            if (chosen == null) {
                throw CatalogErrors.invalid();
            }
            store.assignDeviceType(row.modelId(), type, now);
            // Herstellermodell mit bisher unbekanntem Typ wird erst jetzt wirksam (#133)
            store.releaseHold(row.modelId(), chosen.kindId(), now);
            List<UUID> gyms = new ArrayList<>();
            for (EquipmentStore.TouchedEquipment item : equipment.touch(List.of(row.modelId()), now)) {
                changes.recordScoped(GymService.scope(item.gymId()), GymEquipmentService.ENTITY, item.id(), SyncChangeKind.UPDATED, item.version());
                gyms.add(item.gymId());
            }
            executability.markDue(gyms.stream().distinct().toList());
            audit.record(adminId, "catalog-review.approveType", TARGET_REVIEW, id, "type=" + type + ";gyms=" + gyms.stream().distinct().count());
        } else {
            UUID manufacturer = manufacturerId != null ? manufacturerId : row.suggestedManufacturerId();
            if (manufacturer == null || store.manufacturer(manufacturer).filter(ManufacturerRow::active).isEmpty()) {
                throw CatalogErrors.invalid();
            }
            store.assignManufacturer(row.modelId(), manufacturer);
            audit.record(adminId, "catalog-review.approveManufacturer", TARGET_REVIEW, id, "manufacturer=" + manufacturer);
        }
        store.closeSuggestion(id, "approved", now);
        store.bumpRevision();
        return dto(row);
    }

    /** Verwirft einen Vorschlag; der Datensatz bekommt danach keinen neuen Typ-Vorschlag mehr vom Lauf. */
    @Transactional
    public void dismissSuggestion(UUID adminId, UUID id) {
        store.openSuggestion(id).orElseThrow(NotFoundException::new);
        store.closeSuggestion(id, "dismissed", clock.instant());
        audit.record(adminId, "catalog-review.dismiss", TARGET_REVIEW, id, null);
    }

    // --- Vorschlagslauf ---

    @Scheduled(cron = "${gymprint.gym.catalog.suggestion-cron}", zone = "UTC")
    @SchedulerLock(name = "equipment-catalog-suggestions", lockAtMostFor = "PT30M")
    void suggestionJob() {
        suggestDeviceTypes();
    }

    /**
     * Schlägt für Datensätze ohne feinen Typ (und ohne offenen oder verworfenen Vorschlag) einen Typ vor und ordnet
     * freie Herstellertexte zu. Jeder Datensatz bekommt einen Prüfpunkt, auch ohne Vorschlag („unbekannter Gerätetyp“).
     */
    @Transactional
    public SuggestionRunDto suggestDeviceTypes() {
        DeviceTypeMatcher matcher = new DeviceTypeMatcher(
            store
                .types(true)
                .stream()
                .map(type -> {
                    List<String> names = new ArrayList<>(List.of(type.nameDe(), type.nameEn()));
                    names.addAll(strings(type.synonyms()));
                    return new DeviceTypeMatcher.Candidate(type.id(), type.kindId(), names);
                })
                .toList()
        );
        Instant now = clock.instant();
        int total = 0;
        int suggested = 0;
        for (EquipmentCatalogStore.ModelForType model : store.modelsWithoutDeviceType(batch)) {
            String type = matcher.suggest(model.typeId(), model.name(), model.modelText()).orElse(null);
            store.suggestDeviceType(model.id(), type, now);
            total++;
            if (type != null) {
                suggested++;
            }
        }
        int[] manufacturers = jdbc.execute((ConnectionCallback<int[]>) connection -> new EquipmentCatalogImporter(connection).assignManufacturerTexts(now));
        if (total + manufacturers[0] + manufacturers[1] > 0) {
            store.bumpRevision();
        }
        // Nur Zählungen (TNFA-05)
        LOG.info("Equipment catalog suggestions: {} device types ({} with suggestion), {} manufacturers assigned, {} to review", total, suggested, manufacturers[0], manufacturers[1]);
        return new SuggestionRunDto(total, suggested, manufacturers[0], manufacturers[1]);
    }

    private List<UUID> equipmentGyms(Set<String> types) {
        return executabilityStore.gymsWithDeviceTypes(types);
    }

    private static void validateMasterData(String search, String country, String website) {
        if (search.isEmpty()) {
            throw CatalogErrors.invalid();
        }
        String c = blank(country);
        if (c != null && !EquipmentCatalogFiles.COUNTRY.matcher(c).matches()) {
            throw CatalogErrors.invalid();
        }
        String w = blank(website);
        if (w != null && (!w.startsWith("https://") || w.length() > 300)) {
            throw CatalogErrors.invalid();
        }
    }

    private static String name(String value, int max) {
        String clean = blank(value);
        if (clean == null || clean.length() > max || clean.contains("<") || clean.contains(">")) {
            throw CatalogErrors.invalid();
        }
        return clean;
    }

    private static String blank(String value) {
        return value == null || value.isBlank() ? null : value.strip();
    }

    static List<String> strings(String json) {
        return json == null ? List.of() : List.of(JSON.readValue(json, String[].class));
    }

    static List<AdjustmentDto> adjustments(String json) {
        return json == null ? List.of() : List.of(JSON.readValue(json, AdjustmentDto[].class));
    }

    static DeviceTypeDto dto(TypeRow row) {
        return new DeviceTypeDto(
            row.id(),
            row.kindId(),
            row.nameDe(),
            row.nameEn(),
            row.libraryEquipment(),
            row.weightKind(),
            row.weightMin(),
            row.weightMax(),
            row.weightStep(),
            adjustments(row.adjustments()),
            strings(row.synonyms())
        );
    }

    static AdminTypeDto admin(TypeRow row) {
        return new AdminTypeDto(dto(row), row.version(), row.position(), row.active(), row.curatedAt(), row.required(), row.optional(), row.models());
    }

    static ManufacturerDto dto(ManufacturerRow row) {
        return new ManufacturerDto(
            row.id(),
            row.version(),
            row.slug(),
            row.name(),
            row.country(),
            row.website(),
            row.wikidataId(),
            row.source(),
            strings(row.aliases()),
            row.active(),
            row.curatedAt() != null,
            row.models()
        );
    }

    static SuggestionDto dto(SuggestionRow row) {
        return new SuggestionDto(
            row.id(),
            row.kind(),
            row.createdAt(),
            row.modelId(),
            row.modelName(),
            row.modelText(),
            row.manufacturerText(),
            row.kindId(),
            row.suggestedDeviceTypeId(),
            row.suggestedManufacturerId(),
            row.gyms()
        );
    }
}
