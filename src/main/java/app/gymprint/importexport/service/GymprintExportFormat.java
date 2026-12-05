package app.gymprint.importexport.service;

import app.gymprint.account.data.UserDataExport;
import app.gymprint.account.data.UserDataReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import org.springframework.stereotype.Component;
import tools.jackson.core.JacksonException;
import tools.jackson.core.JsonParser;
import tools.jackson.core.JsonToken;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.node.ObjectNode;

/**
 * Gymprint-Sicherung ({@link UserDataExport}, Schema {@code docs/formate/gymprint-export.schema.json}) als Importquelle
 * (#94, ADR 0067). Erkannt an {@code format}; {@code schemaVersion} muss zwischen 1 und der eigenen Version liegen,
 * ältere Versionen heben {@link GymprintExportMigration}-Schritte an. Die Datei wird gestreamt gelesen: Ein Prüflauf
 * prüft den Aufbau (Abschnitt → Typ → Liste von Objekten), zählt die Datensätze und merkt sich, wo jede Liste beginnt;
 * jeder Beitrag liest danach nur seine Listen. Die Felder der Datensätze prüfen die Beiträge mit denselben Regeln wie
 * die Synchronisation; ein Datensatz mit falschem Aufbau macht die Datei ungültig.
 */
@Component
class GymprintExportFormat implements ImportFormat {

    static final String ID = "gymprint";

    private final JsonMapper json;
    private final Map<Integer, GymprintExportMigration> migrations = new HashMap<>();

    GymprintExportFormat(JsonMapper json, List<GymprintExportMigration> migrations) {
        this.json = json;
        migrations.forEach(migration -> {
            if (this.migrations.put(migration.from(), migration) != null) {
                throw new IllegalStateException("Zwei Migrationen ab Version " + migration.from());
            }
        });
    }

    @Override
    public String id() {
        return ID;
    }

    @Override
    public boolean matches(ImportHead head) {
        return UserDataExport.FORMAT.equals(head.values().get("format"));
    }

    @Override
    public ImportSource open(Path file, ImportProperties limits, ImportOptions options) {
        Index index = index(file, limits);
        List<GymprintExportMigration> steps = new ArrayList<>();
        for (int version = index.version(); version < UserDataExport.SCHEMA_VERSION; version++) {
            GymprintExportMigration step = migrations.get(version);
            if (step == null) {
                throw ImportErrors.unsupportedVersion(UserDataExport.SCHEMA_VERSION);
            }
            steps.add(step);
        }
        steps.sort(Comparator.comparingInt(GymprintExportMigration::from));
        Function<String, UserDataReader> readers = section -> new UserDataReader() {
            @Override
            public <T> List<T> read(String type, Class<T> recordType) {
                Long offset = index.offsets().getOrDefault(section, Map.of()).get(type);
                return offset == null ? List.of() : records(file, offset, section, type, recordType, steps);
            }
        };
        return new ImportSource(readers, ImportSummaryDto.SourceDto.plain(index.version()));
    }

    /** Wo jede Liste beginnt (Abschnitt → Typ → Byte-Position der öffnenden Klammer) und die Schemaversion. */
    record Index(int version, Map<String, Map<String, Long>> offsets) {}

    private Index index(Path file, ImportProperties limits) {
        Integer version = null;
        boolean formatSeen = false;
        Map<String, Map<String, Long>> offsets = new HashMap<>();
        long records = 0;
        try (InputStream in = Files.newInputStream(file); JsonParser parser = json.createParser(in)) {
            expect(parser.nextToken(), JsonToken.START_OBJECT);
            while (parser.nextToken() == JsonToken.PROPERTY_NAME) {
                String name = parser.currentName();
                JsonToken value = parser.nextToken();
                switch (name) {
                    case "format" -> {
                        if (value != JsonToken.VALUE_STRING || !UserDataExport.FORMAT.equals(parser.getString())) {
                            throw ImportErrors.unknownFormat();
                        }
                        formatSeen = true;
                    }
                    case "schemaVersion" -> {
                        if (value != JsonToken.VALUE_NUMBER_INT) {
                            throw ImportErrors.invalid();
                        }
                        long number = parser.getLongValue();
                        if (number > UserDataExport.SCHEMA_VERSION) {
                            throw ImportErrors.unsupportedVersion(UserDataExport.SCHEMA_VERSION);
                        }
                        if (number < 1) {
                            throw ImportErrors.invalid();
                        }
                        version = (int) number;
                    }
                    case "sections" -> {
                        expect(value, JsonToken.START_OBJECT);
                        while (parser.nextToken() == JsonToken.PROPERTY_NAME) {
                            String section = parser.currentName();
                            expect(parser.nextToken(), JsonToken.START_OBJECT);
                            Map<String, Long> types = offsets.computeIfAbsent(section, key -> new HashMap<>());
                            while (parser.nextToken() == JsonToken.PROPERTY_NAME) {
                                String type = parser.currentName();
                                expect(parser.nextToken(), JsonToken.START_ARRAY);
                                if (types.put(type, parser.currentTokenLocation().getByteOffset()) != null) {
                                    throw ImportErrors.invalid();
                                }
                                JsonToken item;
                                while ((item = parser.nextToken()) != JsonToken.END_ARRAY) {
                                    expect(item, JsonToken.START_OBJECT);
                                    parser.skipChildren();
                                    if (++records > limits.maxRecords()) {
                                        throw ImportErrors.tooLarge(limits.maxSize().toBytes());
                                    }
                                }
                            }
                        }
                    }
                    default -> parser.skipChildren();
                }
            }
            if (parser.currentToken() != JsonToken.END_OBJECT || parser.nextToken() != null) {
                throw ImportErrors.invalid();
            }
        } catch (JacksonException e) {
            throw ImportErrors.invalid();
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
        if (!formatSeen) {
            throw ImportErrors.unknownFormat();
        }
        if (version == null) {
            throw ImportErrors.invalid();
        }
        return new Index(version, offsets);
    }

    private <T> List<T> records(Path file, long offset, String section, String type, Class<T> recordType, List<GymprintExportMigration> steps) {
        List<T> result = new ArrayList<>();
        try (InputStream in = Files.newInputStream(file)) {
            in.skipNBytes(offset);
            try (JsonParser parser = json.createParser(in)) {
                expect(parser.nextToken(), JsonToken.START_ARRAY);
                while (parser.nextToken() == JsonToken.START_OBJECT) {
                    JsonNode node = parser.readValueAsTree();
                    if (!(node instanceof ObjectNode record)) {
                        throw ImportErrors.invalid();
                    }
                    steps.forEach(step -> step.migrate(section, type, record));
                    result.add(json.treeToValue(record, recordType));
                }
            }
        } catch (JacksonException e) {
            // Datensatz passt nicht zum Typ (z. B. Text statt Zahl): die Datei gilt als ungültig
            throw ImportErrors.invalid();
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
        return result;
    }

    private static void expect(JsonToken actual, JsonToken expected) {
        if (actual != expected) {
            throw ImportErrors.invalid();
        }
    }
}
