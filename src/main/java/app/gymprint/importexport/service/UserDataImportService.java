package app.gymprint.importexport.service;

import app.gymprint.account.data.ImportMode;
import app.gymprint.account.data.ImportResult;
import app.gymprint.account.data.UserDataReader;
import app.gymprint.account.data.UserDataRegistry;
import app.gymprint.importexport.service.ImportSummaryDto.Count;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.function.Function;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;
import tools.jackson.core.JacksonException;
import tools.jackson.core.JsonParser;
import tools.jackson.core.JsonToken;
import tools.jackson.databind.json.JsonMapper;

/**
 * Import einer Sicherung (#94, FA-SET-07, docs/02 §3.4, ADR 0067): Datei begrenzt in eine temporäre Datei schreiben,
 * Format an den Kopfdaten erkennen ({@link ImportFormat}), alle Abschnitte über die {@link UserDataRegistry} in einer
 * Transaktion einlesen. Die Vorschau ist derselbe Lauf, zurückgerollt. Der Eigentümer kommt immer aus der Anmeldung;
 * Einwilligungen, Profil und Einladungen übernehmen die Beiträge nie, Einstellungen nur auf Wunsch. Protokolliert werden
 * nur Mengen (TNFA-05).
 */
@Service
public class UserDataImportService {

    private static final Logger LOG = LoggerFactory.getLogger(UserDataImportService.class);

    /** Abschnitt der Einstellungen ({@code UserSettingsDataContributor}); nur mit Häkchen übernommen. */
    static final String SETTINGS = "settings";

    /** Abschnitte, die nie übernommen werden; sie zählen nicht zu „weitere Daten“. */
    private static final Set<String> NOT_IMPORTED = Set.of("profile", "consent", "invitations");

    private final UserDataRegistry registry;
    private final List<ImportFormat> formats;
    private final ImportProperties properties;
    private final JsonMapper json;

    UserDataImportService(UserDataRegistry registry, List<ImportFormat> formats, ImportProperties properties, JsonMapper json) {
        this.registry = registry;
        this.formats = List.copyOf(formats);
        this.properties = properties;
        this.json = json;
    }

    /** Größte erlaubte Datei in Bytes. */
    public long maxBytes() {
        return properties.maxSize().toBytes();
    }

    /**
     * Probelauf ({@link ImportMode#PREVIEW}) oder Ausführung. {@code contentLength} ist die angekündigte Länge (oder
     * -1); eine zu große Datei wird abgelehnt, bevor sie gelesen wird.
     */
    public ImportSummaryDto run(UUID ownerId, InputStream body, long contentLength, ImportOptions options, ImportMode mode) {
        boolean includeSettings = options.includeSettings();
        if (contentLength > maxBytes()) {
            throw ImportErrors.tooLarge(maxBytes());
        }
        Path file = spool(body);
        try {
            ImportHead head = head(file);
            ImportFormat format = formats.stream().filter(candidate -> candidate.matches(head)).findFirst().orElseThrow(ImportErrors::unknownFormat);
            ImportSource source = format.open(file, properties, options);
            Function<String, UserDataReader> readers = source.readers();
            boolean settingsInFile = !readers.apply(SETTINGS).read(SETTINGS, Map.class).isEmpty();
            // Der Probelauf nimmt die Einstellungen immer mit, damit er sagen kann, ob sie übernommen würden (nur ohne
            // eigene); gezählt werden sie nur auf Wunsch
            boolean withSettings = includeSettings || mode == ImportMode.PREVIEW;
            List<ImportResult> all = registry.importData(ownerId, readers, section -> withSettings || !SETTINGS.equals(section), mode);
            boolean settingsApplicable = all.stream().anyMatch(result -> SETTINGS.equals(result.section()) && result.created() > 0);
            List<ImportResult> results = includeSettings ? all : all.stream().filter(result -> !SETTINGS.equals(result.section())).toList();
            ImportSummaryDto summary = summary(format.id(), mode == ImportMode.APPLY, settingsInFile, settingsApplicable, includeSettings, source.details(), results);
            LOG.info(
                "Import format={} mode={} created={} existing={} conflicts={}",
                format.id(),
                mode,
                results.stream().mapToLong(ImportResult::created).sum(),
                results.stream().mapToLong(ImportResult::existing).sum(),
                results.stream().mapToLong(ImportResult::conflicts).sum()
            );
            return summary;
        } finally {
            try {
                Files.deleteIfExists(file);
            } catch (IOException e) {
                LOG.warn("Temporäre Importdatei nicht gelöscht");
            }
        }
    }

