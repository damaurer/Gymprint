package app.gymprint.gym.repository;

import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Repository;

/**
 * Lesende Abfragen auf Gyms und Anbieter (#80, ADR 0053): Suche, Dublettenkandidaten, Umkreis und Spiegelungsumfang.
 * JDBC statt JPA wegen Trigramm-Ähnlichkeit und Entfernung in SQL. Jede Gym-Abfrage bekommt die Sichtbarkeitsregel als
 * {@link Visibility} von {@code GymAccessPolicy}; ohne sie gibt es keine Abfrage.
 *
 * <p>Entfernungen ohne PostGIS: Vorfilter über eine Bounding Box (Index {@code ix_gym_latitude_longitude}), dann
 * Haversine. Übergebene Koordinaten erscheinen nur als Bind-Parameter, nie im SQL-Text und nie im Log.
 */
@Repository
public class GymStore {

    /** Mittlerer Erdradius in Metern (Haversine). */
    static final double EARTH_RADIUS = 6_371_000;
    /** Meter je Breitengrad. */
    static final double METERS_PER_DEGREE = 111_320;

    private static final String COLUMNS = """
        g.id, g.version, g.name, g.provider_id, p.name as provider_name, g.address, g.postal_code, g.city, g.country,
        g.latitude, g.longitude, g.coordinates_source, g.time_zone, g.status, g.merged_into_id, g.kind, g.updated_at,
        case when g.kind <> 'home' then null when g.home_owner_id = :gymViewer then 'owner'
          else (select gm.permission from gym_member gm where gm.gym_id = g.id and gm.owner_id = :gymViewer) end as access""";

    private static final String FROM = " from gym g left join provider p on p.id = g.provider_id ";

    private static final String DISTANCE = """
        (2 * %1$s * asin(sqrt(power(sin(radians(g.latitude - :lat) / 2), 2)
        + cos(radians(:lat)) * cos(radians(g.latitude)) * power(sin(radians(g.longitude - :lon) / 2), 2))))""".formatted(EARTH_RADIUS);

    private final NamedParameterJdbcTemplate jdbc;

