package app.gymprint.exercise.service.importer;

import app.gymprint.exercise.domain.Exercise;
import app.gymprint.exercise.domain.ExerciseSearchText;
import app.gymprint.exercise.domain.ReviewStatus;
import app.gymprint.exercise.domain.WireValue;
import app.gymprint.exercise.service.importer.ExerciseLibraryFile.Entry;
import app.gymprint.exercise.service.importer.ExerciseLibraryFile.Source;
import java.sql.Array;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Types;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

/**
 * Gleicht den Grundbestand mit der Datenbank ab (docs/02 §3.10, #54, ADR 0029): über die Slug-ID werden neue Übungen
 * angelegt, geänderte aktualisiert und Übungen des Grundbestands, die in der Datei fehlen, deaktiviert (nie gelöscht,
 * Pläne und Historien behalten sie). Unveränderte Übungen werden nicht angefasst; ein zweiter Import derselben Datei
 * schreibt also nichts, und die Bibliotheksversion bleibt gleich.
 *
 * <p>Arbeitet auf einer JDBC-Verbindung, damit Liquibase ({@link ExerciseLibraryChange}) und später die
 * Administration (#57) denselben Abgleich nutzen; die Transaktion gehört dem Aufrufer. Der Prüfstatus wird beim
 * Abgleich nie herabgesetzt: Was die Administration geprüft, abgelehnt oder zusammengeführt hat, bleibt so; „geprüft“
 * aus der Datei wird übernommen.
 */
public final class ExerciseLibraryImporter {

    private static final String LIBRARY = "library";

    /**
     * Anzahl je Ergebnis; {@code changed()} ist genau dann wahr, wenn sich eine Übung geändert hat. {@code kept} zählt
     * Übungen, die die Administration angelegt oder korrigiert hat und die der Import deshalb nicht anfasst (#57).
     */
    public record Result(int created, int updated, int deactivated, int unchanged, int kept) {
        public Result(int created, int updated, int deactivated, int unchanged) {
            this(created, updated, deactivated, unchanged, 0);
        }

        public boolean changed() {
            return created + updated + deactivated > 0;
        }
    }

    /** Ergebnis mit den Slug-IDs je Art, für die Vorschau in der Administration (#57). */
    public record Details(Result result, List<String> created, List<String> updated, List<String> deactivated, List<String> kept) {}

    /** Alles, was der Abgleich vergleicht; Zeitstempel und Version gehören nicht dazu. */
    private record Values(
        String nameDe,
        String nameEn,
        boolean nameDeTranslated,
        String descriptionDe,
        String descriptionEn,
        List<String> aliases,
        String category,
        String movementPattern,
        String equipment,
        List<String> muscleGroups,
        String difficulty,
        String defaultTrackingType,
        List<String> trackingTypes,
        boolean unilateral,
        String source,
        String sourceRef,
        String license,
        String licenseAuthor,
        String searchText,
        boolean active
    ) {
        static Values of(Entry entry) {
            return new Values(
                entry.nameDe(),
                entry.nameEn(),
                entry.nameDeTranslated(),
                entry.descriptionDe(),
                entry.descriptionEn(),
                entry.aliases(),
                entry.category().wire(),
                entry.movementPattern().wire(),
                entry.equipment().wire(),
                entry.muscleGroups().stream().map(WireValue::wire).toList(),
                entry.difficulty() == null ? null : entry.difficulty().wire(),
                entry.defaultTrackingType().wire(),
                entry.trackingTypes().stream().map(WireValue::wire).toList(),
                entry.unilateral(),
                entry.source(),
                entry.sourceRef(),
                entry.license(),
                entry.licenseAuthor(),
                ExerciseSearchText.of(entry.nameDe(), entry.nameEn(), entry.aliases()),
                true
            );
        }

        boolean sameLists(Values other) {
            return aliases.equals(other.aliases) && muscleGroups.equals(other.muscleGroups) && trackingTypes.equals(other.trackingTypes);
        }
    }

    private record Existing(UUID id, Values values, String reviewStatus, boolean curated) {}

    public Result importFile(Connection connection, ExerciseLibraryFile file) throws SQLException {
        return importWithDetails(connection, file).result();
    }

