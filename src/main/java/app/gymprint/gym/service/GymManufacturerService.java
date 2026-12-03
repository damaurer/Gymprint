package app.gymprint.gym.service;

import app.gymprint.gym.domain.Gym;
import app.gymprint.gym.domain.GymStatus;
import app.gymprint.gym.repository.EquipmentCatalogStore;
import app.gymprint.gym.repository.EquipmentCatalogStore.ManufacturerChoice;
import app.gymprint.gym.repository.EquipmentCatalogStore.ManufacturerModelRow;
import app.gymprint.gym.repository.GymRepository;
import app.gymprint.gym.repository.GymStore;
import app.gymprint.web.rest.errors.NotFoundException;
import java.math.BigDecimal;
import java.time.Clock;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Hersteller eines Gyms und ihre Modelle beim Einrichten (#135, FA-GYM-30, docs/02 §3.7.11, ADR 0107). Gemeinsame Daten
 * wie das Gym selbst: lesen nur über {@link GymAccessPolicy} (nicht lesbar = 404), ändern mit Pflegerecht und über
 * {@link GymWriteGuard}; jede Änderung steht im Verlauf ({@link GymChangeService#GYM_MANUFACTURERS_CHANGED}, ohne
 * Rückgängig, weil die Zuweisung nur die Auswahl beim Einrichten und die Reihenfolge der Suche steuert).
 */
@Service
public class GymManufacturerService {

    /** Höchstzahl zugewiesener Hersteller je Gym. */
    public static final int MAX_MANUFACTURERS = 30;

    /** Höchstzahl Vorschläge (Anbieter und häufige). */
    static final int SUGGESTIONS = 12;

    /** Höchstzahl Modelle je Hersteller in der Abhakliste. */
    public static final int MAX_MODELS = 2000;

    private final GymStore gyms;
    private final GymRepository gymRepository;
    private final GymAccessPolicy policy;
    private final GymWriteGuard guard;
    private final EquipmentCatalogStore catalog;
    private final GymChangeService history;
    private final Clock clock;

    public GymManufacturerService(
        GymStore gyms,
        GymRepository gymRepository,
        GymAccessPolicy policy,
        GymWriteGuard guard,
        EquipmentCatalogStore catalog,
        GymChangeService history,
        Clock clock
    ) {
        this.gyms = gyms;
        this.gymRepository = gymRepository;
        this.policy = policy;
        this.guard = guard;
        this.catalog = catalog;
        this.history = history;
        this.clock = clock;
    }

    /** Hersteller mit Zahl wählbarer Modelle; {@code provider}: an anderen Standorten desselben Anbieters zugewiesen. */
    public record ManufacturerChoiceDto(UUID id, String name, long models, boolean provider) {}

    /** Zugewiesene Hersteller und Vorschläge (Anbieter zuerst, dann häufige; ohne die zugewiesenen). */
    public record GymManufacturersDto(UUID gymId, List<ManufacturerChoiceDto> assigned, List<ManufacturerChoiceDto> suggested) {}

    /** Modell eines Herstellers für die Abhakliste, nur mit den nötigen Feldern (Offline-Speicher des Clients). */
    public record ManufacturerModelDto(
        UUID id,
        long version,
        String name,
        String typeId,
        String deviceTypeId,
        String modelText,
        String productLine,
        String weightKind,
        BigDecimal weightMin,
        BigDecimal weightMax,
        BigDecimal weightStep,
        String status,
        UUID manufacturerId,
        UUID sourceId,
        LocalDate sourceAsOf,
        List<UUID> exerciseIds
    ) {}

    public record ManufacturerModelsDto(UUID manufacturerId, String name, List<ManufacturerModelDto> models) {}

    @Transactional(readOnly = true)
    public GymManufacturersDto get(UUID viewer, UUID gymId) {
        GymStore.GymRow gym = gyms.find(policy.visibleTo(viewer), gymId).orElseThrow(NotFoundException::new);
        return dto(gym);
    }

    /**
     * Ersetzt die Hersteller eines Gyms (Reihenfolge wie angegeben, ohne Doppelte). Unbekannte oder abgeschaltete
     * Hersteller ergeben 400; ohne Änderung zählt nichts.
     */
    @Transactional
    public GymManufacturersDto replace(UUID viewer, UUID gymId, List<UUID> manufacturerIds) {
        GymStore.GymRow row = gyms.find(policy.visibleTo(viewer), gymId).orElseThrow(NotFoundException::new);
        Gym gym = gymRepository.findById(gymId).orElseThrow(NotFoundException::new);
        if (gym.getStatus() != GymStatus.ACTIVE) {
            throw EquipmentErrors.gymNotActive();
        }
        GymAccessPolicy.requireMaintain(row);
        if (manufacturerIds == null || manufacturerIds.contains(null)) {
            throw GymErrors.invalid();
        }
        List<UUID> next = List.copyOf(new LinkedHashSet<>(manufacturerIds));
        if (next.size() > MAX_MANUFACTURERS) {
            throw GymErrors.invalid();
        }
        List<ManufacturerChoice> before = catalog.assignedManufacturers(gymId);
        List<UUID> previous = before.stream().map(ManufacturerChoice::id).toList();
        if (previous.equals(next)) {
            return dto(row);
        }
        // Bereits zugewiesene (auch inzwischen abgeschaltete) dürfen bleiben, neue müssen aktiv sein
        Set<UUID> added = new LinkedHashSet<>(next);
        added.removeAll(previous);
        if (!catalog.activeManufacturers(added).containsAll(added)) {
            throw GymErrors.invalid();
        }
        guard.check(viewer);
        guard.count(viewer);
        catalog.replaceGymManufacturers(gymId, next, clock.instant());
        List<ManufacturerChoice> after = catalog.assignedManufacturers(gymId);
        history.record(
            viewer,
            new GymChangeService.Change(gymId, null, null, GymChangeService.GYM_MANUFACTURERS_CHANGED, names(before), names(after))
        );
        return dto(row);
    }

    /** Wählbare Modelle eines aktiven Herstellers (unbekannt oder abgeschaltet: 404). */
    @Transactional(readOnly = true)
    public ManufacturerModelsDto models(UUID manufacturerId) {
        EquipmentCatalogStore.ManufacturerRow maker = catalog.manufacturer(manufacturerId).filter(EquipmentCatalogStore.ManufacturerRow::active).orElseThrow(NotFoundException::new);
        List<ManufacturerModelDto> models = new ArrayList<>();
        for (ManufacturerModelRow row : catalog.manufacturerModels(manufacturerId, MAX_MODELS)) {
            models.add(
                new ManufacturerModelDto(
                    row.id(),
                    row.version(),
                    row.name(),
                    row.typeId(),
                    row.deviceTypeId(),
                    row.modelText(),
                    row.productLine(),
                    row.weightKind(),
                    row.weightMin(),
                    row.weightMax(),
                    row.weightStep(),
                    row.status(),
                    manufacturerId,
                    row.sourceId(),
                    row.sourceAsOf(),
                    row.exerciseIds()
                )
            );
        }
        return new ManufacturerModelsDto(manufacturerId, maker.name(), models);
    }

    private GymManufacturersDto dto(GymStore.GymRow gym) {
        List<ManufacturerChoiceDto> assigned = catalog.assignedManufacturers(gym.id()).stream().map(row -> choice(row, false)).toList();
        Set<UUID> taken = new LinkedHashSet<>(assigned.stream().map(ManufacturerChoiceDto::id).toList());
        Map<UUID, ManufacturerChoiceDto> suggested = new LinkedHashMap<>();
        if (gym.providerId() != null) {
            for (ManufacturerChoice row : catalog.providerManufacturers(gym.providerId(), gym.id(), SUGGESTIONS)) {
                if (!taken.contains(row.id())) {
                    suggested.putIfAbsent(row.id(), choice(row, true));
                }
            }
        }
        for (ManufacturerChoice row : catalog.frequentManufacturers(SUGGESTIONS)) {
            if (suggested.size() >= SUGGESTIONS) {
                break;
            }
            if (!taken.contains(row.id())) {
                suggested.putIfAbsent(row.id(), choice(row, false));
            }
        }
        return new GymManufacturersDto(gym.id(), assigned, List.copyOf(suggested.values()));
    }

    private static ManufacturerChoiceDto choice(ManufacturerChoice row, boolean provider) {
        return new ManufacturerChoiceDto(row.id(), row.name(), row.models(), provider);
    }

    private static Map<String, Object> names(List<ManufacturerChoice> rows) {
        return Map.of("manufacturers", rows.stream().map(ManufacturerChoice::name).toList());
    }
}
