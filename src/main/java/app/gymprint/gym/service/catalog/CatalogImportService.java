package app.gymprint.gym.service.catalog;

import app.gymprint.admin.service.AdminAuditService;
import app.gymprint.gym.repository.EquipmentCatalogStore;
import app.gymprint.gym.repository.EquipmentCatalogStore.ImportRow;
import app.gymprint.gym.service.catalog.EquipmentCatalogFiles.Parsed;
import app.gymprint.gym.service.catalog.EquipmentCatalogFiles.ParsedAssignments;
import app.gymprint.gym.service.catalog.EquipmentCatalogFiles.ParsedManufacturers;
import app.gymprint.gym.service.catalog.EquipmentCatalogFiles.ParsedTemplates;
import app.gymprint.gym.service.catalog.EquipmentCatalogFiles.ParsedTypes;
import app.gymprint.gym.service.catalog.EquipmentCatalogImporter.Details;
import app.gymprint.gym.service.catalog.EquipmentCatalogImporter.Result;
import app.gymprint.web.rest.errors.NotFoundException;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Clock;
import java.time.Instant;
import java.util.HexFormat;
import java.util.List;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.jdbc.core.ConnectionCallback;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionTemplate;
import tools.jackson.core.JacksonException;
import tools.jackson.databind.json.JsonMapper;

/**
 * Import neuer Fassungen der Katalogdateien über die Administration (#132, ADR 0104), wie der Import der Übungsdatei
 * (#57, ADR 0032): hochladen, prüfen ({@link EquipmentCatalogFiles}), Vorschau als zurückgerollter Probelauf mit
 * Zählungen, Beispielen und Wirkung (Gyms und Sportler), ausführen nach Bestätigung, Protokoll. Weichen die Zahlen
 * beim Ausführen von der Vorschau ab, bleibt alles beim Alten (409). Die Art der Datei (Gerätetypen, Zuordnung,
 * Hersteller) ergibt sich aus ihrem Inhalt.
 */
@Service
public class CatalogImportService {

    private static final Logger LOG = LoggerFactory.getLogger(CatalogImportService.class);
    private static final JsonMapper JSON = JsonMapper.builder().build();
    public static final int MAX_BYTES = 5 * 1024 * 1024;
    static final int SAMPLE = 50;
    static final String TARGET = "equipment-catalog-import";

    private final EquipmentCatalogStore store;
    private final JdbcTemplate jdbc;
    private final TransactionTemplate dryRun;
    private final AdminAuditService audit;
    private final Clock clock;

    public CatalogImportService(EquipmentCatalogStore store, JdbcTemplate jdbc, PlatformTransactionManager transactions, AdminAuditService audit, Clock clock) {
        this.store = store;
        this.jdbc = jdbc;
        this.dryRun = new TransactionTemplate(transactions);
        this.dryRun.setPropagationBehavior(TransactionDefinition.PROPAGATION_REQUIRES_NEW);
        this.audit = audit;
        this.clock = clock;
    }

    /** Vorschau: Zählungen, Wirkung und höchstens {@link #SAMPLE} Beispiele je Art. */
    public record PreviewDto(Result counts, long gyms, long athletes, List<String> created, List<String> updated, List<String> removed) {}

    public record ImportDto(UUID id, String kind, String status, String dataVersion, String currentVersion, Instant previewedAt, Instant executedAt, PreviewDto preview, Result result) {}

    @Transactional
    public ImportDto preview(UUID adminId, byte[] content) {
        if (content == null || content.length == 0 || content.length > MAX_BYTES) {
            throw CatalogErrors.importInvalid();
        }
        Parsed parsed = parse(content);
        PreviewDto preview = dryRun.execute(status -> {
            status.setRollbackOnly();
            Details details = run(parsed);
            List<UUID> ids = store.gymsWithAvailableTypes(details.affectedTypes());
            return new PreviewDto(
                details.result(),
                ids.size(),
                store.athletesOf(ids),
                details.created().stream().limit(SAMPLE).toList(),
                details.updated().stream().limit(SAMPLE).toList(),
                details.removed().stream().limit(SAMPLE).toList()
            );
        });
        UUID id = UUID.randomUUID();
        store.insertImport(id, parsed.kind().wire(), parsed.version(), sha256(content), content, JSON.writeValueAsString(preview), clock.instant());
        audit.record(adminId, "equipment-catalog.importPreview", TARGET, id, "kind=" + parsed.kind().wire() + ";dataVersion=" + parsed.version() + ";gyms=" + preview.gyms());
        return dto(store.findImport(id).orElseThrow());
    }