    private Path spool(InputStream body) {
        Path file;
        try {
            file = Files.createTempFile("gymprint-import-", ".json");
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
        long max = maxBytes();
        try (OutputStream out = Files.newOutputStream(file)) {
            byte[] buffer = new byte[64 * 1024];
            long total = 0;
            int read;
            while ((read = body.read(buffer)) != -1) {
                total += read;
                if (total > max) {
                    throw ImportErrors.tooLarge(max);
                }
                out.write(buffer, 0, read);
            }
            if (total == 0) {
                throw ImportErrors.invalid();
            }
        } catch (IOException | RuntimeException e) {
            try {
                Files.deleteIfExists(file);
            } catch (IOException ignored) {
                // Nur Aufräumen; der eigentliche Fehler zählt
            }
            if (e instanceof RuntimeException runtime) {
                throw runtime;
            }
            throw new UncheckedIOException((IOException) e);
        }
        return file;
    }

    /** Einfache Werte und Feldnamen der obersten Ebene; tiefer wird nur übersprungen. */
    private ImportHead head(Path file) {
        Map<String, String> values = new HashMap<>();
        Set<String> fields = new HashSet<>();
        try (InputStream in = Files.newInputStream(file); JsonParser parser = json.createParser(in)) {
            if (parser.nextToken() != JsonToken.START_OBJECT) {
                throw ImportErrors.invalid();
            }
            while (parser.nextToken() == JsonToken.PROPERTY_NAME) {
                String name = parser.currentName();
                JsonToken value = parser.nextToken();
                fields.add(name);
                if (value.isScalarValue() && value != JsonToken.VALUE_NULL) {
                    values.putIfAbsent(name, parser.getString());
                } else {
                    parser.skipChildren();
                }
            }
        } catch (JacksonException e) {
            throw ImportErrors.invalid();
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
        return new ImportHead(values, fields);
    }

    private static ImportSummaryDto summary(
        String format,
        boolean applied,
        boolean settingsInFile,
        boolean settingsApplicable,
        boolean settingsIncluded,
        ImportSummaryDto.SourceDto source,
        List<ImportResult> results
    ) {
        Map<String, ImportResult> bySection = new HashMap<>();
        results.forEach(result -> bySection.put(result.section(), result));
        Count plans = count(bySection, "plans");
        Count workouts = count(bySection, "workouts");
        Count exercises = count(bySection, "exercises");
        Count nutritionDays = bySection.containsKey("nutrition") ? Count.of(bySection.get("nutrition").type("day")) : Count.NONE;
        Count other = Count.NONE;
        for (ImportResult result : results) {
            if (!NOT_IMPORTED.contains(result.section()) && !Set.of("plans", "workouts", "exercises").contains(result.section())) {
                other = other.plus(Count.of(result));
            }
        }
        other = other.minus(nutritionDays);
        long consents = bySection.containsKey("consent") ? bySection.get("consent").existing() : 0;
        List<ImportSummaryDto.SectionDto> sections = results
            .stream()
            .map(result -> new ImportSummaryDto.SectionDto(result.section(), result.created(), result.existing(), result.conflicts()))
            .toList();
        return new ImportSummaryDto(format, applied, settingsInFile, settingsApplicable, settingsIncluded, plans, workouts, exercises, nutritionDays, other, consents, source, sections);
    }

    private static Count count(Map<String, ImportResult> bySection, String section) {
        return bySection.containsKey(section) ? Count.of(bySection.get(section)) : Count.NONE;
    }
}
