package app.gymprint.exercise.repository;

import java.sql.Array;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Repository;

/**
 * Lesende Abfragen der gemeinsamen Bibliothek über JDBC (#54, ADR 0029): Suche mit Trigramm-Index, Gesamtabzug,
 * Version und Quellen. Die Listen einer Übung kommen als Arrays in derselben Zeile, damit eine Seite eine Abfrage ist.
 *
 * <p>Gemeinsam sind Übungen mit {@code visibility = 'public'}. Eigene Übungen (#56) findet nur ihr Eigentümer in der
 * Suche; Gesamtabzug, Quellen und Dublettenprüfung kennen nur Übungen für alle.
 */
@Repository
public class ExerciseLibraryStore {

    /** In Suche und Filtern sichtbar: für alle, aktiv, weder abgelehnt noch zusammengeführt. */
    private static final String LISTED = "e.visibility = 'public' and e.active and e.review_status in ('reviewed', 'unreviewed')";

    /** Eigene, nicht vorgeschlagene Übungen der Person {@code :owner}. */
    private static final String OWN = "e.visibility = 'private' and e.active and e.owner_id = :owner";

    /** Mindestähnlichkeit für „Meinst du …?“ (strict_word_similarity, ADR 0031). */
    public static final double SIMILAR_THRESHOLD = 0.6;

    private static final String COLUMNS = """
        e.id, e.slug, e.name_de, e.name_en, e.name_de_translated, e.description_de, e.description_en, e.category,
        e.movement_pattern, e.equipment, e.difficulty, e.default_tracking_type, e.unilateral, e.image_url, e.active,
        e.origin, e.visibility, e.review_status, e.merged_into_id, e.source, e.source_ref, e.license, e.license_author, e.updated_at,
        e.description_de_origin, e.description_en_origin, e.description_de_reviewed_at is not null as description_de_reviewed,
        e.description_en_reviewed_at is not null as description_en_reviewed,
        array(select a.alias from exercise_alias a where a.exercise_id = e.id order by a.position) as aliases,
        array(select m.muscle_group from exercise_muscle_group m where m.exercise_id = e.id order by m.position) as muscle_groups,
        array(select t.tracking_type from exercise_tracking_type t where t.exercise_id = e.id order by t.position) as tracking_types,
        array(select l.url from exercise_source_link l where l.exercise_id = e.id order by l.position) as source_links
        """;

    private final NamedParameterJdbcTemplate jdbc;

