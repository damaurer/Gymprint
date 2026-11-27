package app.gymprint.importexport.service;

import app.gymprint.account.data.UserDataReader;
import app.gymprint.exercise.service.ExerciseService;
import app.gymprint.exercise.service.LibraryMatcher;
import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.function.Function;
import org.springframework.stereotype.Component;
import tools.jackson.core.JacksonException;
import tools.jackson.databind.json.JsonMapper;

/**
 * LOCALlift-Sicherung {@code localift-backup-JJJJ-MM-TT.json} als Importquelle (#95, MIG-01 bis MIG-04, ADR 0068).
 * Fassung 1 hat keine Kennung und nur {@code exportDate}, {@code plans}, {@code sessions} und {@code exercises};
 * Fassung 2 trägt {@code format: "localift-backup"}, {@code version: 2} und zusätzlich {@code settings},
 * {@code nutritionDays} und {@code nutritionGoals}. Die Datei wird ganz gelesen (LOCALlift hält alles im Speicher des
 * Browsers) und von {@link LocalliftBackupMapping} auf die Abschnitte der Gymprint-Sicherung abgebildet; Abgleich,
 * Vorschau und „keine Seiteneffekte“ übernimmt der Importrahmen aus #94 unverändert.
 */
@Component
class LocalliftBackupFormat implements ImportFormat {

    static final String ID = "localift";
    static final String FORMAT = "localift-backup";
    static final int VERSION = 2;

    /** Felder, an denen eine Sicherung der Fassung 1 zu erkennen ist (mindestens eines davon). */
    private static final Set<String> V1_FIELDS = Set.of("plans", "sessions", "exercises");
    /**
     * Kennungen anderer Dateien, die nie eine Sicherung der Fassung 1 sind: {@code schemaVersion} (Gymprint-Sicherung)
     * und {@code type} (geteilter Plan aus LOCALlift {@code localift-plan} oder Gymprint, ebenfalls mit {@code exercises}
     * auf oberster Ebene; sonst würden dessen Übungen still als eigene Übungen angelegt).
     */
    private static final Set<String> OTHER_FILE_FIELDS = Set.of("schemaVersion", "type");

    private final JsonMapper json;
    private final ExerciseService exercises;

    LocalliftBackupFormat(JsonMapper json, ExerciseService exercises) {
        this.json = json;
        this.exercises = exercises;
    }

    @Override
    public String id() {
        return ID;
    }

    @Override
    public boolean matches(ImportHead head) {
        if (head.fields().contains("format")) {
            return FORMAT.equals(head.values().get("format"));
        }
        return isVersion1(head.fields());
    }

    @Override
    public ImportSource open(Path file, ImportProperties limits, ImportOptions options) {
        Map<String, Object> root = read(file);
        int version = version(root);
        LocalliftBackupMapping mapping = new LocalliftBackupMapping(root, version, exercises.libraryMatcher(), options.weightUnit());
        Map<String, Map<String, List<Map<String, Object>>>> sections = mapping.sections();
        long records = sections.values().stream().flatMap(types -> types.values().stream()).mapToLong(List::size).sum();
        if (records > limits.maxRecords()) {
            throw ImportErrors.tooLarge(limits.maxSize().toBytes());
        }
        Function<String, UserDataReader> readers = section -> new UserDataReader() {
            @Override
            public <T> List<T> read(String type, Class<T> recordType) {
                List<Map<String, Object>> list = sections.getOrDefault(section, Map.of()).getOrDefault(type, List.of());
                List<T> result = new ArrayList<>(list.size());
                try {
                    list.forEach(record -> result.add(json.convertValue(record, recordType)));
                } catch (JacksonException | IllegalArgumentException e) {
                    throw ImportErrors.invalid();
                }
                return result;
            }
        };
        return new ImportSource(readers, mapping.details());
    }

    @SuppressWarnings("unchecked")
    private Map<String, Object> read(Path file) {
        Object value;
        try (InputStream in = Files.newInputStream(file)) {
            value = json.readValue(in, Object.class);
        } catch (JacksonException e) {
            throw ImportErrors.invalid();
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
        if (!(value instanceof Map<?, ?> map)) {
            throw ImportErrors.invalid();
        }
        Map<String, Object> root = new HashMap<>((Map<String, Object>) map);
        for (String field : List.of("plans", "sessions", "exercises", "nutritionDays")) {
            if (root.containsKey(field) && !(root.get(field) instanceof List<?>)) {
                throw ImportErrors.invalid();
            }
        }
        for (String field : List.of("settings", "nutritionGoals")) {
            if (root.get(field) != null && !(root.get(field) instanceof Map<?, ?>)) {
                throw ImportErrors.invalid();
            }
        }
        return root;
    }

    private static boolean isVersion1(Set<String> fields) {
        return fields.stream().noneMatch(OTHER_FILE_FIELDS::contains) && fields.stream().anyMatch(V1_FIELDS::contains);
    }

    /** Fassung 1 ohne Kennung, sonst {@code version}; neuere Fassungen kennt Gymprint noch nicht. */
    private static int version(Map<String, Object> root) {
        if (!root.containsKey("format")) {
            if (!isVersion1(root.keySet())) {
                throw ImportErrors.unknownFormat();
            }
            return 1;
        }
        if (!FORMAT.equals(root.get("format"))) {
            throw ImportErrors.unknownFormat();
        }
        if (!(root.get("version") instanceof Integer number) || number < 1) {
            throw ImportErrors.invalid();
        }
        if (number > VERSION) {
            throw ImportErrors.unsupportedVersion(VERSION);
        }
        return number;
    }
}