    /**
     * Wie {@link #importFile}, mit den Slug-IDs je Art. Übungen, die die Administration angelegt oder korrigiert hat
     * ({@code curated_at}), bleiben unverändert und werden auch nicht deaktiviert (ADR 0032).
     */
    public Details importWithDetails(Connection connection, ExerciseLibraryFile file) throws SQLException {
        Map<String, Existing> existing = loadLibrary(connection);
        List<String> createdSlugs = new ArrayList<>();
        List<String> updatedSlugs = new ArrayList<>();
        List<String> deactivatedSlugs = new ArrayList<>();
        List<String> keptSlugs = new ArrayList<>();
        int unchanged = 0;
        Set<String> slugs = new HashSet<>();
        for (Entry entry : file.exercises()) {
            slugs.add(entry.slug());
            Values values = Values.of(entry);
            Existing current = existing.get(entry.slug());
            if (current == null) {
                UUID id = Exercise.libraryId(entry.slug());
                insert(connection, id, entry.slug(), values, entry.reviewStatus().wire());
                insertLists(connection, id, values);
                createdSlugs.add(entry.slug());
                continue;
            }
            if (current.curated()) {
                if (!current.values().equals(values)) {
                    keptSlugs.add(entry.slug());
                } else {
                    unchanged++;
                }
                continue;
            }
            String reviewStatus = current.reviewStatus();
            if (entry.reviewStatus() == ReviewStatus.REVIEWED && ReviewStatus.UNREVIEWED.wire().equals(reviewStatus)) {
                reviewStatus = ReviewStatus.REVIEWED.wire();
            }
            if (current.values().equals(values) && reviewStatus.equals(current.reviewStatus())) {
                unchanged++;
                continue;
            }
            update(connection, current.id(), values, reviewStatus);
            if (!current.values().sameLists(values)) {
                deleteLists(connection, current.id());
                insertLists(connection, current.id(), values);
            }
            updatedSlugs.add(entry.slug());
        }
        List<String> missing = existing.keySet().stream().filter(slug -> !slugs.contains(slug)).sorted().toList();
        for (String slug : missing) {
            Existing current = existing.get(slug);
            if (current.curated() || !current.values().active()) {
                continue;
            }
            deactivate(connection, current.id());
            deactivatedSlugs.add(slug);
        }
        upsertSources(connection, file.sources());
        Result result = new Result(createdSlugs.size(), updatedSlugs.size(), deactivatedSlugs.size(), unchanged, keptSlugs.size());
        if (result.changed()) {
            // Die Zählung selbst übernehmen die Trigger (exercise-0002); hier nur die Fassung der Datei
            try (PreparedStatement statement = connection.prepareStatement("update exercise_library set data_version = ? where id = 1")) {
                statement.setString(1, file.version());
                statement.executeUpdate();
            }
        }
        return new Details(result, List.copyOf(createdSlugs), List.copyOf(updatedSlugs), List.copyOf(deactivatedSlugs), List.copyOf(keptSlugs));
    }