    public ExerciseLibraryStore(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /** Eine Übung, wie sie Suche und Gesamtabzug liefern; normierte Werte als {@code wire}-Strings. */
    public record Row(
        UUID id,
        String slug,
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
        String imageUrl,
        boolean active,
        String origin,
        String visibility,
        String reviewStatus,
        UUID mergedIntoId,
        String source,
        String sourceRef,
        String license,
        String licenseAuthor,
        Instant updatedAt,
        /** Quellenlinks einer vom Trainer ergänzten Übung (#102); sonst leer. */
        List<String> sourceLinks,
        /** Herkunft der Beschreibungen beim Grundbestand (#104): source, translated, generated, edited oder leer. */
        String descriptionDeOrigin,
        String descriptionEnOrigin,
        /** Die Administration hat über den Text entschieden (#104). */
        boolean descriptionDeReviewed,
        boolean descriptionEnReviewed
    ) {}

    /**
     * Suchanfrage: {@code query} ist schon normalisiert ({@code ExerciseSearchText}) oder leer; Listen leer heißt
     * „kein Filter“. Werte innerhalb eines Filters sind oder-verknüpft, Filter untereinander und-verknüpft.
     */
    public record Criteria(
        String query,
        List<String> muscleGroups,
        List<String> equipment,
        List<String> difficulties,
        List<String> categories,
        List<String> trackingTypes,
        boolean sortByGermanName,
        int offset,
        int limit,
        /** Person, deren eigene Übungen dazukommen; {@code null} nur Übungen für alle. */
        UUID ownerId
    ) {}

    public record Page(List<Row> rows, long total) {}

    public record Version(String dataVersion, long revision, Instant updatedAt) {}

    public record Source(String source, String name, String url, String license, Map<String, Long> exercisesByLicense) {}

    public Page search(Criteria criteria) {
        MapSqlParameterSource params = new MapSqlParameterSource();
        StringBuilder where = new StringBuilder();
        if (criteria.ownerId() == null) {
            where.append(LISTED);
        } else {
            params.addValue("owner", criteria.ownerId());
            where.append("((").append(LISTED).append(") or (").append(OWN).append("))");
        }
        String order;
        String name = criteria.sortByGermanName() ? "e.name_de" : "e.name_en";
        if (!criteria.query().isEmpty()) {
            params.addValue("q", criteria.query());
            params.addValue("like", "%" + criteria.query() + "%");
            // <% (word_similarity über der Schwelle) und like nutzen beide den GIN-Trigramm-Index
            where.append(" and (:q <% e.search_text or e.search_text like :like)");
            // Treffergüte: bestes Wort zuerst, dann die kürzere Übung (Grundform vor Varianten), dann der Name
            order = "word_similarity(:q, e.search_text) desc, similarity(:q, e.search_text) desc, " + name + ", e.slug";
        } else {
            order = name + ", e.slug";
        }
        filter(where, params, "muscle", criteria.muscleGroups(), "exists (select 1 from exercise_muscle_group m where m.exercise_id = e.id and m.muscle_group in (:muscle))");
        filter(where, params, "equipment", criteria.equipment(), "e.equipment in (:equipment)");
        filter(where, params, "difficulty", criteria.difficulties(), "e.difficulty in (:difficulty)");
        filter(where, params, "category", criteria.categories(), "e.category in (:category)");
        filter(where, params, "tracking", criteria.trackingTypes(), "exists (select 1 from exercise_tracking_type t where t.exercise_id = e.id and t.tracking_type in (:tracking))");
        params.addValue("offset", criteria.offset());
        params.addValue("limit", criteria.limit());

        long[] total = { 0 };
        List<Row> rows = jdbc.query(
            "select " + COLUMNS + ", count(*) over () as total from exercise e where " + where + " order by " + order + " offset :offset limit :limit",
            params,
            (rs, i) -> {
                total[0] = rs.getLong("total");
                return ROW.mapRow(rs, i);
            }
        );
        if (rows.isEmpty() && criteria.offset() > 0) {
            // Seite hinter dem Ende: die Gesamtzahl trotzdem nennen
            Long count = jdbc.queryForObject("select count(*) from exercise e where " + where, params, Long.class);
            total[0] = count == null ? 0 : count;
        }
        return new Page(rows, total[0]);
    }

    private static void filter(StringBuilder where, MapSqlParameterSource params, String name, List<String> values, String condition) {
        if (!values.isEmpty()) {
            params.addValue(name, values);
            where.append(" and ").append(condition);
        }
    }

    /**
     * Übungen für alle mit ähnlichem Namen (FA-EXER-14): gleiche oder ähnliche Wörter in einem der Namen oder
     * Aliasnamen, gemessen mit {@code strict_word_similarity} über dem Suchtext (Grenze {@link #SIMILAR_THRESHOLD}).
     * Die Namen sind schon normalisiert ({@code ExerciseSearchText}); leere werden übergangen.
     */
    public List<Row> similar(List<String> names, UUID exclude, int limit) {
        List<String> queries = names.stream().filter(name -> !name.isBlank()).distinct().toList();
        if (queries.isEmpty()) {
            return List.of();
        }
        MapSqlParameterSource params = new MapSqlParameterSource();
        List<String> matches = new ArrayList<>();
        List<String> scores = new ArrayList<>();
        for (int i = 0; i < queries.size(); i++) {
            params.addValue("q" + i, queries.get(i));
            // <<% nutzt den GIN-Trigramm-Index (Schwelle pg_trgm.strict_word_similarity_threshold, 0,5)
            matches.add(":q" + i + " <<% e.search_text");
            scores.add("strict_word_similarity(:q" + i + ", e.search_text)");
        }
        String score = scores.size() == 1 ? scores.getFirst() : "greatest(" + String.join(", ", scores) + ")";
        String excluded = "";
        if (exclude != null) {
            params.addValue("exclude", exclude);
            excluded = " and e.id <> :exclude";
        }
        params.addValue("min", SIMILAR_THRESHOLD);
        params.addValue("limit", limit);
        return jdbc.query(
            "select * from (select " + COLUMNS + ", " + score + " as score from exercise e where " + LISTED +
            excluded + " and (" + String.join(" or ", matches) + ")) e where e.score >= :min order by e.score desc, e.name_de, e.slug limit :limit",
            params,
            ROW
        );
    }

    /**
     * Übungen mit diesen IDs, die die Person sieht (#99): für alle (auch deaktivierte oder zusammengeführte, auf die
     * Pläne und Einheiten noch verweisen) und eigene der Person; fremde eigene fehlen.
     */
    public List<Row> visible(java.util.Collection<UUID> ids, UUID ownerId) {
        if (ids.isEmpty()) {
            return List.of();
        }
        return jdbc.query(
            "select " + COLUMNS + " from exercise e where e.id in (:ids) and (e.visibility = 'public' or e.owner_id = :owner) order by e.id",
            new MapSqlParameterSource().addValue("ids", ids).addValue("owner", ownerId),
            ROW
        );
    }

    /** Gelistete Übung für alle mit dieser Slug-ID (#99). */
    public Optional<Row> listedBySlug(String slug) {
        return jdbc.query("select " + COLUMNS + " from exercise e where e.slug = :slug and " + LISTED, Map.of("slug", slug), ROW).stream().findFirst();
    }

    /**
     * Übung des Grundbestands in der Prüfliste „Beschreibungen“ (#104): Stand für die Aktionen und vermerkter Grund
     * einer Lücke.
     */
    public record DescriptionReviewRow(Row row, long version, String gap) {}

    /**
     * Gelistete Übungen des Grundbestands mit einem automatischen, ungeprüften Text oder einer fehlenden Sprache, über
     * die die Administration noch nicht entschieden hat (#104, ADR 0077).
     */
    public List<DescriptionReviewRow> descriptionReview() {
        String open = """
            ((e.description_de_origin in ('translated', 'generated') or e.description_de is null) and e.description_de_reviewed_at is null)
            or ((e.description_en_origin in ('translated', 'generated') or e.description_en is null) and e.description_en_reviewed_at is null)
            """;
        return jdbc.query(
            "select " + COLUMNS + ", e.version, e.description_gap from exercise e where e.origin = 'library' and " + LISTED + " and (" + open + ") order by e.slug",
            (rs, i) -> new DescriptionReviewRow(ROW.mapRow(rs, i), rs.getLong("version"), rs.getString("description_gap"))
        );
    }

    /**
     * Alle Übungen für alle, auch deaktivierte und zusammengeführte: Pläne und Historien behalten ihre Übung
     * (FA-EXER-09), der Client leitet zusammengeführte auf {@code mergedIntoId} um.
     */
    public List<Row> allPublic() {
        return jdbc.query("select " + COLUMNS + " from exercise e where e.visibility = 'public' order by e.slug", ROW);
    }

    /**
     * Hauptmuskelgruppe (die erste) je Übung im Wire-Format, für die Statistik (#77): Übungen für alle und eigene der
     * Person; nur Normwerte, keine Inhalte.
     */
    public Map<UUID, String> mainMuscleGroups(UUID ownerId, java.util.Collection<UUID> ids) {
        Map<UUID, String> result = new LinkedHashMap<>();
        if (ids.isEmpty()) {
            return result;
        }
        jdbc.query(
            "select g.exercise_id, g.muscle_group from exercise_muscle_group g join exercise e on e.id = g.exercise_id " +
                "where g.position = 0 and g.exercise_id in (:ids) and (e.visibility = 'public' or e.owner_id = :ownerId)",
            new MapSqlParameterSource().addValue("ids", ids).addValue("ownerId", ownerId),
            (ResultSet rs) -> {
                result.put(rs.getObject(1, UUID.class), rs.getString(2));
            }
        );
        return result;
    }

    /** Eckdaten einer gelisteten Übung für Ausführbarkeit und Ersatz (#85); Muskelgruppen in Reihenfolge, erste primär. */
    public record Facts(UUID id, String nameDe, String nameEn, String equipment, String movementPattern, List<String> muscleGroups) {}

    /**
     * Eckdaten gelisteter Übungen (für alle, aktiv, weder abgelehnt noch zusammengeführt): die angegebenen und mit
     * {@code bodyweight} alle Körpergewichtsübungen.
     */
    public List<Facts> listedFacts(java.util.Collection<UUID> ids, boolean bodyweight) {
        if (ids.isEmpty() && !bodyweight) {
            return List.of();
        }
        List<String> any = new ArrayList<>();
        if (!ids.isEmpty()) {
            any.add("e.id in (:ids)");
        }
        if (bodyweight) {
            any.add("e.equipment = 'bodyweight'");
        }
        return jdbc.query(
            """
            select e.id, e.name_de, e.name_en, e.equipment, e.movement_pattern,
              array(select m.muscle_group from exercise_muscle_group m where m.exercise_id = e.id order by m.position) as muscle_groups
            from exercise e where %s and (%s) order by e.id""".formatted(LISTED, String.join(" or ", any)),
            new MapSqlParameterSource("ids", ids),
            (rs, i) ->
                new Facts(
                    rs.getObject("id", UUID.class),
                    rs.getString("name_de"),
                    rs.getString("name_en"),
                    rs.getString("equipment"),
                    rs.getString("movement_pattern"),
                    List.of((String[]) rs.getArray("muscle_groups").getArray())
                )
        );
    }

    public Version version() {
        return jdbc.queryForObject(
            "select data_version, revision, updated_at from exercise_library where id = 1",
            Map.of(),
            (rs, i) -> new Version(rs.getString(1), rs.getLong(2), rs.getTimestamp(3).toInstant())
        );
    }

    /** Quellen in der Reihenfolge der Datendatei, mit der Zahl sichtbarer Übungen je Lizenz. */
    public List<Source> sources() {
        List<Source> sources = new ArrayList<>();
        jdbc.query(
            "select source, name, url, license from exercise_source order by position",
            Map.of(),
            rs -> {
                sources.add(new Source(rs.getString(1), rs.getString(2), rs.getString(3), rs.getString(4), new LinkedHashMap<>()));
            }
        );
        jdbc.query(
            "select e.source, e.license, count(*) from exercise e where " + LISTED + " group by e.source, e.license order by count(*) desc, e.license",
            Map.of(),
            rs -> {
                String source = rs.getString(1);
                String license = rs.getString(2);
                long count = rs.getLong(3);
                sources.stream().filter(s -> s.source().equals(source)).findFirst().ifPresent(s -> s.exercisesByLicense().put(license, count));
            }
        );
        return sources;
    }

    private static final RowMapper<Row> ROW = (rs, i) ->
        new Row(
            rs.getObject("id", UUID.class),
            rs.getString("slug"),
            rs.getString("name_de"),
            rs.getString("name_en"),
            rs.getBoolean("name_de_translated"),
            rs.getString("description_de"),
            rs.getString("description_en"),
            strings(rs, "aliases"),
            rs.getString("category"),
            rs.getString("movement_pattern"),
            rs.getString("equipment"),
            strings(rs, "muscle_groups"),
            rs.getString("difficulty"),
            rs.getString("default_tracking_type"),
            strings(rs, "tracking_types"),
            rs.getBoolean("unilateral"),
            rs.getString("image_url"),
            rs.getBoolean("active"),
            rs.getString("origin"),
            rs.getString("visibility"),
            rs.getString("review_status"),
            rs.getObject("merged_into_id", UUID.class),
            rs.getString("source"),
            rs.getString("source_ref"),
            rs.getString("license"),
            rs.getString("license_author"),
            rs.getTimestamp("updated_at").toInstant(),
            strings(rs, "source_links"),
            rs.getString("description_de_origin"),
            rs.getString("description_en_origin"),
            rs.getBoolean("description_de_reviewed"),
            rs.getBoolean("description_en_reviewed")
        );

    private static List<String> strings(ResultSet rs, String column) throws SQLException {
        Array array = rs.getArray(column);
        if (array == null) {
            return List.of();
        }
        try {
            return List.copyOf(Arrays.asList((String[]) array.getArray()));
        } finally {
            array.free();
        }
    }
}