    @Transactional
    public ImportDto execute(UUID adminId, UUID id) {
        store.lock();
        byte[] content = store.lockPreviewContent(id).orElse(null);
        ImportRow row = store.findImport(id).orElseThrow(NotFoundException::new);
        if (content == null) {
            throw CatalogErrors.importOutdated();
        }
        Parsed parsed = parse(content);
        Result result = run(parsed).result();
        PreviewDto preview = JSON.readValue(row.preview(), PreviewDto.class);
        if (!result.equals(preview.counts())) {
            throw CatalogErrors.importOutdated();
        }
        store.markExecuted(id, JSON.writeValueAsString(result), clock.instant());
        audit.record(adminId, "equipment-catalog.import", TARGET, id, "kind=" + parsed.kind().wire() + ";dataVersion=" + parsed.version() + ";" + result);
        // Nur Zählungen (TNFA-05)
        LOG.info("Equipment catalog {} {} imported by administration: {}", parsed.kind().wire(), parsed.version(), result);
        return dto(store.findImport(id).orElseThrow());
    }

    @Transactional
    public ImportDto discard(UUID adminId, UUID id) {
        ImportRow row = store.findImport(id).orElseThrow(NotFoundException::new);
        if (store.discardImport(id)) {
            audit.record(adminId, "equipment-catalog.importDiscard", TARGET, id, "kind=" + row.kind());
        }
        return dto(store.findImport(id).orElseThrow());
    }

    @Transactional(readOnly = true)
    public List<ImportDto> recent() {
        return store.recentImports(20).stream().map(this::dto).toList();
    }

    private Details run(Parsed parsed) {
        Instant now = clock.instant();
        return jdbc.execute((ConnectionCallback<Details>) connection -> {
            EquipmentCatalogImporter importer = new EquipmentCatalogImporter(connection);
            return switch (parsed) {
                case ParsedTypes types -> withTypeModels(importer, importer.importDeviceTypes(types.file(), now), now);
                case ParsedAssignments assignments -> withTypeModels(importer, importer.importAssignments(assignments.file(), now), now);
                case ParsedTemplates templates -> importer.importTemplates(templates.file(), now);
                case ParsedManufacturers manufacturers -> importer.importManufacturers(manufacturers.file(), now);
            };
        });
    }

    /** Typmodelle folgen Typen und Zuordnung (#135); im Probelauf mit zurückgerollt. */
    private static Details withTypeModels(EquipmentCatalogImporter importer, Details details, Instant now) {
        importer.syncTypeModels(now);
        return details;
    }

    private static Parsed parse(byte[] content) {
        try {
            return EquipmentCatalogFiles.read(new ByteArrayInputStream(content));
        } catch (IOException | IllegalArgumentException | JacksonException e) {
            // Grund nur als Art, nie mit Inhalten der Datei
            LOG.info("Rejected equipment catalog upload: {}", e.getClass().getSimpleName());
            throw CatalogErrors.importInvalid();
        }
    }

    private ImportDto dto(ImportRow row) {
        EquipmentCatalogStore.State state = store.state();
        String current = switch (row.kind()) {
            case "device-types" -> state.deviceTypesVersion();
            case "assignments" -> state.assignmentsVersion();
            case "templates" -> state.templatesVersion();
            default -> state.manufacturersVersion();
        };
        return new ImportDto(
            row.id(),
            row.kind(),
            row.status(),
            row.dataVersion(),
            current,
            row.previewedAt(),
            row.executedAt(),
            JSON.readValue(row.preview(), PreviewDto.class),
            row.result() == null ? null : JSON.readValue(row.result(), Result.class)
        );
    }

    private static String sha256(byte[] content) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(content));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }
}
