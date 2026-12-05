package app.gymprint.exercise.service;

import app.gymprint.admin.service.AdminAuditService;
import app.gymprint.exercise.repository.ExerciseImportStore;
import app.gymprint.exercise.repository.ExerciseImportStore.Counts;
import app.gymprint.exercise.repository.ExerciseImportStore.Entry;
import app.gymprint.exercise.service.importer.ExerciseLibraryFile;
import app.gymprint.exercise.service.importer.ExerciseLibraryImporter;
import app.gymprint.exercise.service.importer.ExerciseLibraryImporter.Details;
import app.gymprint.web.rest.errors.NotFoundException;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Instant;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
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

/**
 * Import einer neuen Fassung der Übungsdatei über die Administration (#57, ADR 0032): hochladen, gegen den Aufbau
 * prüfen ({@link ExerciseLibraryFile}, Schema {@code docs/formate/uebungen-grundbestand.schema.json}), Vorschau,
 * ausführen nach Bestätigung, Protokoll.
 *
 * <p>Die Vorschau ist derselbe Abgleich ({@link ExerciseLibraryImporter}) in einer Transaktion, die zurückgerollt wird;
 * ihre Zahlen sind also genau die des Imports. Beim Ausführen sperrt der Dienst die Bibliothek und gleicht erneut ab;
 * weichen die Zahlen von der Vorschau ab (jemand hat seither etwas geändert), rollt er zurück und meldet 409
 * {@code error.exercise.importOutdated}. Die Datei liegt nur bis zur Ausführung oder zum Verwerfen in der Datenbank.
 */
@Service
public class ExerciseImportService {

    private static final Logger LOG = LoggerFactory.getLogger(ExerciseImportService.class);

    /** Größte Datei; der Grundbestand hat etwa 1,6 MB. */
    public static final int MAX_BYTES = 10 * 1024 * 1024;

    /** Höchstens so viele Übungen je Art in der Vorschau; die Zahlen nennen immer alle. */
    static final int PREVIEW_SAMPLE = 50;

    static final String TARGET = "exercise_import";

    private final ExerciseImportStore imports;
    private final JdbcTemplate jdbc;
    private final TransactionTemplate dryRun;
    private final AdminAuditService audit;

    public ExerciseImportService(ExerciseImportStore imports, JdbcTemplate jdbc, PlatformTransactionManager transactions, AdminAuditService audit) {
        this.imports = imports;
        this.jdbc = jdbc;
        this.dryRun = new TransactionTemplate(transactions);
        this.dryRun.setPropagationBehavior(TransactionDefinition.PROPAGATION_REQUIRES_NEW);
        this.audit = audit;
    }

    /** Übung in der Vorschau. */
    public record PreviewExercise(String slug, String nameDe, String nameEn) {}

    /**
     * Beispiele je Art, höchstens {@link #PREVIEW_SAMPLE}; {@code descriptions} mit geänderter Beschreibung,
     * {@code conflicts} mit Texten, die die Administration entschieden hat und die der Import deshalb lässt (#104).
     */
    public record PreviewSamples(
        List<PreviewExercise> created,
        List<PreviewExercise> updated,
        List<PreviewExercise> deactivated,
        List<PreviewExercise> kept,
        List<PreviewExercise> descriptions,
        List<PreviewExercise> conflicts
    ) {}

    /**
     * Import im Protokoll bzw. als Vorschau. {@code olderThanCurrent}: Die Fassung ist älter als die der Bibliothek.
     * {@code samples} nur direkt nach dem Hochladen.
     */
    public record ImportDto(
        UUID id,
        String status,
        String dataVersion,
        String currentDataVersion,
        boolean olderThanCurrent,
        Instant previewedAt,
        UUID previewedBy,
        Instant executedAt,
        UUID executedBy,
        Counts preview,
        Counts result,
        PreviewSamples samples
    ) {}

    /** Prüft die Datei und legt eine Vorschau an; geschrieben wird an der Bibliothek nichts. */
    @Transactional
    public ImportDto preview(UUID actorId, byte[] content) {
        if (content == null || content.length == 0 || content.length > MAX_BYTES) {
            throw ExerciseErrors.importInvalid();
        }
        ExerciseLibraryFile file = parse(content);
        Details details = dryRun(file);
        UUID id = UUID.randomUUID();
        Counts counts = counts(details.result());
        imports.insert(id, file.version(), sha256(content), content, actorId, counts);
        audit.record(actorId, "exercise.importPreview", TARGET, id, "dataVersion=" + file.version() + ";" + describe(counts));
        PreviewSamples samples = samples(file, details);
        return dto(imports.find(id).orElseThrow(), samples);
    }

