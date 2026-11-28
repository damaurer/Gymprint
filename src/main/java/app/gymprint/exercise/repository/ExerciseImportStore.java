package app.gymprint.exercise.repository;

import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Repository;

/**
 * Hochgeladene Fassungen der Übungsdatei mit Vorschau und Ergebnis (#57, Tabelle {@code exercise_import}). Über JDBC,
 * weil der Import selbst JDBC ist und der Inhalt nur bis zur Ausführung gebraucht wird. Global, ohne Eigentümer.
 */
@Repository
public class ExerciseImportStore {

    private final NamedParameterJdbcTemplate jdbc;

    public ExerciseImportStore(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /**
     * Zählungen einer Vorschau bzw. eines Ergebnisses; {@code descriptions} und {@code conflicts} zählen geänderte
     * Beschreibungen und Konflikte mit Texten, über die die Administration entschieden hat (#104).
     */
    public record Counts(int created, int updated, int deactivated, int unchanged, int kept, int descriptions, int conflicts) {}

    /** Eintrag im Protokoll ohne Inhalt. */
    public record Entry(
        UUID id,
        long version,
        String status,
        String dataVersion,
        String sha256,
        UUID previewedBy,
        Instant previewedAt,
        UUID executedBy,
        Instant executedAt,
        Counts preview,
        Counts result
    ) {}

    public void insert(UUID id, String dataVersion, String sha256, byte[] content, UUID previewedBy, Counts preview) {
        MapSqlParameterSource params = new MapSqlParameterSource()
            .addValue("id", id)
            .addValue("dataVersion", dataVersion)
            .addValue("sha256", sha256)
            .addValue("content", content)
            .addValue("by", previewedBy)
            .addValue("c", preview.created())
            .addValue("u", preview.updated())
            .addValue("d", preview.deactivated())
            .addValue("n", preview.unchanged())
            .addValue("k", preview.kept())
            .addValue("t", preview.descriptions())
            .addValue("x", preview.conflicts());
        jdbc.update(
            """
            insert into exercise_import (id, version, created_at, updated_at, status, data_version, sha256, content, previewed_by,
                preview_created, preview_updated, preview_deactivated, preview_unchanged, preview_kept, preview_descriptions, preview_conflicts)
            values (:id, 0, now(), now(), 'previewed', :dataVersion, :sha256, :content, :by, :c, :u, :d, :n, :k, :t, :x)
            """,
            params
        );
    }

    public Optional<Entry> find(UUID id) {
        return jdbc.query("select * from exercise_import where id = :id", Map.of("id", id), ENTRY).stream().findFirst();
    }

    /** Inhalt einer offenen Vorschau, gesperrt bis zum Ende der Transaktion; leer, wenn nicht (mehr) offen. */
    public Optional<byte[]> lockPreviewContent(UUID id) {
        return jdbc
            .query("select content from exercise_import where id = :id and status = 'previewed' for update", Map.of("id", id), (rs, i) -> rs.getBytes(1))
            .stream()
            .findFirst();
    }

    public void markExecuted(UUID id, UUID executedBy, Counts result) {
        MapSqlParameterSource params = new MapSqlParameterSource()
            .addValue("id", id)
            .addValue("by", executedBy)
            .addValue("c", result.created())
            .addValue("u", result.updated())
            .addValue("d", result.deactivated())
            .addValue("n", result.unchanged())
            .addValue("k", result.kept())
            .addValue("t", result.descriptions())
            .addValue("x", result.conflicts());
        jdbc.update(
            """
            update exercise_import set status = 'executed', content = null, executed_by = :by, executed_at = now(), updated_at = now(),
                version = version + 1, result_created = :c, result_updated = :u, result_deactivated = :d, result_unchanged = :n, result_kept = :k,
                result_descriptions = :t, result_conflicts = :x
            where id = :id
            """,
            params
        );
    }

    /** Verwirft eine offene Vorschau; liefert, ob es eine gab. */
    public boolean discard(UUID id) {
        return (
            jdbc.update(
                "update exercise_import set status = 'discarded', content = null, updated_at = now(), version = version + 1 where id = :id and status = 'previewed'",
                Map.of("id", id)
            ) >
            0
        );
    }

    /** Protokoll, neueste zuerst. */
    public List<Entry> recent(int limit) {
        return jdbc.query("select * from exercise_import order by created_at desc, id limit :limit", Map.of("limit", limit), ENTRY);
    }

    /** Namen zu Slug-IDs für die Vorschau (deaktivierte Übungen stehen nicht mehr in der Datei). */
    public Map<String, String[]> namesBySlug(List<String> slugs) {
        if (slugs.isEmpty()) {
            return Map.of();
        }
        Map<String, String[]> names = new java.util.HashMap<>();
        jdbc.query("select slug, name_de, name_en from exercise where slug in (:slugs)", Map.of("slugs", slugs), rs -> {
            names.put(rs.getString(1), new String[] { rs.getString(2), rs.getString(3) });
        });
        return names;
    }

    /** Sperrt die Bibliothek bis zum Ende der Transaktion: Imports laufen nacheinander. */
    public String lockLibrary() {
        return jdbc.queryForObject("select data_version from exercise_library where id = 1 for update", Map.of(), String.class);
    }

    public String dataVersion() {
        return jdbc.queryForObject("select data_version from exercise_library where id = 1", Map.of(), String.class);
    }

    private static Counts counts(java.sql.ResultSet rs, String prefix) throws java.sql.SQLException {
        int created = rs.getInt(prefix + "_created");
        if (rs.wasNull()) {
            return null;
        }
        return new Counts(created, rs.getInt(prefix + "_updated"), rs.getInt(prefix + "_deactivated"), rs.getInt(prefix + "_unchanged"), rs.getInt(prefix + "_kept"),
            rs.getInt(prefix + "_descriptions"),
            rs.getInt(prefix + "_conflicts")
        );
    }

    private static final RowMapper<Entry> ENTRY = (rs, i) ->
        new Entry(
            rs.getObject("id", UUID.class),
            rs.getLong("version"),
            rs.getString("status"),
            rs.getString("data_version"),
            rs.getString("sha256"),
            rs.getObject("previewed_by", UUID.class),
            rs.getTimestamp("created_at").toInstant(),
            rs.getObject("executed_by", UUID.class),
            rs.getTimestamp("executed_at") == null ? null : rs.getTimestamp("executed_at").toInstant(),
            counts(rs, "preview"),
            counts(rs, "result")
        );
}
