package app.gymprint.gym.service.manufacturer;

import app.gymprint.admin.service.AdminAuditService;
import app.gymprint.exercise.service.ExerciseLibraryService;
import app.gymprint.gym.repository.EquipmentCatalogStore;
import app.gymprint.gym.repository.EquipmentStore;
import app.gymprint.gym.repository.ManufacturerSourceStore;
import app.gymprint.gym.repository.ManufacturerSourceStore.ChangeRow;
import app.gymprint.gym.repository.ManufacturerSourceStore.Counts;
import app.gymprint.gym.repository.ManufacturerSourceStore.EndImpact;
import app.gymprint.gym.repository.ManufacturerSourceStore.ReviewRow;
import app.gymprint.gym.repository.ManufacturerSourceStore.RunRow;
import app.gymprint.gym.repository.ManufacturerSourceStore.SourceRow;
import app.gymprint.gym.service.EquipmentAdmin;
import app.gymprint.gym.service.GymEquipmentService;
import app.gymprint.gym.service.GymExecutability;
import app.gymprint.gym.service.GymService;
import app.gymprint.gym.service.catalog.EquipmentCatalogService;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.web.rest.errors.NotFoundException;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import jakarta.annotation.PreDestroy;
import java.math.BigDecimal;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeoutException;
import java.util.regex.Pattern;
import net.javacrumbs.shedlock.spring.annotation.SchedulerLock;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionTemplate;
import tools.jackson.databind.json.JsonMapper;

/**
 * Herstellerquellen und ihre Abfrage (#133, FA-HERST-02 bis FA-HERST-05, TNFA-13, docs/03 B4, ADR 0105).
 *
 * <ul>
 *   <li><b>Quelle:</b> Hersteller, Art ({@code file} oder {@code feed}), Lizenzhinweis (Pflicht, Verweis auf
 *       docs/hersteller/quellen.md), Quellenangabe, Spaltenzuordnung, Intervall. Zugangsdaten nur als Referenz.
 *   <li><b>Probelauf:</b> Hochladen (Datei) bzw. Abrufen (Feed) läuft zuerst als Probelauf mit Vorschau; der Abgleich
 *       wird zurückgerollt. Aktivieren geht nur nach einem Probelauf mit genau diesen Daten und, beim Feed, mit einem
 *       freigegebenen Ziel.
 *   <li><b>Abfrage:</b> {@link #scheduledRun()} (ShedLock, im Fenster 02:00 bis 05:00 Uhr) nimmt fällige Quellen; „Jetzt
 *       abfragen“ ({@link #runNow}) dieselbe Abfrage sofort. Jede Abfrage läuft in einem eigenen Thread mit niedriger
 *       Priorität, mit Zeitlimit und {@code statement_timeout}; unveränderte Daten (gleiche Prüfsumme) ändern nichts.
 *   <li><b>Fehlschläge:</b> nächster Versuch mit wachsendem Abstand (bei {@code Retry-After} nicht früher), nach drei in
 *       Folge pausiert die Quelle, meldet sich in der Administration und löst den Alarm aus docs/03 B6 aus.
 *   <li><b>Prüfliste:</b> unsichere Übungen und Dubletten von Mitgliederdatensätzen entscheiden Administratoren hier;
 *       unbekannte Gerätetypen in den Vorschlägen des Gerätekatalogs (#132).
 * </ul>
 *
 * Metriken: {@code gymprint.catalog.sources.paused}, {@code gymprint.catalog.review.oldest-age} (Sekunden) und der Zähler
 * {@code gymprint.catalog.sync.runs} mit {@code outcome}. Logs nur mit Zählungen und festen Gründen.
 */
@Service
public class ManufacturerSourceService {

    private static final Logger LOG = LoggerFactory.getLogger(ManufacturerSourceService.class);
    private static final JsonMapper JSON = JsonMapper.builder().build();
    static final String TARGET = "manufacturer-source";
    static final String TARGET_REVIEW = "catalog-review-item";
    static final int MAX_RUNS = 50;
    static final int MAX_REVIEWS = 500;
    static final int MAX_DETAIL = 1_000;
    static final int PREVIEW_ROWS = 3;
    /** Ab dieser Sicherheit gilt ein Vorschlag als „hoch“ und darf in die Sammelfreigabe (#134). */
    public static final BigDecimal HIGH_CONFIDENCE = new BigDecimal("0.90");
    static final Set<String> REVIEW_KINDS = Set.of("unknown-type", "uncertain-exercise", "manufacturer-duplicate");
    static final Pattern LICENSE_REF = Pattern.compile("^docs/hersteller/quellen\\.md#[a-z0-9-]{1,100}$");
    static final Pattern CREDENTIAL_REF = Pattern.compile("^GYMPRINT_[A-Z0-9_]{1,64}$");
    static final Set<String> KINDS = Set.of("file", "feed");