    /** Führt eine offene Vorschau aus; die Zahlen stimmen mit der Vorschau überein oder es bleibt alles beim Alten. */
    @Transactional
    public ImportDto execute(UUID actorId, UUID id) {
        imports.lockLibrary();
        byte[] content = imports.lockPreviewContent(id).orElse(null);
        if (content == null) {
            Entry entry = imports.find(id).orElseThrow(NotFoundException::new);
            throw entry.status().equals("executed") ? ExerciseErrors.notReviewable() : ExerciseErrors.importOutdated();
        }
        Entry entry = imports.find(id).orElseThrow(NotFoundException::new);
        ExerciseLibraryFile file = parse(content);
        Counts result = counts(run(file).result());
        if (!result.equals(entry.preview())) {
            throw ExerciseErrors.importOutdated();
        }
        imports.markExecuted(id, actorId, result);
        audit.record(actorId, "exercise.import", TARGET, id, "dataVersion=" + file.version() + ";" + describe(result));
        // Nur Zählungen, keine Inhalte (TNFA-05)
        LOG.info(
            "Exercise library {} imported by administration: {} created, {} updated, {} deactivated, {} unchanged, {} kept, {} descriptions, {} conflicts",
            file.version(),
            result.created(),
            result.updated(),
            result.deactivated(),
            result.unchanged(),
            result.kept(),
            result.descriptions(),
            result.conflicts()
        );
        return dto(imports.find(id).orElseThrow(), null);
    }

    /** Verwirft eine offene Vorschau. */
    @Transactional
    public ImportDto discard(UUID actorId, UUID id) {
        Entry entry = imports.find(id).orElseThrow(NotFoundException::new);
        if (imports.discard(id)) {
            audit.record(actorId, "exercise.importDiscard", TARGET, id, "dataVersion=" + entry.dataVersion());
        }
        return dto(imports.find(id).orElseThrow(), null);
    }

    /** Protokoll der Imports, neueste zuerst. */
    @Transactional(readOnly = true)
    public List<ImportDto> recent() {
        return imports.recent(20).stream().map(entry -> dto(entry, null)).toList();
    }

    private Details dryRun(ExerciseLibraryFile file) {
        return dryRun.execute(status -> {
            status.setRollbackOnly();
            return run(file);
        });
    }

    private Details run(ExerciseLibraryFile file) {
        return jdbc.execute((ConnectionCallback<Details>) connection -> new ExerciseLibraryImporter().importWithDetails(connection, file));
    }

    private static ExerciseLibraryFile parse(byte[] content) {
        try {
            return ExerciseLibraryFile.read(new ByteArrayInputStream(content));
        } catch (IOException | IllegalArgumentException | JacksonException e) {
            // Grund nur als Art, nie mit Inhalten der Datei
            LOG.info("Rejected exercise library upload: {}", e.getClass().getSimpleName());
            throw ExerciseErrors.importInvalid();
        }
    }

    private PreviewSamples samples(ExerciseLibraryFile file, Details details) {
        Map<String, PreviewExercise> fromFile = new HashMap<>();
        for (ExerciseLibraryFile.Entry entry : file.exercises()) {
            fromFile.put(entry.slug(), new PreviewExercise(entry.slug(), entry.nameDe(), entry.nameEn()));
        }
        List<String> deactivated = details.deactivated().stream().limit(PREVIEW_SAMPLE).toList();
        Map<String, String[]> names = imports.namesBySlug(deactivated);
        return new PreviewSamples(
            sample(details.created(), fromFile),
            sample(details.updated(), fromFile),
            deactivated
                .stream()
                .map(slug -> {
                    String[] name = names.getOrDefault(slug, new String[] { slug, slug });
                    return new PreviewExercise(slug, name[0], name[1]);
                })
                .toList(),
            sample(details.kept(), fromFile),
            sample(details.descriptions(), fromFile),
            sample(details.conflicts(), fromFile)
        );
    }

    private static List<PreviewExercise> sample(List<String> slugs, Map<String, PreviewExercise> fromFile) {
        return slugs.stream().limit(PREVIEW_SAMPLE).map(fromFile::get).toList();
    }

    private ImportDto dto(Entry entry, PreviewSamples samples) {
        String current = imports.dataVersion();
        return new ImportDto(
            entry.id(),
            entry.status(),
            entry.dataVersion(),
            current,
            entry.dataVersion().compareTo(current) < 0,
            entry.previewedAt(),
            entry.previewedBy(),
            entry.executedAt(),
            entry.executedBy(),
            entry.preview(),
            entry.result(),
            samples
        );
    }

    private static Counts counts(ExerciseLibraryImporter.Result result) {
        return new Counts(result.created(), result.updated(), result.deactivated(), result.unchanged(), result.kept(), result.descriptions(), result.conflicts());
    }

    private static String describe(Counts counts) {
        return "created=" + counts.created() + ";updated=" + counts.updated() + ";deactivated=" + counts.deactivated() + ";unchanged=" + counts.unchanged() + ";kept=" + counts.kept() + ";descriptions=" + counts.descriptions() + ";conflicts=" + counts.conflicts();
    }

    private static String sha256(byte[] content) {
        try {
            return java.util.HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(content));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }
}
