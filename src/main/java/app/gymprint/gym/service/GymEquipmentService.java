package app.gymprint.gym.service;

import app.gymprint.gym.domain.EquipmentEnums.EquipmentStatus;
import app.gymprint.gym.domain.EquipmentModel;
import app.gymprint.gym.domain.EquipmentStatusReport;
import app.gymprint.gym.domain.EquipmentType;
import app.gymprint.gym.domain.GymEquipment;
import app.gymprint.gym.domain.GymStatus;
import app.gymprint.gym.repository.EquipmentModelRepository;
import app.gymprint.gym.repository.EquipmentStatusReportRepository;
import app.gymprint.gym.repository.EquipmentStore;
import app.gymprint.gym.repository.GymEquipmentRepository;
import app.gymprint.gym.repository.GymStore;
import app.gymprint.gym.service.EquipmentDtos.AreaDto;
import app.gymprint.gym.service.EquipmentDtos.CopyResultDto;
import app.gymprint.gym.service.EquipmentDtos.GymEquipmentDto;
import app.gymprint.gym.service.EquipmentDtos.GymEquipmentListDto;
import app.gymprint.gym.service.EquipmentInput.Action;
import app.gymprint.gym.service.EquipmentInput.EquipmentChange;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.web.rest.errors.NotFoundException;
import java.time.Clock;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collection;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.TreeMap;
import java.util.UUID;
import java.util.function.Consumer;
import java.util.function.Function;
import java.util.stream.Collectors;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Gerätebestand der Gyms (#83, FA-GYM-03, FA-GYM-04, FA-GYM-07, FR-19, FR-20, ADR 0056): Bestand nach Bereichen,
 * Übernehmen eines Gerätedatensatzes, Anzahl, Bereich und eigene Gewichtswerte, Bestätigen, Entfernen, Statusmeldungen
 * und die Kopie eines Gyms. Lesen nur über {@link GymAccessPolicy} (nicht lesbares Gym: 404), jeder Schreibzugriff über
 * {@link GymWriteGuard}, jede Änderung in den Änderungsverlauf und mit dem Bereich {@code gym:<id>} in die
 * Änderungsfolge.
 *
 * <p>Regeln:
 *
 * <ul>
 *   <li>Übernehmen und Ändern gelten als Bestätigung (FR-20); eine Kopie übernimmt alles „ungeprüft“.
 *   <li>„Entfernen“ nimmt ein ungeprüftes Gerät sofort für alle aus dem Gym (Einrichten nach einer Kopie); ein
 *       bestätigtes wird als „nicht mehr da“ gemeldet, damit niemand allein einen geprüften Bestand leert.
 *   <li>„Defekt“ und „nicht mehr da“ gelten für die meldende Person sofort, für alle erst mit #87. „Wieder verfügbar“
 *       wirkt sofort für alle und schließt offene Meldungen.
 * </ul>
 */
@Service
public class GymEquipmentService {

    /** Name in der Änderungsfolge und in der Warteschlange. */
    public static final String ENTITY = "gym-equipment";

    private final GymEquipmentRepository equipment;
    private final EquipmentModelRepository models;
    private final EquipmentStatusReportRepository reports;
    private final EquipmentStore store;
    private final GymStore gyms;
    private final GymAccessPolicy policy;
    private final GymWriteGuard guard;
    private final GymChangeService history;
    private final GymMirror mirror;
    private final SyncChangeRecorder changes;
    private final GymExecutability executability;
    private final Clock clock;

    public GymEquipmentService(
        GymEquipmentRepository equipment,
        EquipmentModelRepository models,
        EquipmentStatusReportRepository reports,
        EquipmentStore store,
        GymStore gyms,
        GymAccessPolicy policy,
        GymWriteGuard guard,
        GymChangeService history,
        GymMirror mirror,
        SyncChangeRecorder changes,
        GymExecutability executability,
        Clock clock
    ) {
        this.equipment = equipment;
        this.models = models;
        this.reports = reports;
        this.store = store;
        this.gyms = gyms;
        this.policy = policy;
        this.guard = guard;
        this.history = history;
        this.mirror = mirror;
        this.changes = changes;
        this.executability = executability;
        this.clock = clock;
    }

    /**
     * Bestand eines Gyms nach Bereichen (alphabetisch, ohne Bereich zuletzt), darin nach Art und Bezeichnung. Entfernte
     * Geräte nur mit {@code includeRemoved}.
     */
    @Transactional(readOnly = true)
    public GymEquipmentListDto list(UUID viewer, UUID gymId, boolean includeRemoved) {
        readableGym(viewer, gymId);
        List<GymEquipmentDto> items = dtos(viewer, equipment.findAllByGymIdOrderByIdAsc(gymId))
            .stream()
            .filter(item -> includeRemoved || !EquipmentStatus.REMOVED.wire().equals(item.effectiveStatus()))
            .toList();
        return new GymEquipmentListDto(gymId, group(items));
    }

    /** Ein Gerät, wenn die Person sein Gym lesen darf (Warteschlange, Änderungsfolge). */
    @Transactional(readOnly = true)
    public Optional<GymEquipmentDto> readable(UUID viewer, UUID id) {
        return equipment
            .findById(id)
            .filter(item -> gyms.find(policy.visibleTo(viewer), item.getGymId()).isPresent())
            .map(item -> dtos(viewer, List.of(item)).getFirst());
    }

    /** Alle Geräte der gespiegelten Gyms (Erstbefüllung). */
    @Transactional(readOnly = true)
    public void snapshot(UUID viewer, Consumer<Map<String, Object>> sink) {
        Collection<UUID> gymIds = mirror.gymIds(viewer);
        if (gymIds.isEmpty()) {
            return;
        }
        dtos(viewer, equipment.findAllByGymIdInOrderByIdAsc(gymIds)).forEach(item -> sink.accept(item.state()));
    }

    /**
     * Eine Änderung an einem Gym-Gerät (REST, Sammelpflege, Warteschlange). {@code gymId} ist das Gym aus dem Pfad
     * oder leer; ein Gerät eines anderen Gyms ist dann „nicht gefunden“.
     */
    @Transactional
    public GymEquipmentDto apply(UUID viewer, UUID gymId, EquipmentChange change) {
        if (change.action() == Action.ADOPT) {
            return adopt(viewer, gymId, change);
        }
        if (change.id() == null) {
            throw GymErrors.invalid();
        }
        GymEquipment item = equipment.findById(change.id()).orElseThrow(NotFoundException::new);
        if (gymId != null && !gymId.equals(item.getGymId())) {
            throw new NotFoundException();
        }
        activeGym(viewer, item.getGymId());
        if (change.gymId() != null && !change.gymId().equals(item.getGymId())) {
            throw GymErrors.invalid();
        }
        EquipmentModel model = models.findById(item.getModelId()).orElseThrow();
        return switch (change.action()) {
            case UPDATE -> update(viewer, item, model, change);
            case CONFIRM -> confirm(viewer, item, model);
            case REMOVE -> remove(viewer, item, model);
            case REPORT -> report(viewer, item, model, change.status());
            case ADOPT -> throw new IllegalStateException();
        };
    }

    /**
     * Kopie eines Gyms (FA-GYM-07): übernimmt alle nicht entfernten Geräte des Quell-Gyms mit Anzahl, Bereich und
     * Werten (samt Kennzeichen „abweichend“) in ein Gym ohne Geräte; alle sind „ungeprüft“. Zählt als eine Änderung für
     * das Tageslimit, schreibt aber je Gerät einen Eintrag in den Änderungsverlauf.
     */
    @Transactional
    public CopyResultDto copy(UUID viewer, UUID gymId, UUID sourceId) {
        activeGym(viewer, gymId);
        readableGym(viewer, sourceId);
        if (gymId.equals(sourceId)) {
            throw GymErrors.invalid();
        }
        if (equipment.existsByGymIdAndStatusNot(gymId, EquipmentStatus.REMOVED)) {
            throw EquipmentErrors.gymNotEmpty();
        }
        guard.count(viewer);
        Map<UUID, EquipmentModel> byId = modelsOf(equipment.findAllByGymIdOrderByIdAsc(sourceId));
        int copied = 0;
        for (GymEquipment source : equipment.findAllByGymIdOrderByIdAsc(sourceId)) {
            if (source.getStatus() == EquipmentStatus.REMOVED) {
                continue;
            }
            GymEquipment copy = new GymEquipment(UUID.randomUUID(), gymId, byId.get(source.getModelId()));
            copy.copyValuesFrom(source);
            GymEquipment saved = equipment.saveAndFlush(copy);
            Map<String, Object> values = values(saved);
            values.put("copiedFrom", sourceId);
            history.record(viewer, new GymChangeService.Change(gymId, saved.getModelId(), saved.getId(), GymChangeService.EQUIPMENT_ADDED, null, values));
            changes.recordScoped(GymService.scope(gymId), ENTITY, saved.getId(), SyncChangeKind.CREATED, saved.getVersion());
            copied++;
        }
        executability.markDue(List.of(gymId));
        return new CopyResultDto(copied, new GymEquipmentListDto(gymId, group(dtos(viewer, equipment.findAllByGymIdOrderByIdAsc(gymId)))));
    }

    // --- Aktionen ---

    private GymEquipmentDto adopt(UUID viewer, UUID pathGymId, EquipmentChange change) {
        UUID gymId = change.gymId() != null ? change.gymId() : pathGymId;
        if (gymId == null || change.modelId() == null || (pathGymId != null && !pathGymId.equals(gymId))) {
            throw GymErrors.invalid();
        }
        activeGym(viewer, gymId);
        EquipmentModel model = models.findById(change.modelId()).orElseThrow(NotFoundException::new);
        if (change.id() != null) {
            Optional<GymEquipment> existing = equipment.findById(change.id());
            if (existing.isPresent()) {
                // Dasselbe Übernehmen noch einmal (Quittung verloren): nichts Neues
                if (existing.get().getGymId().equals(gymId) && existing.get().getModelId().equals(model.getId())) {
                    return dtos(viewer, List.of(existing.get())).getFirst();
                }
                throw GymErrors.invalid();
            }
        }
        guard.check(viewer);
        GymEquipment item = new GymEquipment(change.id() == null ? UUID.randomUUID() : change.id(), gymId, model);
        applyValues(item, model, change);
        Instant now = clock.instant();
        item.confirmed(now);
        guard.count(viewer);
        GymEquipment saved = equipment.saveAndFlush(item);
        store.insertConfirmation(saved.getId(), viewer, "confirmed", now);
        history.record(viewer, new GymChangeService.Change(gymId, model.getId(), saved.getId(), GymChangeService.EQUIPMENT_ADDED, null, values(saved)));
        changes.recordScoped(GymService.scope(gymId), ENTITY, saved.getId(), SyncChangeKind.CREATED, saved.getVersion());
        executability.markDue(List.of(gymId));
        return dtos(viewer, List.of(saved)).getFirst();
    }

    private GymEquipmentDto update(UUID viewer, GymEquipment item, EquipmentModel model, EquipmentChange change) {
        guard.check(viewer);
        Map<String, Object> before = values(item);
        applyValues(item, model, change);
        Map<String, Object> after = values(item);
        if (before.equals(after)) {
            return dtos(viewer, List.of(item)).getFirst();
        }
        Instant now = clock.instant();
        item.confirmed(now);
        guard.count(viewer);
        GymEquipment saved = equipment.saveAndFlush(item);
        store.insertConfirmation(saved.getId(), viewer, "confirmed", now);
        Map<String, Object> oldValue = new LinkedHashMap<>();
        Map<String, Object> newValue = new LinkedHashMap<>();
        before.forEach((key, value) -> {
            if (!Objects.equals(value, after.get(key))) {
                oldValue.put(key, value);
                newValue.put(key, after.get(key));
            }
        });
        history.record(viewer, new GymChangeService.Change(saved.getGymId(), saved.getModelId(), saved.getId(), GymChangeService.EQUIPMENT_CHANGED, oldValue, newValue));
        changes.recordScoped(GymService.scope(saved.getGymId()), ENTITY, saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
        return dtos(viewer, List.of(saved)).getFirst();
    }

    private GymEquipmentDto confirm(UUID viewer, GymEquipment item, EquipmentModel model) {
        Instant now = clock.instant();
        guard.count(viewer);
        item.confirmed(now);
        GymEquipment saved = equipment.saveAndFlush(item);
        store.insertConfirmation(saved.getId(), viewer, "confirmed", now);
        changes.recordScoped(GymService.scope(saved.getGymId()), ENTITY, saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
        return dtos(viewer, List.of(saved)).getFirst();
    }

    private GymEquipmentDto remove(UUID viewer, GymEquipment item, EquipmentModel model) {
        if (item.getStatus() == EquipmentStatus.REMOVED) {
            return dtos(viewer, List.of(item)).getFirst();
        }
        if (!item.isUnverified()) {
            return report(viewer, item, model, EquipmentStatus.REMOVED);
        }
        guard.count(viewer);
        String old = item.getStatus().wire();
        Instant now = clock.instant();
        item.changeStatus(EquipmentStatus.REMOVED, now);
        GymEquipment saved = equipment.saveAndFlush(item);
        reports.findAllOpen(saved.getId()).forEach(open -> open.close(now));
        history.record(
            viewer,
            new GymChangeService.Change(saved.getGymId(), saved.getModelId(), saved.getId(), GymChangeService.EQUIPMENT_REMOVED, Map.of("status", old), Map.of("status", "removed"))
        );
        changes.recordScoped(GymService.scope(saved.getGymId()), ENTITY, saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
        executability.markDue(List.of(saved.getGymId()));
        return dtos(viewer, List.of(saved)).getFirst();
    }

    private GymEquipmentDto report(UUID viewer, GymEquipment item, EquipmentModel model, EquipmentStatus status) {
        Instant now = clock.instant();
        if (status == EquipmentStatus.AVAILABLE) {
            List<EquipmentStatusReport> open = reports.findAllOpen(item.getId());
            guard.count(viewer);
            String old = item.getStatus().wire();
            open.forEach(report -> report.close(now));
            item.changeStatus(EquipmentStatus.AVAILABLE, now);
            item.confirmed(now);
            GymEquipment saved = equipment.saveAndFlush(item);
            store.insertConfirmation(saved.getId(), viewer, "confirmed", now);
            if (!old.equals(EquipmentStatus.AVAILABLE.wire())) {
                executability.markDue(List.of(saved.getGymId()));
                history.record(
                    viewer,
                    new GymChangeService.Change(saved.getGymId(), saved.getModelId(), saved.getId(), GymChangeService.EQUIPMENT_STATUS_CHANGED, Map.of("status", old), Map.of("status", "available"))
                );
            }
            changes.recordScoped(GymService.scope(saved.getGymId()), ENTITY, saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
            return dtos(viewer, List.of(saved)).getFirst();
        }
        if (item.getStatus() == status) {
            return dtos(viewer, List.of(item)).getFirst();
        }
        guard.count(viewer);
        Optional<EquipmentStatusReport> own = reports.findOpen(item.getId(), viewer);
        if (own.isPresent()) {
            own.get().changeReportedStatus(status, now);
            reports.saveAndFlush(own.get());
        } else {
            reports.saveAndFlush(new EquipmentStatusReport(UUID.randomUUID(), item.getId(), viewer, status, now));
        }
        // Gilt erst für die meldende Person: nur ihre Änderungsfolge (ihr Stand zeigt die eigene Meldung)
        changes.record(viewer, ENTITY, item.getId(), SyncChangeKind.UPDATED, item.getVersion());
        return dtos(viewer, List.of(item)).getFirst();
    }

    // --- Hilfen ---

    private static void applyValues(GymEquipment item, EquipmentModel model, EquipmentChange change) {
        change.quantity().ifPresent().ifPresent(item::changeQuantity);
        if (change.area().present()) {
            item.changeArea(change.area().value());
        }
        if (change.weightMin().present()) {
            item.changeWeightMin(change.weightMin().value(), model);
        }
        if (change.weightMax().present()) {
            item.changeWeightMax(change.weightMax().value(), model);
        }
        if (change.weightStep().present()) {
            item.changeWeightStep(change.weightStep().value(), model);
        }
        if (item.getWeightMin() != null && item.getWeightMax() != null && item.getWeightMin().compareTo(item.getWeightMax()) > 0) {
            throw GymErrors.invalid();
        }
    }

    /** Werte für Vergleich und Änderungsverlauf. */
    private static Map<String, Object> values(GymEquipment item) {
        Map<String, Object> values = new LinkedHashMap<>();
        values.put("modelId", item.getModelId());
        values.put("quantity", item.getQuantity());
        values.put("area", item.getArea());
        values.put("weightMin", EquipmentModelService.plain(item.getWeightMin()));
        values.put("weightMax", EquipmentModelService.plain(item.getWeightMax()));
        values.put("weightStep", EquipmentModelService.plain(item.getWeightStep()));
        values.put("weightMinCustom", item.isWeightMinCustom());
        values.put("weightMaxCustom", item.isWeightMaxCustom());
        values.put("weightStepCustom", item.isWeightStepCustom());
        return values;
    }

    private GymStore.GymRow readableGym(UUID viewer, UUID gymId) {
        return gyms.find(policy.visibleTo(viewer), gymId).orElseThrow(NotFoundException::new);
    }

    /** Lesbar und aktiv; gesperrte und zusammengeführte Gyms bekommen keine Geräteänderungen. */
    private GymStore.GymRow activeGym(UUID viewer, UUID gymId) {
        GymStore.GymRow gym = readableGym(viewer, gymId);
        if (!GymStatus.ACTIVE.wire().equals(gym.status())) {
            throw EquipmentErrors.gymNotActive();
        }
        return gym;
    }

    private Map<UUID, EquipmentModel> modelsOf(List<GymEquipment> items) {
        return models
            .findAllByIdIn(items.stream().map(GymEquipment::getModelId).distinct().toList())
            .stream()
            .collect(Collectors.toMap(EquipmentModel::getId, Function.identity()));
    }

    private List<GymEquipmentDto> dtos(UUID viewer, List<GymEquipment> items) {
        if (items.isEmpty()) {
            return List.of();
        }
        Map<UUID, EquipmentModel> byId = modelsOf(items);
        Map<UUID, String> own = store.openReports(viewer, items.stream().map(GymEquipment::getId).toList());
        return items.stream().map(item -> GymEquipmentDto.of(item, byId.get(item.getModelId()), own.get(item.getId()))).toList();
    }

    private static final Comparator<GymEquipmentDto> IN_AREA = Comparator.<GymEquipmentDto>comparingInt(item ->
        EquipmentType.of(item.typeId()).map(Enum::ordinal).orElse(99)
    )
        .thenComparing(item -> item.name().toLowerCase(Locale.ROOT))
        .thenComparing(GymEquipmentDto::id);

    private static List<AreaDto> group(List<GymEquipmentDto> items) {
        Map<String, List<GymEquipmentDto>> byArea = new TreeMap<>(String.CASE_INSENSITIVE_ORDER);
        List<GymEquipmentDto> withoutArea = new ArrayList<>();
        for (GymEquipmentDto item : items) {
            if (item.area() == null) {
                withoutArea.add(item);
            } else {
                byArea.computeIfAbsent(item.area(), key -> new ArrayList<>()).add(item);
            }
        }
        List<AreaDto> areas = new ArrayList<>();
        byArea.forEach((area, list) -> areas.add(new AreaDto(area, list.stream().sorted(IN_AREA).toList())));
        if (!withoutArea.isEmpty()) {
            areas.add(new AreaDto(null, withoutArea.stream().sorted(IN_AREA).toList()));
        }
        return areas;
    }
}