    private final ManufacturerSourceStore store;
    private final EquipmentCatalogStore catalog;
    private final EquipmentStore equipment;
    private final ManufacturerSync sync;
    private final FileManufacturerAdapter adapter;
    private final ManufacturerFeedClient feeds;
    private final EquipmentAdmin equipmentAdmin;
    private final EquipmentCatalogService catalogService;
    private final ExerciseLibraryService library;
    private final GymExecutability executability;
    private final SyncChangeRecorder changes;
    private final AdminAuditService audit;
    private final MeterRegistry meters;
    private final JdbcTemplate jdbc;
    private final TransactionTemplate tx;
    private final Clock clock;
    private final ZoneId zone;
    private final LocalTime windowStart;
    private final Duration timeout;
    private final int pauseAfter;
    private final Duration firstRetry;
    private final Duration maxRetry;
    private final ExecutorService runner;

    public ManufacturerSourceService(
        ManufacturerSourceStore store,
        EquipmentCatalogStore catalog,
        EquipmentStore equipment,
        ManufacturerSync sync,
        FileManufacturerAdapter adapter,
        ManufacturerFeedClient feeds,
        EquipmentAdmin equipmentAdmin,
        EquipmentCatalogService catalogService,
        ExerciseLibraryService library,
        GymExecutability executability,
        SyncChangeRecorder changes,
        AdminAuditService audit,
        MeterRegistry meters,
        JdbcTemplate jdbc,
        PlatformTransactionManager transactions,
        Clock clock,
        @Value("${gymprint.gym.manufacturer-sync.zone:Europe/Berlin}") String zone,
        @Value("${gymprint.gym.manufacturer-sync.window-start:02:00}") String windowStart,
        @Value("${gymprint.gym.manufacturer-sync.timeout:PT10M}") Duration timeout,
        @Value("${gymprint.gym.manufacturer-sync.pause-after-failures:3}") int pauseAfter,
        @Value("${gymprint.gym.manufacturer-sync.first-retry:PT1H}") Duration firstRetry,
        @Value("${gymprint.gym.manufacturer-sync.max-retry:PT24H}") Duration maxRetry
    ) {
        this.store = store;
        this.catalog = catalog;
        this.equipment = equipment;
        this.sync = sync;
        this.adapter = adapter;
        this.feeds = feeds;
        this.equipmentAdmin = equipmentAdmin;
        this.catalogService = catalogService;
        this.library = library;
        this.executability = executability;
        this.changes = changes;
        this.audit = audit;
        this.meters = meters;
        this.jdbc = jdbc;
        this.tx = new TransactionTemplate(transactions);
        this.clock = clock;
        this.zone = ZoneId.of(zone);
        this.windowStart = LocalTime.parse(windowStart);
        this.timeout = timeout;
        this.pauseAfter = pauseAfter;
        this.firstRetry = firstRetry;
        this.maxRetry = maxRetry;
        // Eigener Thread mit niedriger Priorität: die Abfrage darf den Betrieb nie stören (TNFA-13)
        this.runner = Executors.newSingleThreadExecutor(task -> {
            Thread thread = new Thread(task, "manufacturer-sync");
            thread.setPriority(Thread.MIN_PRIORITY);
            thread.setDaemon(true);
            return thread;
        });
        Gauge.builder("gymprint.catalog.sources.paused", store, ManufacturerSourceStore::countPaused).description("Pausierte Herstellerquellen").register(meters);
        Gauge.builder("gymprint.catalog.review.oldest-age", this, service -> service.store.oldestOpenReviewAgeSeconds(service.clock.instant()))
            .description("Alter des ältesten offenen Prüfpunkts im Gerätekatalog in Sekunden")
            .baseUnit("seconds")
            .register(meters);
    }

    @PreDestroy
    void shutdown() {
        runner.shutdownNow();
    }

    // --- DTOs ---

    /**
     * Quelle für die Administration. {@code state}: {@code inactive}, {@code active}, {@code paused} (aktiv, aber nach
     * Fehlschlägen oder von Hand angehalten) oder {@code ended}. {@code trialPassed}: die aktuellen Daten haben einen
     * Probelauf hinter sich; {@code targetAllowed}: Datei-Quellen immer, Feeds nur mit Ziel auf der Freigabeliste.
     */
    public record SourceDto(
        UUID id,
        long version,
        UUID manufacturerId,
        String manufacturerName,
        String kind,
        String address,
        String credentialRef,
        Integer intervalDays,
        String licenseRef,
        String attribution,
        Map<String, String> columnMapping,
        String state,
        Instant lastRunAt,
        String lastResult,
        Instant nextRunAt,
        int consecutiveFailures,
        Instant pausedAt,
        LocalDate pendingDataAsOf,
        Instant pendingUploadedAt,
        boolean trialPassed,
        boolean targetAllowed,
        long openReviews,
        boolean running,
        Instant endedAt
    ) {}

    /** Detail einer Abfrage: Modelle mit Vorher und Nachher, Prüfpunkte mit Zustand; Fehler stehen in {@code run.preview}. */
    public record RunDetailDto(RunDto run, List<ChangeDto> changes, boolean changesTruncated, List<RunReviewDto> reviews) {}

    public record ChangeDto(String kind, UUID modelId, String name, Map<String, Object> before, Map<String, Object> after, int equipment) {}

    public record RunReviewDto(UUID id, String kind, String status, String modelName, String detailText) {}

    /** Wirkung des Beendens als Zahl (Rückfrage mit Anzahl). */
    public record EndImpactDto(long models, long equipment) {}

    /** Ergebnis der Sammelfreigabe: freigegeben und übersprungen (Vorschlag fehlt, Sicherheit zu niedrig, schon erledigt). */
    public record BulkResultDto(int approved, int skipped) {}

