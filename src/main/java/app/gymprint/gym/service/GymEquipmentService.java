package app.gymprint.gym.service;

import app.gymprint.gym.domain.EquipmentEnums.EquipmentStatus;
import app.gymprint.gym.domain.EquipmentModel;
import app.gymprint.gym.domain.EquipmentStatusReport;
import app.gymprint.gym.domain.EquipmentType;
import app.gymprint.gym.domain.GymEquipment;
import app.gymprint.gym.domain.GymKind;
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
import app.gymprint.gym.service.EquipmentInput.Via;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.web.rest.errors.NotFoundException;
import io.micrometer.core.instrument.MeterRegistry;
import java.time.Clock;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collection;
import java.util.Comparator;
import java.math.BigDecimal;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;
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
 *   <li>„Defekt“ und „nicht mehr da“ gelten für die meldende Person sofort, für alle nach den Regeln aus
 *       {@link EquipmentReports} (#87). „Wieder verfügbar“ wirkt sofort für alle und schließt offene Meldungen; „Stimmt“
 *       widerspricht offenen Meldungen anderer.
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
    private final EquipmentReports reporting;
    private final EquipmentReportProperties reportProperties;
    private final MeterRegistry meters;
    private final GymAnomalies anomalies;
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
        EquipmentReports reporting,
        EquipmentReportProperties reportProperties,
        MeterRegistry meters,
        GymAnomalies anomalies,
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
        this.reporting = reporting;
        this.reportProperties = reportProperties;
        this.meters = meters;
        this.anomalies = anomalies;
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

    /**
     * Bestand eines geteilten Homegyms für die Vorschau eines Links (#89), ohne entfernte Geräte. Prüft bewusst nicht
     * die Leseregel: Das hat {@code HomegymSharing} mit dem Token schon getan.
     */
    @Transactional(readOnly = true)
    GymEquipmentListDto previewList(UUID viewer, UUID gymId) {
        List<GymEquipmentDto> items = dtos(viewer, equipment.findAllByGymIdOrderByIdAsc(gymId))
            .stream()
            .filter(item -> !EquipmentStatus.REMOVED.wire().equals(item.effectiveStatus()))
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
        GymStore.GymRow gym = activeGym(viewer, item.getGymId());
        if (change.gymId() != null && !change.gymId().equals(item.getGymId())) {
            throw GymErrors.invalid();
        }
        if (change.action() != Action.REPORT || change.status() == EquipmentStatus.REMOVED) {
            // Mit „Nur ansehen“ bleibt nur die Meldung „Defekt“ bzw. „läuft wieder“ (FA-GYM-18b)
            GymAccessPolicy.requireMaintain(gym);
        }
        EquipmentModel model = models.findById(item.getModelId()).orElseThrow();
        boolean homegym = GymKind.HOME.wire().equals(gym.kind());
        GymEquipmentDto result = switch (change.action()) {
            case UPDATE -> update(viewer, item, model, change);
            case CONFIRM -> confirm(viewer, item, model);
            case REMOVE -> remove(viewer, item, model, homegym, change.reportedAt());
            case REPORT -> report(viewer, item, model, change.status(), homegym, change.reportedAt());
            case ADOPT -> throw new IllegalStateException();
        };
        if (change.via() == Via.QUESTION) {
            // Antwort auf „Stimmt das noch?“ (FA-GYM-11), ohne Personenbezug
            String answer = change.action() == Action.REPORT ? change.status().wire() : change.action().name().toLowerCase(Locale.ROOT);
            meters.counter(QUESTION_METER, "answer", answer).increment();
        }
        return result;
    }

    /** Zähler {@code gymprint.gym.equipment.question.answers} mit {@code answer}. */
    static final String QUESTION_METER = "gymprint.gym.equipment.question.answers";

    /** Höchstzahl Übungen bzw. ausgeschlossener Geräte einer Bestätigungsfrage. */
    public static final int QUESTION_LIMIT = 200;

    /**
     * Nächste offene Bestätigungsfrage nach einem Training (FA-GYM-11, docs/02 §3.4): höchstens ein Gerät nach
     * {@link ConfirmationQuestionRules}. {@code exerciseIds} sind die Übungen des Trainings, {@code excludedIds} Geräte,
     * die die Person in den letzten 14 Tagen übersprungen hat (das weiß nur ihr Gerät). Leer, wenn nichts in Frage kommt,
     * das Gym nicht aktiv ist oder die Person ein Homegym nur ansehen darf (#89).
     */
    @Transactional(readOnly = true)
    public Optional<GymEquipmentDto> question(UUID viewer, UUID gymId, Collection<UUID> exerciseIds, Collection<UUID> excludedIds) {
        GymStore.GymRow gym = readableGym(viewer, gymId);
        if (exerciseIds.size() > QUESTION_LIMIT || excludedIds.size() > QUESTION_LIMIT) {
            throw GymErrors.invalid();
        }
        if (!GymStatus.ACTIVE.wire().equals(gym.status()) || exerciseIds.isEmpty() || !GymAccessPolicy.canMaintain(gym)) {
            // Mit „Nur ansehen“ (#89) keine Frage: „Stimmt“ und „Nicht mehr da“ wären Pflege
            return Optional.empty();
        }
        List<GymEquipmentDto> items = dtos(viewer, equipment.findAllByGymIdOrderByIdAsc(gymId));
        List<ConfirmationQuestionRules.Device> devices = items
            .stream()
            .map(item ->
                new ConfirmationQuestionRules.Device(
                    item.id().toString(),
                    item.name(),
                    item.status(),
                    item.ownReport(),
                    item.pendingByOthers(),
                    item.lastConfirmedAt(),
                    item.exerciseIds().stream().map(UUID::toString).toList()
                )
            )
            .toList();
        Set<String> session = exerciseIds.stream().map(UUID::toString).collect(Collectors.toSet());
        Set<String> excluded = excludedIds.stream().map(UUID::toString).collect(Collectors.toSet());
        return ConfirmationQuestionRules.choose(devices, session, excluded, clock.instant(), reportProperties.questionAfter()).flatMap(chosen ->
            items.stream().filter(item -> item.id().toString().equals(chosen.id())).findFirst()
        );
    }

    /**
     * Kopie eines Gyms (FA-GYM-07): übernimmt alle nicht entfernten Geräte des Quell-Gyms mit Anzahl, Bereich und
     * Werten (samt Kennzeichen „abweichend“) in ein Gym ohne Geräte; alle sind „ungeprüft“. Zählt als eine Änderung für
     * das Tageslimit, schreibt aber je Gerät einen Eintrag in den Änderungsverlauf.
     */
    @Transactional
    public CopyResultDto copy(UUID viewer, UUID gymId, UUID sourceId) {
        GymAccessPolicy.requireMaintain(activeGym(viewer, gymId));
        GymStore.GymRow sourceGym = readableGym(viewer, sourceId);
        if (GymKind.HOME.wire().equals(sourceGym.kind()) && !GymAccessPolicy.isOwner(sourceGym)) {
            // Homegyms anderer sind nie Kopierquelle (#89); die Kopie nach Ende des Zugriffs entsteht auf dem Gerät
            throw new NotFoundException();
        }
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

    // --- Rückgängig (#88) ---

    /** Aktuelle Werte und Status eines Geräts für den Vergleich beim Rückgängig; unbekannt: leer. */
    @Transactional(propagation = org.springframework.transaction.annotation.Propagation.MANDATORY)
    Optional<Map<String, Object>> currentValues(UUID equipmentId) {
        return equipment
            .findById(equipmentId)
            .map(item -> {
                Map<String, Object> values = values(item);
                values.put("status", item.getStatus().wire());
                return values;
            });
    }

    /**
     * Rückgängig eines Anlegens, Entfernens oder Wiederherstellens: setzt den Status für alle sofort ({@code removed}
     * schließt offene Meldungen), schreibt {@code equipment-removed} bzw. {@code equipment-restored} mit Verweis auf den
     * zurückgenommenen Eintrag und zählt für das Tageslimit. Der Aufrufer hat Gym und Konflikt geprüft.
     */
    @Transactional(propagation = org.springframework.transaction.annotation.Propagation.MANDATORY)
    void revertStatus(UUID viewer, UUID equipmentId, EquipmentStatus target, UUID reverts) {
        GymEquipment item = equipment.findById(equipmentId).orElseThrow(NotFoundException::new);
        guard.count(viewer);
        Instant now = clock.instant();
        String old = item.getStatus().wire();
        item.changeStatus(target, now);
        if (target == EquipmentStatus.REMOVED) {
            reports.findAllOpen(item.getId()).forEach(open -> open.close(now));
        }
        GymEquipment saved = equipment.saveAndFlush(item);
        String kind = target == EquipmentStatus.REMOVED ? GymChangeService.EQUIPMENT_REMOVED : GymChangeService.EQUIPMENT_RESTORED;
        history.record(viewer, new GymChangeService.Change(saved.getGymId(), saved.getModelId(), saved.getId(), kind, Map.of("status", old), Map.of("status", target.wire()), reverts));
        changes.recordScoped(GymService.scope(saved.getGymId()), ENTITY, saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
        executability.markDue(List.of(saved.getGymId()));
    }

    /**
     * Rückgängig einer Wertänderung: stellt Anzahl, Bereich und Gewichtswerte aus {@code old} her (ein Gewicht ohne
     * Kennzeichen „abweichend“ folgt wieder dem Datensatz), schreibt {@code equipment-changed} mit Verweis und zählt für
     * das Tageslimit. Gilt nicht als Bestätigung.
     */
    @Transactional(propagation = org.springframework.transaction.annotation.Propagation.MANDATORY)
    void revertValues(UUID viewer, UUID equipmentId, Map<String, Object> old, UUID reverts) {
        GymEquipment item = equipment.findById(equipmentId).orElseThrow(NotFoundException::new);
        EquipmentModel model = models.findById(item.getModelId()).orElseThrow();
        Map<String, Object> before = values(item);
        if (old.get("quantity") instanceof Number quantity) {
            item.changeQuantity(quantity.intValue());
        }
        if (old.containsKey("area")) {
            item.changeArea((String) old.get("area"));
        }
        restoreWeight(old, "weightMin", item.isWeightMinCustom(), item.getWeightMin(), value -> item.changeWeightMin(value, model));
        restoreWeight(old, "weightMax", item.isWeightMaxCustom(), item.getWeightMax(), value -> item.changeWeightMax(value, model));
        restoreWeight(old, "weightStep", item.isWeightStepCustom(), item.getWeightStep(), value -> item.changeWeightStep(value, model));
        if (item.getWeightMin() != null && item.getWeightMax() != null && item.getWeightMin().compareTo(item.getWeightMax()) > 0) {
            throw GymErrors.invalid();
        }
        Map<String, Object> after = values(item);
        guard.count(viewer);
        GymEquipment saved = equipment.saveAndFlush(item);
        Map<String, Object> oldValue = new LinkedHashMap<>();
        Map<String, Object> newValue = new LinkedHashMap<>();
        before.forEach((key, value) -> {
            if (!Objects.equals(value, after.get(key))) {
                oldValue.put(key, value);
                newValue.put(key, after.get(key));
            }
        });
        history.record(viewer, new GymChangeService.Change(saved.getGymId(), saved.getModelId(), saved.getId(), GymChangeService.EQUIPMENT_CHANGED, oldValue, newValue, reverts));
        changes.recordScoped(GymService.scope(saved.getGymId()), ENTITY, saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
    }

    private static void restoreWeight(Map<String, Object> old, String field, boolean custom, java.math.BigDecimal current, Consumer<java.math.BigDecimal> change) {
        if (!old.containsKey(field) && !old.containsKey(field + "Custom")) {
            return;
        }
        boolean wasCustom = old.containsKey(field + "Custom") ? Boolean.TRUE.equals(old.get(field + "Custom")) : custom;
        if (!wasCustom) {
            change.accept(null);
            return;
        }
        Object value = old.containsKey(field) ? old.get(field) : (current == null ? null : current.toPlainString());
        change.accept(value == null ? null : new java.math.BigDecimal(value.toString()));
    }

    // --- Aktionen ---

    private GymEquipmentDto adopt(UUID viewer, UUID pathGymId, EquipmentChange change) {
        UUID gymId = change.gymId() != null ? change.gymId() : pathGymId;
        if (gymId == null || change.modelId() == null || (pathGymId != null && !pathGymId.equals(gymId))) {
            throw GymErrors.invalid();
        }
        GymAccessPolicy.requireMaintain(activeGym(viewer, gymId));
        // Zusammengeführter Datensatz (#90): eine offline vorbereitete Übernahme nimmt das Ziel; verworfen: 409
        EquipmentModel model = models.findById(change.modelId()).orElseThrow(NotFoundException::new);
        for (int hop = 0; model.getMergedIntoId() != null && hop < 5; hop++) {
            model = models.findById(model.getMergedIntoId()).orElseThrow(NotFoundException::new);
        }
        if (!model.isReviewable()) {
            throw GymErrors.modelNotReviewable();
        }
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

    /** Gerät eines Homegyms im Export (#94); Gewichte nur, wenn sie am Gerät vom Datensatz abweichen. */
    public record HomeEquipment(UUID id, UUID gymId, UUID modelId, int quantity, String area, BigDecimal weightMin, BigDecimal weightMax, BigDecimal weightStep) {
        static HomeEquipment of(GymEquipment item) {
            return new HomeEquipment(
                item.getId(),
                item.getGymId(),
                item.getModelId(),
                item.getQuantity(),
                item.getArea(),
                item.isWeightMinCustom() ? item.getWeightMin() : null,
                item.isWeightMaxCustom() ? item.getWeightMax() : null,
                item.isWeightStepCustom() ? item.getWeightStep() : null
            );
        }
    }

    /** Vorhandene, nicht entfernte Geräte eines Homegyms für den Export (#94). */
    List<HomeEquipment> homeEquipment(UUID gymId) {
        return equipment.findAllByGymIdOrderByIdAsc(gymId).stream().filter(item -> item.getStatus() != EquipmentStatus.REMOVED).map(HomeEquipment::of).toList();
    }

    /**
     * Gerät eines aus einer Sicherung neu angelegten Homegyms (#94): wie Übernehmen, aber ohne Tageslimit und ohne
     * Bestätigung; der Gerätedatensatz wird über seine ID wiederverwendet (zusammengeführt: das Ziel). Ohne eigene
     * Transaktion (der Import läuft in einer); ungültige Werte oder ein fehlender Datensatz werfen
     * {@link app.gymprint.web.rest.errors.GymprintException} und verwerfen nur dieses Gerät.
     */
    UUID importHome(UUID viewer, UUID gymId, HomeEquipment record) {
        EquipmentModel model = models.findById(record.modelId()).orElseThrow(GymErrors::invalid);
        for (int hop = 0; model.getMergedIntoId() != null && hop < 5; hop++) {
            model = models.findById(model.getMergedIntoId()).orElseThrow(GymErrors::invalid);
        }
        if (!model.isReviewable()) {
            throw GymErrors.modelNotReviewable();
        }
        UUID id = record.id() == null ? UUID.randomUUID() : record.id();
        if (equipment.findById(id).isPresent()) {
            id = app.gymprint.account.data.ImportIds.replacement(viewer, id);
        }
        if (equipment.findById(id).isPresent()) {
            id = UUID.randomUUID();
        }
        GymEquipment item = new GymEquipment(id, gymId, model);
        // Gleiche Prüfung wie beim Übernehmen über die Warteschlange
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("quantity", record.quantity());
        body.put("area", record.area());
        if (record.weightMin() != null) {
            body.put("weightMin", record.weightMin());
        }
        if (record.weightMax() != null) {
            body.put("weightMax", record.weightMax());
        }
        if (record.weightStep() != null) {
            body.put("weightStep", record.weightStep());
        }
        applyValues(item, model, EquipmentInput.equipment(body, id, Action.ADOPT));
        item.confirmed(clock.instant());
        GymEquipment saved = equipment.saveAndFlush(item);
        history.record(viewer, new GymChangeService.Change(gymId, model.getId(), saved.getId(), GymChangeService.EQUIPMENT_ADDED, null, values(saved)));
        changes.recordScoped(GymService.scope(gymId), ENTITY, saved.getId(), SyncChangeKind.CREATED, saved.getVersion());
        executability.markDue(List.of(gymId));
        return saved.getId();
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
        // „Ja“ widerspricht offenen Meldungen anderer und erledigt die eigene (#87)
        reporting.dispute(viewer, item);
        GymEquipment saved = equipment.saveAndFlush(item);
        store.insertConfirmation(saved.getId(), viewer, "confirmed", now);
        changes.recordScoped(GymService.scope(saved.getGymId()), ENTITY, saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
        return dtos(viewer, List.of(saved)).getFirst();
    }

    /**
     * „Aus dem Gym nehmen“ (ADR 0119): sofort, wenn die Person das Gerät hinzugefügt hat oder es nie bestätigt wurde;
     * sonst ist es eine Stimme zum Entfernen (Meldung „nicht mehr da“, {@link EquipmentReports}).
     */
    private GymEquipmentDto remove(UUID viewer, GymEquipment item, EquipmentModel model, boolean homegym, Instant reportedAt) {
        if (item.getStatus() == EquipmentStatus.REMOVED) {
            return dtos(viewer, List.of(item)).getFirst();
        }
        String way = item.isUnverified() ? "unverified" : viewer.equals(store.addedBy(List.of(item.getId())).get(item.getId())) ? "own" : null;
        if (way == null) {
            return report(viewer, item, model, EquipmentStatus.REMOVED, homegym, reportedAt);
        }
        guard.count(viewer);
        return dtos(viewer, List.of(removeNow(viewer, item, way))).getFirst();
    }

    /**
     * Darf {@code viewer} das Gerät sofort entfernen (ADR 0119)? Ja, wenn es nie bestätigt wurde oder die Person es
     * hinzugefügt hat; die Administration ({@link GymModerationScope}) immer. Für Rückgängig von „hinzugefügt“.
     */
    @Transactional(propagation = org.springframework.transaction.annotation.Propagation.MANDATORY)
    boolean mayRemoveAtOnce(UUID viewer, UUID equipmentId) {
        if (GymModerationScope.active()) {
            return true;
        }
        GymEquipment item = equipment.findById(equipmentId).orElseThrow(NotFoundException::new);
        return item.isUnverified() || (viewer != null && viewer.equals(store.addedBy(List.of(equipmentId)).get(equipmentId)));
    }

    /**
     * Entfernt ein Gerät durch die Administration (ADR 0119): immer sofort, als Moderation (kein Tageslimit, Verlauf
     * „von der Administration“). Unbekannt: 404; schon entfernt: unverändert.
     */
    @Transactional
    public GymEquipmentDto removeByAdmin(UUID adminId, UUID equipmentId) {
        return GymModerationScope.run(adminId, () -> {
            GymEquipment item = equipment.findById(equipmentId).orElseThrow(NotFoundException::new);
            if (item.getStatus() == EquipmentStatus.REMOVED) {
                return dtos(adminId, List.of(item)).getFirst();
            }
            return dtos(adminId, List.of(removeNow(adminId, item, "admin"))).getFirst();
        });
    }

    /** Status „entfernt“ für alle, offene Meldungen erledigt, Verlauf mit Grund {@code way}, Ausführbarkeit. */
    private GymEquipment removeNow(UUID actor, GymEquipment item, String way) {
        String old = item.getStatus().wire();
        Instant now = clock.instant();
        item.changeStatus(EquipmentStatus.REMOVED, now);
        GymEquipment saved = equipment.saveAndFlush(item);
        reports.findAllOpen(saved.getId()).forEach(open -> open.close(now));
        Map<String, Object> newValue = new java.util.LinkedHashMap<>();
        newValue.put("status", "removed");
        newValue.put("reason", way);
        history.record(
            actor,
            new GymChangeService.Change(saved.getGymId(), saved.getModelId(), saved.getId(), GymChangeService.EQUIPMENT_REMOVED, Map.of("status", old), newValue)
        );
        changes.recordScoped(GymService.scope(saved.getGymId()), ENTITY, saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
        executability.markDue(List.of(saved.getGymId()));
        meters.counter(REMOVALS_METER, "way", way).increment();
        return saved;
    }

    /** Zähler {@code gymprint.gym.equipment.removals} mit {@code way} ({@code own}, {@code unverified}, {@code admin}). */
    static final String REMOVALS_METER = "gymprint.gym.equipment.removals";

    private GymEquipmentDto report(UUID viewer, GymEquipment item, EquipmentModel model, EquipmentStatus status, boolean homegym, Instant reportedAt) {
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
        // Für die meldende Person sofort (ihr Stand zeigt die eigene Meldung), für alle nach E-18 (#87)
        GymEquipment saved = reporting.report(viewer, item, status, reportedAt, homegym);
        // Viele Meldungen einer Person in kurzer Zeit ergeben einen Prüfpunkt (#88)
        anomalies.afterReport(viewer, status.wire());
        return dtos(viewer, List.of(saved)).getFirst();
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
        List<UUID> ids = items.stream().map(GymEquipment::getId).toList();
        Map<UUID, String> own = store.openReports(viewer, ids);
        Map<UUID, EquipmentStore.Pending> pending = store.pendingReports(viewer, ids);
        Map<UUID, UUID> addedBy = store.addedBy(ids);
        Map<UUID, Integer> votes = store.removalVotes(ids);
        java.util.Set<UUID> tied = store.tiedGyms(viewer);
        Instant now = clock.instant();
        return items
            .stream()
            .map(item -> {
                EquipmentStore.Pending open = pending.get(item.getId());
                // „Nicht mehr da“ hat keine Wartezeit, nur Stimmen (ADR 0119)
                GymEquipmentDto.Pending shown = open == null
                    ? GymEquipmentDto.Pending.NONE
                    : new GymEquipmentDto.Pending(open.status(), EquipmentStatus.REMOVED.wire().equals(open.status()) ? null : reporting.effectiveFrom(open.since()), open.byOthers());
                GymEquipmentDto.Removal removal = new GymEquipmentDto.Removal(
                    item.isUnverified() || (viewer != null && viewer.equals(addedBy.get(item.getId()))),
                    tied.contains(item.getGymId()),
                    votes.getOrDefault(item.getId(), 0),
                    reportProperties.removalVotes()
                );
                return GymEquipmentDto.of(item, byId.get(item.getModelId()), own.get(item.getId()), item.isUnverified(now, reportProperties.unverifiedAfter()), shown, removal);
            })
            .toList();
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