    public GymStore(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /**
     * Sichtbarkeitsregel als SQL über dem Alias {@code g} und ihre Parameter (aus {@code GymAccessPolicy}); die
     * Parameter enthalten immer {@code gymViewer}, aus dem die Spalte {@code access} entsteht.
     */
    public record Visibility(String condition, MapSqlParameterSource parameters) {}

    /** Ein Gym mit dem Namen seines Anbieters. */
    public record GymRow(
        UUID id,
        long version,
        String name,
        UUID providerId,
        String providerName,
        String address,
        String postalCode,
        String city,
        String country,
        Double latitude,
        Double longitude,
        String coordinatesSource,
        String timeZone,
        String status,
        UUID mergedIntoId,
        String kind,
        java.time.Instant updatedAt,
        /** Nur Homegyms (#89): {@code owner}, {@code edit} oder {@code view} für die abfragende Person; sonst leer. */
        String access
    ) {}

    public record Page(List<GymRow> rows, long total) {}

    public record ProviderRow(UUID id, String name, String website) {}

    /** Kandidat der Dublettenprüfung: Ähnlichkeit des Namens, gleicher Ort bzw. Postleitzahl und Entfernung. */
    public record Candidate(GymRow gym, double similarity, boolean sameCity, boolean samePostalCode, Double distanceMeters) {}

    public record Nearby(GymRow gym, double distanceMeters) {}

    /**
     * Suche über Name, Anbieter und Ort (normalisiert, {@code query} leer = alle), Filter Anbieter und Ort;
     * zusammengeführte Gyms nicht (ihr Ziel steht schon drin), gesperrte mit Kennzeichen.
     */
    public Page search(Visibility visibility, String query, UUID providerId, String city, int offset, int limit) {
        MapSqlParameterSource params = parameters(visibility);
        StringBuilder where = new StringBuilder("(" + visibility.condition() + ") and g.status <> 'merged'");
        String order = "g.name, g.city, g.id";
        if (!query.isEmpty()) {
            params.addValue("q", query);
            where.append(words(params, query, "g.search_text"));
            order = "word_similarity(:q, g.search_text) desc, similarity(:q, g.search_name) desc, " + order;
        }
        if (providerId != null) {
            params.addValue("provider", providerId);
            where.append(" and g.provider_id = :provider");
        }
        if (!city.isEmpty()) {
            params.addValue("city", city);
            params.addValue("cityLike", city + "%");
            where.append(" and g.search_city like :cityLike");
        }
        params.addValue("offset", offset);
        params.addValue("limit", limit);
        long[] total = { 0 };
        List<GymRow> rows = jdbc.query(
            "select " + COLUMNS + ", count(*) over () as total" + FROM + "where " + where + " order by " + order + " offset :offset limit :limit",
            params,
            (rs, i) -> {
                total[0] = rs.getLong("total");
                return GYM.mapRow(rs, i);
            }
        );
        if (rows.isEmpty() && offset > 0) {
            Long count = jdbc.queryForObject("select count(*)" + FROM + "where " + where, params, Long.class);
            total[0] = count == null ? 0 : count;
        }
        return new Page(rows, total[0]);
    }

    public Optional<GymRow> find(Visibility visibility, UUID id) {
        MapSqlParameterSource params = parameters(visibility).addValue("id", id);
        return jdbc.query("select " + COLUMNS + FROM + "where g.id = :id and (" + visibility.condition() + ")", params, GYM).stream().findFirst();
    }

    /** Mehrere Gyms auf einmal (Spiegelung), sichtbare in der Reihenfolge ihrer ID. */
    public List<GymRow> findAll(Visibility visibility, java.util.Collection<UUID> ids) {
        if (ids.isEmpty()) {
            return List.of();
        }
        MapSqlParameterSource params = parameters(visibility).addValue("ids", ids);
        return jdbc.query("select " + COLUMNS + FROM + "where g.id in (:ids) and (" + visibility.condition() + ") order by g.id", params, GYM);
    }

    /** IDs der sichtbaren Gyms eines Anbieters (Spiegelungsumfang: alle Standorte), ohne zusammengeführte. */
    public List<UUID> idsOfProvider(Visibility visibility, UUID providerId) {
        MapSqlParameterSource params = parameters(visibility).addValue("provider", providerId);
        return jdbc.queryForList(
            "select g.id" + FROM + "where g.provider_id = :provider and g.status <> 'merged' and (" + visibility.condition() + ") order by g.id",
            params,
            UUID.class
        );
    }

    /**
     * Mögliche Dubletten (FA-GYM-02): Name mindestens {@code threshold} ähnlich (Trigramme über dem normalisierten Namen)
     * und im selben Ort, mit derselben Postleitzahl oder höchstens {@code radiusMeters} entfernt. Ähnlichste zuerst.
     */
    public List<Candidate> duplicates(
        Visibility visibility,
        String searchName,
        String searchCity,
        String postalCode,
        Double latitude,
        Double longitude,
        double threshold,
        double radiusMeters,
        int limit
    ) {
        MapSqlParameterSource params = parameters(visibility)
            .addValue("name", searchName)
            .addValue("city", searchCity)
            .addValue("postal", postalCode == null ? "" : postalCode.strip())
            .addValue("threshold", threshold)
            .addValue("limit", limit);
        String near = "false";
        String distance = "null::double precision";
        if (latitude != null && longitude != null) {
            box(params, latitude, longitude, radiusMeters);
            params.addValue("radius", radiusMeters);
            distance = "case when g.latitude is null then null else " + DISTANCE + " end";
            near = "(g.latitude between :minLat and :maxLat and g.longitude between :minLon and :maxLon and " + DISTANCE + " <= :radius)";
        }
        String sql =
            "select * from (select " + COLUMNS + ", similarity(g.search_name, :name) as score, g.search_city = :city as same_city," +
            " (:postal <> '' and g.postal_code = :postal) as same_postal, " + distance + " as distance, " + near + " as near" +
            FROM + "where (" + visibility.condition() + ") and g.status <> 'merged'" +
            " and (g.search_city = :city or (:postal <> '' and g.postal_code = :postal) or " + near + ")) c" +
            " where c.score >= :threshold and (c.same_city or c.same_postal or c.near)" +
            " order by c.score desc, c.distance nulls last, c.id limit :limit";
        return jdbc.query(sql, params, (rs, i) -> {
            double meters = rs.getDouble("distance");
            Double distanceMeters = rs.wasNull() ? null : meters;
            return new Candidate(GYM.mapRow(rs, i), rs.getDouble("score"), rs.getBoolean("same_city"), rs.getBoolean("same_postal"), distanceMeters);
        });
    }

    /** Sichtbare Gyms mit Koordinaten im Umkreis, nächstes zuerst; ohne zusammengeführte. */
    public List<Nearby> nearby(Visibility visibility, double latitude, double longitude, double radiusMeters, int limit) {
        MapSqlParameterSource params = parameters(visibility).addValue("radius", radiusMeters).addValue("limit", limit);
        box(params, latitude, longitude, radiusMeters);
        String sql =
            "select * from (select " + COLUMNS + ", " + DISTANCE + " as distance" + FROM +
            "where (" + visibility.condition() + ") and g.status <> 'merged'" +
            " and g.latitude between :minLat and :maxLat and g.longitude between :minLon and :maxLon) n" +
            " where n.distance <= :radius order by n.distance, n.id limit :limit";
        return jdbc.query(sql, params, (rs, i) -> new Nearby(GYM.mapRow(rs, i), rs.getDouble("distance")));
    }

    /** Aktive Anbieter nach Namen (normalisiert, leer = alle), ähnlichste zuerst. */
    public List<ProviderRow> providers(String query, int limit) {
        MapSqlParameterSource params = new MapSqlParameterSource("limit", limit);
        String where = "p.active";
        String order = "p.name, p.id";
        if (!query.isEmpty()) {
            params.addValue("q", query);
            where += words(params, query, "p.search_name");
            order = "word_similarity(:q, p.search_name) desc, " + order;
        }
        return jdbc.query(
            "select p.id, p.name, p.website from provider p where " + where + " order by " + order + " limit :limit",
            params,
            (rs, i) -> new ProviderRow(rs.getObject("id", UUID.class), rs.getString("name"), rs.getString("website"))
        );
    }

    /**
     * Jedes Wort der Anfrage muss vorkommen, ungefähr ({@code <%}, Schwelle {@code pg_trgm.word_similarity_threshold})
     * oder als Teilwort; beides nutzt den GIN-Trigramm-Index. So findet „kette berlin“ nicht jedes Gym in Berlin.
     */
    private static String words(MapSqlParameterSource params, String query, String column) {
        StringBuilder condition = new StringBuilder();
        String[] words = query.split(" ");
        for (int i = 0; i < words.length && i < 10; i++) {
            params.addValue("w" + i, words[i]).addValue("l" + i, "%" + words[i] + "%");
            condition.append(" and (:w").append(i).append(" <% ").append(column).append(" or ").append(column).append(" like :l").append(i).append(")");
        }
        return condition.toString();
    }

    /** Bounding Box um den Punkt; Längengrade werden zu den Polen enger (Kosinus nach unten begrenzt). */
    private static void box(MapSqlParameterSource params, double latitude, double longitude, double radiusMeters) {
        double dLat = radiusMeters / METERS_PER_DEGREE;
        double dLon = radiusMeters / (METERS_PER_DEGREE * Math.max(0.01, Math.cos(Math.toRadians(latitude))));
        params
            .addValue("lat", latitude)
            .addValue("lon", longitude)
            .addValue("minLat", latitude - dLat)
            .addValue("maxLat", latitude + dLat)
            .addValue("minLon", longitude - dLon)
            .addValue("maxLon", longitude + dLon);
    }

    private static MapSqlParameterSource parameters(Visibility visibility) {
        MapSqlParameterSource params = new MapSqlParameterSource();
        for (String name : visibility.parameters().getParameterNames()) {
            params.addValue(name, visibility.parameters().getValue(name));
        }
        return params;
    }

    private static final RowMapper<GymRow> GYM = GymStore::row;

    private static GymRow row(ResultSet rs, int i) throws SQLException {
        double lat = rs.getDouble("latitude");
        Double latitude = rs.wasNull() ? null : lat;
        double lon = rs.getDouble("longitude");
        Double longitude = rs.wasNull() ? null : lon;
        return new GymRow(
            rs.getObject("id", UUID.class),
            rs.getLong("version"),
            rs.getString("name"),
            rs.getObject("provider_id", UUID.class),
            rs.getString("provider_name"),
            rs.getString("address"),
            rs.getString("postal_code"),
            rs.getString("city"),
            rs.getString("country"),
            latitude,
            longitude,
            rs.getString("coordinates_source"),
            rs.getString("time_zone"),
            rs.getString("status"),
            rs.getObject("merged_into_id", UUID.class),
            rs.getString("kind"),
            updatedAt(rs),
            rs.getString("access")
        );
    }

    private static java.time.Instant updatedAt(ResultSet rs) throws SQLException {
        java.time.OffsetDateTime value = rs.getObject("updated_at", java.time.OffsetDateTime.class);
        return value == null ? null : value.toInstant();
    }
}