    public record RunDto(
        UUID id,
        UUID sourceId,
        Instant startedAt,
        Instant finishedAt,
        LocalDate dataAsOf,
        String status,
        String trigger,
        boolean trial,
        int created,
        int updated,
        int discontinued,
        int review,
        int errors,
        String errorKind,
        Map<String, Object> preview
    ) {}

    public record ReviewDto(
        UUID id,
        String kind,
        Instant createdAt,
        UUID modelId,
        String modelName,
        String manufacturerText,
        String modelText,
        UUID suggestedModelId,
        String suggestedModelName,
        UUID suggestedExerciseId,
        String detailText,
        long gyms,
        UUID sourceId,
        String sourceName,
        UUID runId,
        String suggestedDeviceTypeId,
        BigDecimal confidence,
        String suggestionOrigin,
        String modelWeights,
        String suggestedWeights
    ) {}

    /** Angaben einer Quelle beim Anlegen und Ändern. */
    public record SourceInput(
        UUID manufacturerId,
        String kind,
        String address,
        String credentialRef,
        Integer intervalDays,
        String licenseRef,
        String attribution,
        Map<String, String> columnMapping
    ) {}

    // --- Lesen ---

    @Transactional(readOnly = true)
    public List<SourceDto> sources() {
        Map<UUID, Long> open = store.openReviewsBySource();
        return store.sources().stream().map(row -> dto(row, open.getOrDefault(row.id(), 0L))).toList();
    }

    /** Detail einer Abfrage (#134): neue, geänderte und eingestellte Modelle, Prüfpunkte, Fehler (in der Vorschau). */
    @Transactional(readOnly = true)
    public RunDetailDto run(UUID sourceId, UUID runId) {
        RunDto run = store.run(sourceId, runId).map(ManufacturerSourceService::dto).orElseThrow(NotFoundException::new);
        List<ChangeRow> rows = store.changes(runId, MAX_DETAIL + 1);
        List<ChangeDto> changes = rows
            .stream()
            .limit(MAX_DETAIL)
            .map(row -> new ChangeDto(row.kind(), row.modelId(), row.name(), values(row.before()), values(row.after()), row.equipment()))
            .toList();
        boolean truncated = rows.size() > MAX_DETAIL || run.created() + run.updated() + run.discontinued() > changes.size();
        List<RunReviewDto> reviews = store
            .runReviews(runId, MAX_DETAIL)
            .stream()
            .map(row -> new RunReviewDto(row.id(), row.kind(), row.status(), row.modelName(), row.detailText()))
            .toList();
        return new RunDetailDto(run, changes, truncated, reviews);
    }

    @Transactional(readOnly = true)
    public EndImpactDto endImpact(UUID id) {
        store.source(id).orElseThrow(NotFoundException::new);
        EndImpact impact = store.endImpact(id);
        return new EndImpactDto(impact.models(), impact.equipment());
    }

    /**
     * Beendet eine Quelle (Ende einer Vereinbarung, ADR 0103): Modelle eingestellt, Herstellerangaben gelöscht, die Werte
     * an den Gym-Geräten bleiben (FR-19). {@code expectedModels} ist die Zahl aus der Rückfrage; hat sie sich seitdem
     * geändert, gibt es 409 und eine neue Rückfrage.
     */
    @Transactional
    public SourceDto end(UUID adminId, UUID id, long expectedModels) {
        SourceRow source = store.lock(id).orElseThrow(NotFoundException::new);
        if ("ended".equals(source.state())) {
            throw SourceErrors.invalid();
        }
        if (store.running(id)) {
            throw SourceErrors.running();
        }
        if (store.endImpact(id).models() != expectedModels) {
            throw SourceErrors.conflict();
        }
        Instant now = clock.instant();
        List<UUID> models = store.end(id, now);
        List<UUID> gyms = new ArrayList<>();
        for (EquipmentStore.TouchedEquipment item : equipment.touch(models, now)) {
            changes.recordScoped(GymService.scope(item.gymId()), GymEquipmentService.ENTITY, item.id(), SyncChangeKind.UPDATED, item.version());
            gyms.add(item.gymId());
        }
        executability.markDue(gyms.stream().distinct().toList());
        catalog.bumpRevision();
        audit.record(adminId, "manufacturer-source.end", TARGET, id, "models=" + models.size());
        return dto(store.source(id).orElseThrow());
    }

    @Transactional(readOnly = true)
    public List<RunDto> runs(UUID sourceId) {
        store.source(sourceId).orElseThrow(NotFoundException::new);
        return store.runs(sourceId, MAX_RUNS).stream().map(ManufacturerSourceService::dto).toList();
    }

    @Transactional(readOnly = true)
    public long openItems() {
        return store.countPaused() + store.countOpenReviews();
    }

    @Transactional(readOnly = true)
    public long pausedSources() {
        return store.countPaused();
    }

    @Transactional(readOnly = true)
    public long openReviews() {
        return store.countOpenReviews();
    }

    // --- Pflege ---