    private static Map<String, Existing> loadLibrary(Connection connection) throws SQLException {
        Map<String, Existing> rows = new HashMap<>();
        String sql = """
            select e.id, e.slug, e.name_de, e.name_en, e.name_de_translated, e.description_de, e.description_en, e.category,
                   e.movement_pattern, e.equipment, e.difficulty, e.default_tracking_type, e.unilateral, e.source, e.source_ref,
                   e.license, e.license_author, e.search_text, e.active, e.review_status,
                   -- curated_at kommt erst mit exercise-0005; beim ersten Start läuft der Import davor (ADR 0032)
                   (to_jsonb(e) ->> 'curated_at') is not null,
                   array(select a.alias from exercise_alias a where a.exercise_id = e.id order by a.position),
                   array(select m.muscle_group from exercise_muscle_group m where m.exercise_id = e.id order by m.position),
                   array(select t.tracking_type from exercise_tracking_type t where t.exercise_id = e.id order by t.position)
            from exercise e where e.origin = ?
            """;
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, LIBRARY);
            try (ResultSet rs = statement.executeQuery()) {
                while (rs.next()) {
                    Values values = new Values(
                        rs.getString(3),
                        rs.getString(4),
                        rs.getBoolean(5),
                        rs.getString(6),
                        rs.getString(7),
                        strings(rs.getArray(22)),
                        rs.getString(8),
                        rs.getString(9),
                        rs.getString(10),
                        strings(rs.getArray(23)),
                        rs.getString(11),
                        rs.getString(12),
                        strings(rs.getArray(24)),
                        rs.getBoolean(13),
                        rs.getString(14),
                        rs.getString(15),
                        rs.getString(16),
                        rs.getString(17),
                        rs.getString(18),
                        rs.getBoolean(19)
                    );
                    rows.put(rs.getString(2), new Existing(rs.getObject(1, UUID.class), values, rs.getString(20), rs.getBoolean(21)));
                }
            }
        }
        return rows;
    }

    private static void insert(Connection connection, UUID id, String slug, Values values, String reviewStatus) throws SQLException {
        String sql = """
            insert into exercise (id, version, created_at, updated_at, slug, name_de, name_en, name_de_translated, description_de,
                description_en, category, movement_pattern, equipment, difficulty, default_tracking_type, unilateral, source,
                source_ref, license, license_author, search_text, active, origin, visibility, review_status)
            values (?, 0, now(), now(), ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, true, 'library', 'public', ?)
            """;
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setObject(1, id);
            statement.setString(2, slug);
            int next = bindValues(statement, 3, values);
            statement.setString(next, reviewStatus);
            statement.executeUpdate();
        }
    }

    private static void update(Connection connection, UUID id, Values values, String reviewStatus) throws SQLException {
        String sql = """
            update exercise set version = version + 1, updated_at = now(), name_de = ?, name_en = ?, name_de_translated = ?,
                description_de = ?, description_en = ?, category = ?, movement_pattern = ?, equipment = ?, difficulty = ?,
                default_tracking_type = ?, unilateral = ?, source = ?, source_ref = ?, license = ?, license_author = ?,
                search_text = ?, active = true, review_status = ?
            where id = ?
            """;
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            int next = bindValues(statement, 1, values);
            statement.setString(next, reviewStatus);
            statement.setObject(next + 1, id);
            statement.executeUpdate();
        }
    }

    /** Bindet die Spalten von {@code name_de} bis {@code search_text}; liefert den nächsten freien Index. */
    private static int bindValues(PreparedStatement statement, int start, Values values) throws SQLException {
        int i = start;
        statement.setString(i++, values.nameDe());
        statement.setString(i++, values.nameEn());
        statement.setBoolean(i++, values.nameDeTranslated());
        setNullable(statement, i++, values.descriptionDe());
        setNullable(statement, i++, values.descriptionEn());
        statement.setString(i++, values.category());
        statement.setString(i++, values.movementPattern());
        statement.setString(i++, values.equipment());
        setNullable(statement, i++, values.difficulty());
        statement.setString(i++, values.defaultTrackingType());
        statement.setBoolean(i++, values.unilateral());
        statement.setString(i++, values.source());
        setNullable(statement, i++, values.sourceRef());
        statement.setString(i++, values.license());
        setNullable(statement, i++, values.licenseAuthor());
        statement.setString(i++, values.searchText());
        return i;
    }

    private static void deactivate(Connection connection, UUID id) throws SQLException {
        try (PreparedStatement statement = connection.prepareStatement("update exercise set version = version + 1, updated_at = now(), active = false where id = ?")) {
            statement.setObject(1, id);
            statement.executeUpdate();
        }
    }

    private static void deleteLists(Connection connection, UUID id) throws SQLException {
        for (String table : List.of("exercise_alias", "exercise_muscle_group", "exercise_tracking_type")) {
            try (PreparedStatement statement = connection.prepareStatement("delete from " + table + " where exercise_id = ?")) {
                statement.setObject(1, id);
                statement.executeUpdate();
            }
        }
    }

    private static void insertLists(Connection connection, UUID id, Values values) throws SQLException {
        insertList(connection, "insert into exercise_alias (exercise_id, position, alias) values (?, ?, ?)", id, values.aliases());
        insertList(connection, "insert into exercise_muscle_group (exercise_id, position, muscle_group) values (?, ?, ?)", id, values.muscleGroups());
        insertList(connection, "insert into exercise_tracking_type (exercise_id, position, tracking_type) values (?, ?, ?)", id, values.trackingTypes());
    }

    private static void insertList(Connection connection, String sql, UUID id, List<String> values) throws SQLException {
        if (values.isEmpty()) {
            return;
        }
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            for (int position = 0; position < values.size(); position++) {
                statement.setObject(1, id);
                statement.setInt(2, position);
                statement.setString(3, values.get(position));
                statement.addBatch();
            }
            statement.executeBatch();
        }
    }

    private static void upsertSources(Connection connection, List<Source> sources) throws SQLException {
        String sql = """
            insert into exercise_source (source, position, name, url, license) values (?, ?, ?, ?, ?)
            on conflict (source) do update set position = excluded.position, name = excluded.name, url = excluded.url, license = excluded.license
            where (exercise_source.position, exercise_source.name, exercise_source.url, exercise_source.license)
                is distinct from (excluded.position, excluded.name, excluded.url, excluded.license)
            """;
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            for (int position = 0; position < sources.size(); position++) {
                Source source = sources.get(position);
                statement.setString(1, source.source());
                statement.setInt(2, position);
                statement.setString(3, source.name());
                setNullable(statement, 4, source.url());
                statement.setString(5, source.license());
                statement.addBatch();
            }
            statement.executeBatch();
        }
        // Quellen, die die Datei nicht mehr führt, verschwinden aus „Über Gymprint“; die Lizenz steht je Übung
        try (
            PreparedStatement statement = connection.prepareStatement("delete from exercise_source where not (source = any (?))")
        ) {
            statement.setArray(1, connection.createArrayOf("varchar", sources.stream().map(Source::source).toArray()));
            statement.executeUpdate();
        }
    }

    private static void setNullable(PreparedStatement statement, int index, String value) throws SQLException {
        if (value == null) {
            statement.setNull(index, Types.VARCHAR);
        } else {
            statement.setString(index, value);
        }
    }

    private static List<String> strings(Array array) throws SQLException {
        if (array == null) {
            return List.of();
        }
        try {
            return Arrays.stream((Object[]) array.getArray()).map(Objects::toString).toList();
        } finally {
            array.free();
        }
    }
}