    @Transactional
    public SourceDto create(UUID adminId, SourceInput input) {
        Valid valid = validate(input, null);
        catalog.manufacturer(input.manufacturerId()).filter(EquipmentCatalogStore.ManufacturerRow::active).orElseThrow(SourceErrors::invalid);
        UUID id = UUID.randomUUID();
        store.insertSource(
            id,
            input.manufacturerId(),
            valid.kind(),
            valid.address(),
            valid.credentialRef(),
            FileManufacturerAdapter.ID,
            valid.intervalDays(),
            valid.licenseRef(),
            valid.attribution(),
            valid.mapping(),
            clock.instant()
        );
        audit.record(adminId, "manufacturer-source.create", TARGET, id, "kind=" + valid.kind());
        return dto(store.source(id).orElseThrow());
    }

    /** Ändert die Angaben; neue Adresse oder Spaltenzuordnung verlangen einen neuen Probelauf. */
    @Transactional
    public SourceDto update(UUID adminId, UUID id, long version, SourceInput input) {
        SourceRow before = store.lock(id).orElseThrow(NotFoundException::new);
        Valid valid = validate(input, before.kind());
        boolean reset = !java.util.Objects.equals(before.address(), valid.address()) || !mapping(before.columnMapping()).equals(mapping(valid.mapping()));
        if (!store.updateSource(id, version, valid.address(), valid.credentialRef(), valid.intervalDays(), valid.licenseRef(), valid.attribution(), valid.mapping(), reset, clock.instant())) {
            throw SourceErrors.conflict();
        }
        if (!java.util.Objects.equals(before.attribution(), valid.attribution())) {
            catalog.bumpRevision();
        }
        audit.record(adminId, "manufacturer-source.change", TARGET, id, reset ? "trial=reset" : null);
        return dto(store.source(id).orElseThrow());
    }

    /**
     * Neue Datei einer Datei-Quelle mit ihrem Stand (Datum der Liste). Sie wird gespeichert und sofort im Probelauf
     * geprüft; übernommen wird sie vom nächsten regelmäßigen Lauf oder mit „Jetzt abfragen“.
     */
    public RunDto upload(UUID adminId, UUID id, byte[] content, LocalDate dataAsOf) {
        if (content != null && content.length > 0 && !FileManufacturerAdapter.looksLikeTable(content)) {
            throw SourceErrors.fileInvalid();
        }
        if (content == null || content.length == 0 || content.length > FileManufacturerAdapter.MAX_BYTES || dataAsOf == null) {
            throw SourceErrors.invalid();
        }
        LocalDate today = LocalDate.now(clock.withZone(zone));
        if (dataAsOf.isAfter(today) || dataAsOf.isBefore(today.minusYears(5))) {
            throw SourceErrors.invalid();
        }
        tx.executeWithoutResult(status -> {
            SourceRow source = store.lock(id).orElseThrow(NotFoundException::new);
            if (!"file".equals(source.kind()) || "ended".equals(source.state())) {
                throw SourceErrors.invalid();
            }
            store.setPending(id, content, sha256(content), dataAsOf, clock.instant());
            audit.record(adminId, "manufacturer-source.upload", TARGET, id, "bytes=" + content.length);
        });
        return trial(adminId, id);
    }

    /**
     * Probelauf mit den aktuellen Daten (Datei bzw. Feed): derselbe Abgleich, zurückgerollt; der Lauf bleibt mit Vorschau
     * stehen. Eine unlesbare Datei ergibt einen fehlgeschlagenen Probelauf mit Grund (kein Fehlschlag der Quelle).
     */
    public RunDto trial(UUID adminId, UUID id) {
        SourceRow source = store.source(id).orElseThrow(NotFoundException::new);
        Instant now = clock.instant();
        byte[] content;
        LocalDate asOf;
        try {
            content = content(source);
            asOf = asOf(source);
        } catch (ManufacturerFeedClient.FeedException e) {
            return finishFailedTrial(source, now, e.reason(), null, null);
        }
        if (content == null) {
            throw SourceErrors.nothingToCheck();
        }
        String sha = sha256(content);
        Map<String, Object> columns = columns(content, source);
        ManufacturerAdapter.Result input;
        try {
            input = adapter.read(content, mapping(source.columnMapping()));
        } catch (ManufacturerFileException e) {
            return finishFailedTrial(source, now, e.reason(), sha, columns);
        }
        ManufacturerSync.Outcome outcome = tx.execute(status -> {
            store.lock(id);
            ManufacturerSync.Outcome result = sync.apply(source, input, asOf, true, now);
            status.setRollbackOnly();
            return result;
        });
        UUID runId = UUID.randomUUID();
        tx.executeWithoutResult(status -> {
            store.insertRun(runId, id, now, "upload", true);
            Map<String, Object> preview = new LinkedHashMap<>(outcome.preview());
            if (columns != null) {
                preview.putAll(columns);
            }
            store.finishRun(runId, outcome.status(), outcome.counts(), asOf, sha, null, JSON.writeValueAsString(preview), clock.instant());
            store.insertChanges(runId, outcome.changes());
            store.markTrial(id, sha);
            audit.record(adminId, "manufacturer-source.trial", TARGET, id, counts(outcome.counts()));
        });
        meters.counter("gymprint.catalog.sync.runs", "outcome", "trial").increment();
        return dto(store.runs(id, 1).getFirst());
    }

    /** Vorschau der Spaltenzuordnung (erste Zeilen), auch wenn die Datei später scheitert; unlesbar = ohne Vorschau. */
    private Map<String, Object> columns(byte[] content, SourceRow source) {
        try {
            FileManufacturerAdapter.Columns columns = adapter.columns(content, mapping(source.columnMapping()), PREVIEW_ROWS);
            Map<String, Object> preview = new LinkedHashMap<>();
            preview.put("columns", columns.columns());
            preview.put("unmapped", columns.unmapped());
            return preview;
        } catch (ManufacturerFileException e) {
            return null;
        }
    }

    private RunDto finishFailedTrial(SourceRow source, Instant now, String reason, String sha, Map<String, Object> columns) {
        UUID runId = UUID.randomUUID();
        tx.executeWithoutResult(status -> {
            store.insertRun(runId, source.id(), now, "upload", true);
            store.finishRun(runId, "failed", new Counts(0, 0, 0, 0, 0), null, sha, reason, columns == null ? null : JSON.writeValueAsString(columns), clock.instant());
        });
        meters.counter("gymprint.catalog.sync.runs", "outcome", "trial-failed").increment();
        return dto(store.runs(source.id(), 1).getFirst());
    }

    /** Aktiviert nach bestandenem Probelauf; Feeds nur mit freigegebenem Ziel („Ziel nicht freigegeben“). */
    @Transactional
    public SourceDto activate(UUID adminId, UUID id) {
        SourceRow source = store.lock(id).orElseThrow(NotFoundException::new);
        if ("ended".equals(source.state())) {
            throw SourceErrors.invalid();
        }
        if (source.licenseRef() == null || !LICENSE_REF.matcher(source.licenseRef()).matches()) {
            throw SourceErrors.invalid();
        }
        if ("feed".equals(source.kind()) && !feeds.allowed(source.address())) {
            throw SourceErrors.targetNotAllowed();
        }
        if (!trialPassed(source)) {
            throw SourceErrors.trialMissing();
        }
        store.changeState(id, "active", null, clock.instant());
        catalog.bumpRevision();
        audit.record(adminId, "manufacturer-source.activate", TARGET, id, null);
        return dto(store.source(id).orElseThrow());
    }

    /** Hält eine aktive Quelle an (von Hand). */
    @Transactional
    public SourceDto pause(UUID adminId, UUID id) {
        SourceRow source = store.lock(id).orElseThrow(NotFoundException::new);
        if (!"active".equals(source.state())) {
            throw SourceErrors.invalid();
        }
        if (source.pausedAt() == null) {
            store.pause(id, clock.instant());
        }
        audit.record(adminId, "manufacturer-source.pause", TARGET, id, null);
        return dto(store.source(id).orElseThrow());
    }

    /** Nimmt eine pausierte Quelle wieder auf; der nächste Lauf im Fenster nimmt sie mit. */
    @Transactional
    public SourceDto resume(UUID adminId, UUID id) {
        SourceRow source = store.lock(id).orElseThrow(NotFoundException::new);
        if (!"active".equals(source.state())) {
            throw SourceErrors.invalid();
        }
        store.resume(id, null, clock.instant());
        audit.record(adminId, "manufacturer-source.resume", TARGET, id, null);
        return dto(store.source(id).orElseThrow());
    }

    /** „Jetzt abfragen“: eine aktive Quelle sofort abfragen, auch pausiert (danach läuft sie wieder, wenn es klappt). */
    public RunDto runNow(UUID adminId, UUID id) {
        SourceRow source = store.source(id).orElseThrow(NotFoundException::new);
        if (!"active".equals(source.state())) {
            throw SourceErrors.invalid();
        }
        if (store.running(id)) {
            throw SourceErrors.running();
        }
        tx.executeWithoutResult(status -> audit.record(adminId, "manufacturer-source.run", TARGET, id, null));
        UUID runId = execute(id, "manual");
        return dto(store.runs(id, MAX_RUNS).stream().filter(run -> run.id().equals(runId)).findFirst().orElse(store.runs(id, 1).getFirst()));
    }

    // --- Regelmäßige Abfrage ---

    @Scheduled(cron = "${gymprint.gym.manufacturer-sync.cron}", zone = "${gymprint.gym.manufacturer-sync.zone:Europe/Berlin}")
    @SchedulerLock(name = "manufacturer-sync", lockAtMostFor = "PT2H")
    void scheduledJob() {
        scheduledRun();
    }

    /** Fragt alle fälligen Quellen nacheinander ab; liefert die Zahl der Läufe. */
    public int scheduledRun() {
        int runs = 0;
        for (UUID id : store.dueSources(clock.instant(), 20)) {
            execute(id, "schedule");
            runs++;
        }
        return runs;
    }

    /** Eine Abfrage im eigenen Thread mit Zeitlimit; liefert die ID des Laufs. */
    UUID execute(UUID id, String trigger) {
        Future<UUID> future = runner.submit(() -> runOnce(id, trigger));
        try {
            return future.get(timeout.toMillis() + 5_000, java.util.concurrent.TimeUnit.MILLISECONDS);
        } catch (TimeoutException e) {
            future.cancel(true);
            return fail(id, trigger, "timeout", null, null);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            future.cancel(true);
            return fail(id, trigger, "timeout", null, null);
        } catch (ExecutionException e) {
            // Unerwarteter Fehler: nur die Art, kein Inhalt (TNFA-05)
            LOG.warn("Manufacturer source run failed: {}", e.getCause() == null ? "unknown" : e.getCause().getClass().getSimpleName());
            return fail(id, trigger, "internal", null, null);
        }
    }

    private UUID runOnce(UUID id, String trigger) {
        SourceRow source = store.source(id).orElseThrow(NotFoundException::new);
        Instant now = clock.instant();
        byte[] content;
        try {
            content = content(source);
        } catch (ManufacturerFeedClient.FeedException e) {
            return fail(id, trigger, e.reason(), e.retryAfter().orElse(null), null);
        }
        if (content == null) {
            return unchanged(source, trigger, now, null);
        }
        String sha = sha256(content);
        if (sha.equals(source.checksum())) {
            return unchanged(source, trigger, now, sha);
        }
        ManufacturerAdapter.Result input;
        try {
            input = adapter.read(content, mapping(source.columnMapping()));
        } catch (ManufacturerFileException e) {
            return fail(id, trigger, e.reason(), null, sha);
        }
        LocalDate asOf = asOf(source);
        UUID runId = UUID.randomUUID();
        ManufacturerSync.Outcome outcome = tx.execute(status -> {
            SourceRow locked = store.lock(id).orElseThrow(NotFoundException::new);
            jdbc.execute("set local statement_timeout = " + Math.max(1_000, timeout.toMillis()));
            store.insertRun(runId, id, now, trigger, false);
            ManufacturerSync.Outcome result = sync.apply(locked, input, asOf, false, now, runId);
            store.finishRun(runId, result.status(), result.counts(), asOf, sha, null, result.previewJson(), clock.instant());
            store.insertChanges(runId, result.changes());
            store.recordSuccess(id, result.status(), sha, nextRun(now, locked.intervalDays()), clock.instant());
            if (locked.pausedAt() != null) {
                store.resume(id, nextRun(now, locked.intervalDays()), clock.instant());
            }
            return result;
        });
        meters.counter("gymprint.catalog.sync.runs", "outcome", outcome.status()).increment();
        // Nur Zählungen (TNFA-05)
        LOG.info(
            "Manufacturer source run: {} created, {} updated, {} discontinued, {} to review, {} errors",
            outcome.counts().created(),
            outcome.counts().updated(),
            outcome.counts().discontinued(),
            outcome.counts().review(),
            outcome.counts().errors()
        );
        return runId;
    }

    private UUID unchanged(SourceRow source, String trigger, Instant now, String sha) {
        UUID runId = UUID.randomUUID();
        tx.executeWithoutResult(status -> {
            store.insertRun(runId, source.id(), now, trigger, false);
            store.finishRun(runId, "unchanged", new Counts(0, 0, 0, 0, 0), null, sha, null, null, clock.instant());
            store.recordSuccess(source.id(), "success", sha, nextRun(now, source.intervalDays()), clock.instant());
            if (source.pausedAt() != null) {
                store.resume(source.id(), nextRun(now, source.intervalDays()), clock.instant());
            }
        });
        meters.counter("gymprint.catalog.sync.runs", "outcome", "unchanged").increment();
        return runId;
    }

    /** Fehlschlag: Lauf mit Grund, Zähler hoch, wachsender Abstand, nach {@code pauseAfter} Fehlschlägen Pause. */
    private UUID fail(UUID id, String trigger, String reason, Duration retryAfter, String sha) {
        UUID runId = UUID.randomUUID();
        Instant now = clock.instant();
        tx.executeWithoutResult(status -> {
            SourceRow source = store.lock(id).orElseThrow(NotFoundException::new);
            int failures = source.consecutiveFailures() + 1;
            Duration wait = firstRetry.multipliedBy(1L << Math.min(failures - 1, 10));
            if (wait.compareTo(maxRetry) > 0) {
                wait = maxRetry;
            }
            if (retryAfter != null && retryAfter.compareTo(wait) > 0) {
                wait = retryAfter;
            }
            store.insertRun(runId, id, now, trigger, false);
            store.finishRun(runId, "failed", new Counts(0, 0, 0, 0, 0), null, sha, reason, null, now);
            store.recordFailure(id, failures, failures >= pauseAfter, now.plus(wait), now);
        });
        meters.counter("gymprint.catalog.sync.runs", "outcome", "failed").increment();
        LOG.warn("Manufacturer source run failed: {}", reason);
        return runId;
    }

    /** Nächster regulärer Termin: Beginn des Fensters, {@code intervalDays} Tage nach heute (Zeitzone des Fensters). */
    Instant nextRun(Instant now, Integer intervalDays) {
        int days = intervalDays == null ? 7 : intervalDays;
        return now.atZone(zone).toLocalDate().plusDays(days).atTime(windowStart).atZone(zone).toInstant();
    }

    // --- Prüfliste ---

    @Transactional(readOnly = true)
    public List<ReviewDto> reviews() {
        return reviews(null, null, null);
    }

    /** Offene Prüfpunkte der Herstellerabfrage, gefiltert nach Quelle, Abfrage und Art (#134). */
    @Transactional(readOnly = true)
    public List<ReviewDto> reviews(UUID sourceId, UUID runId, String kind) {
        if (kind != null && !REVIEW_KINDS.contains(kind)) {
            throw SourceErrors.invalid();
        }
        return store.openReviews(sourceId, runId, kind, MAX_REVIEWS).stream().map(ManufacturerSourceService::dto).toList();
    }

    /**
     * Sammelfreigabe (#134): gibt die genannten Prüfpunkte frei, deren Vorschlag mindestens {@link #HIGH_CONFIDENCE}
     * sicher ist; alle anderen bleiben offen und zählen als übersprungen. Jede Freigabe wirkt wie eine einzelne.
     */
    @Transactional
    public BulkResultDto approveAll(UUID adminId, List<UUID> ids) {
        if (ids == null || ids.isEmpty() || ids.size() > MAX_REVIEWS) {
            throw SourceErrors.invalid();
        }
        int approved = 0;
        int skipped = 0;
        for (UUID id : ids.stream().distinct().toList()) {
            ManufacturerSourceStore.ReviewRow row = store.lockOpenReview(id).orElse(null);
            if (row == null || !highConfidence(row)) {
                skipped++;
                continue;
            }
            approve(adminId, row, null, null);
            approved++;
        }
        audit.record(adminId, "catalog-review.approveAll", TARGET_REVIEW, null, "approved=" + approved + ";skipped=" + skipped);
        return new BulkResultDto(approved, skipped);
    }

    static boolean highConfidence(ManufacturerSourceStore.ReviewRow row) {
        boolean suggestion = switch (row.kind()) {
            case "unknown-type" -> row.suggestedDeviceTypeId() != null;
            case "uncertain-exercise" -> row.suggestedExerciseId() != null;
            default -> row.suggestedModelId() != null;
        };
        return suggestion && row.confidence() != null && row.confidence().compareTo(HIGH_CONFIDENCE) >= 0;
    }

    /**
     * Gibt einen Prüfpunkt frei. Unsichere Übung: {@code exerciseId} (sonst die vorgeschlagene) kommt zum Datensatz,
     * alle Gyms mit dem Gerät rechnen neu. Dublette: der Mitgliederdatensatz wird in das Herstellermodell
     * zusammengeführt; die Gym-Geräte hängen um, ihre abweichenden Werte bleiben (FR-19).
     */
    @Transactional
    public void approveReview(UUID adminId, UUID id, UUID exerciseId) {
        approveReview(adminId, id, exerciseId, null);
    }

    /** Wie oben; bei „unbekannter Gerätetyp“ gilt {@code deviceTypeId} (sonst der vorgeschlagene). */
    @Transactional
    public void approveReview(UUID adminId, UUID id, UUID exerciseId, String deviceTypeId) {
        approve(adminId, store.lockOpenReview(id).orElseThrow(NotFoundException::new), exerciseId, deviceTypeId);
    }

    private void approve(UUID adminId, ReviewRow row, UUID exerciseId, String deviceTypeId) {
        UUID id = row.id();
        Instant now = clock.instant();
        if ("unknown-type".equals(row.kind())) {
            // Typ zuweisen und Modell freigeben wie unter „Gerätetypen“ (#132); protokolliert dort
            catalogService.approveSuggestion(adminId, id, deviceTypeId, null);
            return;
        }
        if ("uncertain-exercise".equals(row.kind())) {
            UUID exercise = exerciseId != null ? exerciseId : row.suggestedExerciseId();
            if (exercise == null || library.listedFacts(Set.of(exercise), false).isEmpty()) {
                throw SourceErrors.invalid();
            }
            store.closeReview(id, "approved", now);
            if (store.addExercise(row.modelId(), exercise, now)) {
                store.touchModel(row.modelId(), now);
                List<UUID> gyms = new ArrayList<>();
                for (EquipmentStore.TouchedEquipment item : equipment.touch(List.of(row.modelId()), now)) {
                    changes.recordScoped(GymService.scope(item.gymId()), GymEquipmentService.ENTITY, item.id(), SyncChangeKind.UPDATED, item.version());
                    gyms.add(item.gymId());
                }
                executability.markDue(gyms.stream().distinct().toList());
            }
            audit.record(adminId, "catalog-review.approveExercise", TARGET_REVIEW, id, "exercise=" + exercise);
        } else {
            if (row.suggestedModelId() == null) {
                throw SourceErrors.invalid();
            }
            store.closeReview(id, "approved", now);
            long version = equipmentAdmin.get(row.modelId()).version();
            equipmentAdmin.merge(adminId, row.modelId(), version, row.suggestedModelId());
            audit.record(adminId, "catalog-review.approveDuplicate", TARGET_REVIEW, id, null);
        }
    }

    @Transactional
    public void dismissReview(UUID adminId, UUID id) {
        store.lockOpenReview(id).orElseThrow(NotFoundException::new);
        store.closeReview(id, "dismissed", clock.instant());
        audit.record(adminId, "catalog-review.dismiss", TARGET_REVIEW, id, null);
    }

    // --- Hilfen ---

    private byte[] content(SourceRow source) {
        if ("feed".equals(source.kind())) {
            return feeds.fetch(source.address(), source.credentialRef(), timeout.compareTo(Duration.ofMinutes(2)) > 0 ? Duration.ofMinutes(2) : timeout);
        }
        return store.pendingContent(source.id()).orElse(null);
    }

    private LocalDate asOf(SourceRow source) {
        return "file".equals(source.kind()) && source.pendingDataAsOf() != null ? source.pendingDataAsOf() : LocalDate.now(clock.withZone(zone));
    }

    private boolean trialPassed(SourceRow source) {
        if (source.trialSha256() == null) {
            return false;
        }
        return !"file".equals(source.kind()) || source.trialSha256().equals(source.pendingSha256());
    }

    private record Valid(String kind, String address, String credentialRef, int intervalDays, String licenseRef, String attribution, String mapping) {}

    private Valid validate(SourceInput input, String existingKind) {
        if (input == null || input.manufacturerId() == null && existingKind == null) {
            throw SourceErrors.invalid();
        }
        String kind = existingKind != null ? existingKind : input.kind();
        if (kind == null || !KINDS.contains(kind)) {
            throw SourceErrors.invalid();
        }
        String address = blank(input.address());
        if ("feed".equals(kind) && (address == null || address.length() > 500 || !address.startsWith("https://"))) {
            throw SourceErrors.invalid();
        }
        if ("file".equals(kind)) {
            address = null;
        }
        String credential = blank(input.credentialRef());
        if (credential != null && !CREDENTIAL_REF.matcher(credential).matches()) {
            throw SourceErrors.invalid();
        }
        int interval = input.intervalDays() == null ? 7 : input.intervalDays();
        if (interval < 1 || interval > 365) {
            throw SourceErrors.invalid();
        }
        String license = blank(input.licenseRef());
        if (license == null || !LICENSE_REF.matcher(license).matches()) {
            throw SourceErrors.invalid();
        }
        String attribution = blank(input.attribution());
        if (attribution != null && (attribution.length() > 500 || attribution.contains("<") || attribution.contains(">"))) {
            throw SourceErrors.invalid();
        }
        Map<String, String> mapping = new LinkedHashMap<>();
        if (input.columnMapping() != null) {
            for (Map.Entry<String, String> entry : input.columnMapping().entrySet()) {
                String value = blank(entry.getValue());
                if (!FileManufacturerAdapter.COLUMNS.contains(entry.getKey()) || (value != null && (value.length() > 100 || value.contains("<") || value.contains(">")))) {
                    throw SourceErrors.invalid();
                }
                if (value != null) {
                    mapping.put(entry.getKey(), value);
                }
            }
        }
        return new Valid(kind, address, credential, interval, license, attribution, JSON.writeValueAsString(mapping));
    }

    private SourceDto dto(SourceRow row) {
        return dto(row, store.openReviewsBySource().getOrDefault(row.id(), 0L));
    }

    private SourceDto dto(SourceRow row, long openReviews) {
        String state = "active".equals(row.state()) && row.pausedAt() != null ? "paused" : row.state();
        return new SourceDto(
            row.id(),
            row.version(),
            row.manufacturerId(),
            row.manufacturerName(),
            row.kind(),
            row.address(),
            row.credentialRef(),
            row.intervalDays(),
            row.licenseRef(),
            row.attribution(),
            mapping(row.columnMapping()),
            state,
            row.lastRunAt(),
            row.lastResult(),
            row.nextRunAt(),
            row.consecutiveFailures(),
            row.pausedAt(),
            row.pendingDataAsOf(),
            row.pendingUploadedAt(),
            trialPassed(row),
            !"feed".equals(row.kind()) || feeds.allowed(row.address()),
            openReviews,
            store.running(row.id()),
            row.endedAt()
        );
    }

    @SuppressWarnings("unchecked")
    private static RunDto dto(RunRow row) {
        return new RunDto(
            row.id(),
            row.sourceId(),
            row.startedAt(),
            row.finishedAt(),
            row.dataAsOf(),
            row.status(),
            row.trigger(),
            row.trial(),
            row.created(),
            row.updated(),
            row.discontinued(),
            row.review(),
            row.errors(),
            row.errorKind(),
            row.preview() == null ? null : JSON.readValue(row.preview(), Map.class)
        );
    }

    private static ReviewDto dto(ReviewRow row) {
        return new ReviewDto(
            row.id(),
            row.kind(),
            row.createdAt(),
            row.modelId(),
            row.modelName(),
            row.manufacturerText(),
            row.modelText(),
            row.suggestedModelId(),
            row.suggestedModelName(),
            row.suggestedExerciseId(),
            row.detailText(),
            row.gyms(),
            row.sourceId(),
            row.sourceName(),
            row.runId(),
            row.suggestedDeviceTypeId(),
            row.confidence(),
            row.suggestionOrigin(),
            row.modelWeights(),
            row.suggestedWeights()
        );
    }

    @SuppressWarnings("unchecked")
    private static Map<String, Object> values(String json) {
        return json == null || json.isBlank() ? null : JSON.readValue(json, Map.class);
    }

    @SuppressWarnings("unchecked")
    static Map<String, String> mapping(String json) {
        return json == null || json.isBlank() ? Map.of() : JSON.readValue(json, Map.class);
    }

    private static String counts(Counts counts) {
        return "created=" + counts.created() + ";updated=" + counts.updated() + ";discontinued=" + counts.discontinued() + ";review=" + counts.review() + ";errors=" + counts.errors();
    }

    static String sha256(byte[] content) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(content));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    private static String blank(String value) {
        return value == null || value.isBlank() ? null : value.strip();
    }
}
