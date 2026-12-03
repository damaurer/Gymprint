package app.gymprint.gym.repository;

import java.math.BigDecimal;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.Collection;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Repository;

/**
 * Abfragen des Gerätekatalogs (#132, ADR 0104): Gerätetypen, globale Zuordnung, Hersteller, Prüfpunkte für Typ und
 * Hersteller, Wirkung einer Änderung (betroffene Gyms und Sportler) und Importe. JDBC wie {@code ExecutabilityStore},
 * weil fast alles Listen und Sammelabfragen sind. Personen verlassen den Store nur als Anzahl.
 */
@Repository
public class EquipmentCatalogStore {

    private final NamedParameterJdbcTemplate jdbc;

    public EquipmentCatalogStore(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    // --- Stand ---

    public record State(String deviceTypesVersion, String assignmentsVersion, String manufacturersVersion, String templatesVersion, long revision) {}

    public State state() {
        return jdbc.queryForObject(
            "select device_types_version, assignments_version, manufacturers_version, templates_version, revision from equipment_catalog_state where id = 1",
            Map.of(),
            (rs, i) -> new State(rs.getString(1), rs.getString(2), rs.getString(3), rs.getString(4), rs.getLong(5))
        );
    }

    public void bumpRevision() {
        jdbc.update("update equipment_catalog_state set revision = revision + 1 where id = 1", Map.of());
    }

    /** Sperrt den Katalog für Import und Pflege (eine Änderung zur Zeit). */
    public void lock() {
        jdbc.query("select id from equipment_catalog_state where id = 1 for update", Map.of(), rs -> {});
    }

    // --- Gerätetypen ---

    public record TypeRow(
        String id,
        long version,
        int position,
        String kindId,
        String nameDe,
        String nameEn,
        List<String> libraryEquipment,
        String weightKind,
        BigDecimal weightMin,
        BigDecimal weightMax,
        BigDecimal weightStep,
        String adjustments,
        String synonyms,
        boolean active,
        Instant curatedAt,
        int required,
        int optional,
        int models
    ) {}

    private static final String TYPE_SELECT = """
        select t.id, t.version, t.position, t.kind_id, t.name_de, t.name_en, t.library_equipment, t.weight_kind, t.weight_min, t.weight_max,
          t.weight_step, t.adjustments::text as adjustments, t.synonyms::text as synonyms, t.active, t.curated_at,
          (select count(*) from device_type_exercise d where d.device_type_id = t.id and d.role = 'required') as required,
          (select count(*) from device_type_exercise d where d.device_type_id = t.id and d.role = 'optional') as optional,
          (select count(*) from equipment_model m where m.device_type_id = t.id) as models
        from device_type t""";

    private static TypeRow type(ResultSet rs, int i) throws SQLException {
        String library = rs.getString("library_equipment");
        Timestamp curated = rs.getTimestamp("curated_at");
        return new TypeRow(
            rs.getString("id"),
            rs.getLong("version"),
            rs.getInt("position"),
            rs.getString("kind_id"),
            rs.getString("name_de"),
            rs.getString("name_en"),
            library.isEmpty() ? List.of() : List.of(library.split(",")),
            rs.getString("weight_kind"),
            rs.getBigDecimal("weight_min"),
            rs.getBigDecimal("weight_max"),
            rs.getBigDecimal("weight_step"),
            rs.getString("adjustments"),
            rs.getString("synonyms"),
            rs.getBoolean("active"),
            curated == null ? null : curated.toInstant(),
            rs.getInt("required"),
            rs.getInt("optional"),
            rs.getInt("models")
        );
    }

    /** Alle Typen in der Reihenfolge der Datei; {@code activeOnly} für den Spiegel. */
    public List<TypeRow> types(boolean activeOnly) {
        return jdbc.query(TYPE_SELECT + (activeOnly ? " where t.active" : "") + " order by t.position, t.id", Map.of(), EquipmentCatalogStore::type);
    }

    public Optional<TypeRow> type(String id) {
        return jdbc.query(TYPE_SELECT + " where t.id = :id", new MapSqlParameterSource("id", id), EquipmentCatalogStore::type).stream().findFirst();
    }

    /** Ändert die pflegbaren Angaben; nur mit passendem Stand. Danach gilt der Typ als von der Administration gepflegt. */
    public boolean updateType(
        String id,
        long version,
        String nameDe,
        String nameEn,
        String libraryEquipment,
        String weightKind,
        BigDecimal weightMin,
        BigDecimal weightMax,
        BigDecimal weightStep,
        String synonyms,
        boolean active,
        Instant now
    ) {
        return jdbc.update(
            """
            update device_type set version = version + 1, updated_at = :now, curated_at = :now, name_de = :nameDe, name_en = :nameEn,
              library_equipment = :library, weight_kind = :weightKind, weight_min = :min, weight_max = :max, weight_step = :step,
              synonyms = cast(:synonyms as jsonb), active = :active
            where id = :id and version = :version""",
            new MapSqlParameterSource()
                .addValue("id", id)
                .addValue("version", version)
                .addValue("now", Timestamp.from(now))
                .addValue("nameDe", nameDe)
                .addValue("nameEn", nameEn)
                .addValue("library", libraryEquipment)
                .addValue("weightKind", weightKind)
                .addValue("min", weightMin, java.sql.Types.NUMERIC)
                .addValue("max", weightMax, java.sql.Types.NUMERIC)
                .addValue("step", weightStep, java.sql.Types.NUMERIC)
                .addValue("synonyms", synonyms)
                .addValue("active", active)
        ) == 1;
    }

    // --- Zuordnung ---

    public record AssignmentRow(String deviceTypeId, UUID exerciseId, String role, String origin) {}

    /** Zuordnung aktiver Typen (Spiegel) bzw. eines Typs, nach Typ und Übung. */
    public List<AssignmentRow> assignments(String deviceTypeId) {
        MapSqlParameterSource params = new MapSqlParameterSource("type", deviceTypeId);
        return jdbc.query(
            """
            select d.device_type_id, d.exercise_id, d.role, d.origin from device_type_exercise d join device_type t on t.id = d.device_type_id
            where (cast(:type as varchar) is null and t.active and d.role <> 'removed') or d.device_type_id = :type
            order by d.device_type_id, d.exercise_id""",
            params,
            (rs, i) -> new AssignmentRow(rs.getString(1), rs.getObject(2, UUID.class), rs.getString(3), rs.getString(4))
        );
    }

    /** Wirksame Rolle ({@code required} oder {@code optional}); leer ohne Zeile oder für eine entfernte. */
    public Optional<String> assignment(String deviceTypeId, UUID exerciseId) {
        return jdbc
            .queryForList(
                "select role from device_type_exercise where device_type_id = :type and exercise_id = :exercise and role <> 'removed'",
                new MapSqlParameterSource("type", deviceTypeId).addValue("exercise", exerciseId),
                String.class
            )
            .stream()
            .findFirst();
    }

    /**
     * Setzt eine Zuordnung der Administration. {@code role} leer entfernt sie: als Zeile {@code removed}, damit der
     * Dateiimport sie nicht wieder anlegt; gab es keine Zeile, bleibt es dabei.
     */
    public void setAssignment(String deviceTypeId, UUID exerciseId, String role, Instant now) {
        MapSqlParameterSource params = new MapSqlParameterSource("type", deviceTypeId)
            .addValue("exercise", exerciseId)
            .addValue("role", role)
            .addValue("now", Timestamp.from(now));
        if (role == null) {
            jdbc.update(
                "update device_type_exercise set role = 'removed', origin = 'admin', updated_at = :now where device_type_id = :type and exercise_id = :exercise",
                params
            );
            return;
        }
        jdbc.update(
            """
            insert into device_type_exercise (device_type_id, exercise_id, role, origin, updated_at) values (:type, :exercise, :role, 'admin', :now)
            on conflict (device_type_id, exercise_id) do update set role = :role, origin = 'admin', updated_at = :now""",
            params
        );
    }

    // --- Wirkung ---

    /** Aktive Gyms mit einem verfügbaren Gerät eines dieser Typen. */
    public List<UUID> gymsWithAvailableTypes(Collection<String> deviceTypeIds) {
        if (deviceTypeIds.isEmpty()) {
            return List.of();
        }
        return jdbc.queryForList(
            """
            select distinct ge.gym_id from gym_equipment ge join equipment_model m on m.id = ge.equipment_model_id join gym g on g.id = ge.gym_id
            where m.device_type_id in (:types) and ge.status = 'available' and g.status = 'active' order by 1""",
            new MapSqlParameterSource("types", deviceTypeIds),
            UUID.class
        );
    }

    /**
     * Gyms, in denen sich die Übung durch eine notwendige Zuordnung zum Typ ändert: {@code adding} = Gyms mit verfügbarem
     * Gerät des Typs, in denen sie noch nicht ausführbar ist; sonst Gyms, in denen sie über ein solches Gerät ausführbar
     * ist (sie kann dort wegfallen, wenn kein anderes Gerät sie trägt).
     */
    public List<UUID> gymsChangedBy(String deviceTypeId, UUID exerciseId, boolean adding) {
        String sql = adding
            ? """
            select distinct ge.gym_id from gym_equipment ge join equipment_model m on m.id = ge.equipment_model_id join gym g on g.id = ge.gym_id
            where m.device_type_id = :type and ge.status = 'available' and g.status = 'active'
              and not exists (select 1 from gym_executable_exercise x where x.gym_id = ge.gym_id and x.exercise_id = :exercise)
            order by 1"""
            : """
            select distinct ge.gym_id from gym_equipment ge join equipment_model m on m.id = ge.equipment_model_id
            join gym_executable_exercise x on x.gym_id = ge.gym_id and x.exercise_id = :exercise and ge.id = any (x.equipment_ids)
            where m.device_type_id = :type order by 1""";
        return jdbc.queryForList(sql, new MapSqlParameterSource("type", deviceTypeId).addValue("exercise", exerciseId), UUID.class);
    }

    /** Personen, deren festes Gym, Favorit oder Anbieter eines dieser Gyms ist (nur als Anzahl). */
    public long athletesOf(Collection<UUID> gymIds) {
        if (gymIds.isEmpty()) {
            return 0;
        }
        Long count = jdbc.queryForObject(
            """
            select count(distinct p.owner_id) from user_gym_preference p
            where p.home_gym_id in (:gyms)
               or exists (select 1 from user_gym_favorite f where f.preference_id = p.id and f.gym_id in (:gyms))
               or p.provider_id in (select g.provider_id from gym g where g.id in (:gyms) and g.provider_id is not null)""",
            new MapSqlParameterSource("gyms", gymIds),
            Long.class
        );
        return count == null ? 0 : count;
    }

    // --- Hersteller ---

    public record ManufacturerRow(
        UUID id,
        long version,
        String slug,
        String name,
        String country,
        String website,
        String wikidataId,
        String source,
        String aliases,
        boolean active,
        Instant curatedAt,
        long models
    ) {}

    private static ManufacturerRow manufacturer(ResultSet rs, int i) throws SQLException {
        Timestamp curated = rs.getTimestamp("curated_at");
        return new ManufacturerRow(
            rs.getObject("id", UUID.class),
            rs.getLong("version"),
            rs.getString("slug"),
            rs.getString("name"),
            rs.getString("country"),
            rs.getString("website"),
            rs.getString("wikidata_id"),
            rs.getString("source"),
            rs.getString("aliases"),
            rs.getBoolean("active"),
            curated == null ? null : curated.toInstant(),
            rs.getLong("models")
        );
    }

    private static final String MANUFACTURER_SELECT = """
        select f.id, f.version, f.slug, f.name, f.country, f.website, f.wikidata_id, f.source, f.aliases::text as aliases, f.active, f.curated_at,
          (select count(*) from equipment_model m where m.manufacturer_id = f.id) as models
        from manufacturer f""";

    public List<ManufacturerRow> manufacturers(String normalizedQuery, int limit) {
        return jdbc.query(
            MANUFACTURER_SELECT + " where :q = '' or f.search_name like '%' || :q || '%' order by f.search_name limit :limit",
            new MapSqlParameterSource("q", normalizedQuery).addValue("limit", limit),
            EquipmentCatalogStore::manufacturer
        );
    }

    public Optional<ManufacturerRow> manufacturer(UUID id) {
        return jdbc.query(MANUFACTURER_SELECT + " where f.id = :id", new MapSqlParameterSource("id", id), EquipmentCatalogStore::manufacturer).stream().findFirst();
    }

    public boolean nameTaken(String searchName, UUID except) {
        Boolean taken = jdbc.queryForObject(
            "select exists (select 1 from manufacturer where search_name = :name and (cast(:except as uuid) is null or id <> :except))",
            new MapSqlParameterSource("name", searchName).addValue("except", except),
            Boolean.class
        );
        return Boolean.TRUE.equals(taken);
    }

    public void createManufacturer(UUID id, String name, String searchName, String country, String website, Instant now) {
        jdbc.update(
            """
            insert into manufacturer (id, version, created_at, updated_at, name, search_name, country, website, source, aliases, active, curated_at)
            values (:id, 0, :now, :now, :name, :search, :country, :website, 'admin', '[]', true, :now)""",
            new MapSqlParameterSource()
                .addValue("id", id)
                .addValue("name", name)
                .addValue("search", searchName)
                .addValue("country", country)
                .addValue("website", website)
                .addValue("now", Timestamp.from(now))
        );
    }

    public boolean updateManufacturer(UUID id, long version, String name, String searchName, String country, String website, boolean active, Instant now) {
        return jdbc.update(
            """
            update manufacturer set version = version + 1, updated_at = :now, curated_at = :now, name = :name, search_name = :search,
              country = :country, website = :website, active = :active
            where id = :id and version = :version""",
            new MapSqlParameterSource()
                .addValue("id", id)
                .addValue("version", version)
                .addValue("name", name)
                .addValue("search", searchName)
                .addValue("country", country)
                .addValue("website", website)
                .addValue("active", active)
                .addValue("now", Timestamp.from(now))
        ) == 1;
    }

    // --- Prüfpunkte für Typ und Hersteller ---

    public record SuggestionRow(
        UUID id,
        String kind,
        Instant createdAt,
        UUID modelId,
        String modelName,
        String modelText,
        String manufacturerText,
        String kindId,
        String suggestedDeviceTypeId,
        UUID suggestedManufacturerId,
        long gyms
    ) {}

    private static final String SUGGESTION_SELECT = """
        select r.id, r.kind, r.created_at, m.id as model_id, m.name, m.model_text, m.manufacturer_text, m.type_id, r.suggested_device_type_id,
          r.suggested_manufacturer_id, (select count(distinct ge.gym_id) from gym_equipment ge where ge.equipment_model_id = m.id) as gyms
        from catalog_review_item r join equipment_model m on m.id = r.equipment_model_id""";

    private static SuggestionRow suggestion(ResultSet rs, int i) throws SQLException {
        return new SuggestionRow(
            rs.getObject("id", UUID.class),
            rs.getString("kind"),
            rs.getTimestamp("created_at").toInstant(),
            rs.getObject("model_id", UUID.class),
            rs.getString("name"),
            rs.getString("model_text"),
            rs.getString("manufacturer_text"),
            rs.getString("type_id"),
            rs.getString("suggested_device_type_id"),
            rs.getObject("suggested_manufacturer_id", UUID.class),
            rs.getLong("gyms")
        );
    }

    /** Offene Vorschläge für Gerätetyp und Hersteller, meistgenutzte Datensätze zuerst. */
    public List<SuggestionRow> openSuggestions(int limit) {
        return jdbc.query(
            SUGGESTION_SELECT + " where r.status = 'open' and r.kind in ('unknown-type', 'unknown-manufacturer') order by gyms desc, r.created_at, r.id limit :limit",
            new MapSqlParameterSource("limit", limit),
            EquipmentCatalogStore::suggestion
        );
    }

    public Optional<SuggestionRow> openSuggestion(UUID id) {
        return jdbc
            .query(
                SUGGESTION_SELECT + " where r.id = :id and r.status = 'open' and r.kind in ('unknown-type', 'unknown-manufacturer') for update of r",
                new MapSqlParameterSource("id", id),
                EquipmentCatalogStore::suggestion
            )
            .stream()
            .findFirst();
    }

    public long countOpenSuggestions() {
        Long count = jdbc.queryForObject(
            "select count(*) from catalog_review_item where status = 'open' and kind in ('unknown-type', 'unknown-manufacturer')",
            Map.of(),
            Long.class
        );
        return count == null ? 0 : count;
    }

    public void closeSuggestion(UUID id, String status, Instant now) {
        jdbc.update(
            "update catalog_review_item set status = :status, closed_at = :now where id = :id and status = 'open'",
            new MapSqlParameterSource("id", id).addValue("status", status).addValue("now", Timestamp.from(now))
        );
    }

    public record ModelForType(UUID id, String typeId, String name, String modelText) {}

    /** Gerätedatensätze ohne feinen Typ und ohne offenen Typ-Vorschlag (Vorschlagslauf). */
    public List<ModelForType> modelsWithoutDeviceType(int limit) {
        return jdbc.query(
            """
            select m.id, m.type_id, m.name, m.model_text from equipment_model m
            where m.device_type_id is null and m.review_status not in ('discarded', 'merged')
              and not exists (select 1 from catalog_review_item r where r.equipment_model_id = m.id and r.kind = 'unknown-type' and r.status in ('open', 'dismissed'))
            order by m.created_at, m.id limit :limit""",
            new MapSqlParameterSource("limit", limit),
            (rs, i) -> new ModelForType(rs.getObject(1, UUID.class), rs.getString(2), rs.getString(3), rs.getString(4))
        );
    }

    public void suggestDeviceType(UUID modelId, String deviceTypeId, Instant now) {
        jdbc.update(
            """
            insert into catalog_review_item (id, created_at, kind, equipment_model_id, suggested_device_type_id, status)
            values (:id, :now, 'unknown-type', :model, :type, 'open') on conflict do nothing""",
            new MapSqlParameterSource()
                .addValue("id", UUID.randomUUID())
                .addValue("now", Timestamp.from(now))
                .addValue("model", modelId)
                .addValue("type", deviceTypeId)
        );
    }

    /** Setzt den feinen Gerätetyp eines Datensatzes (neue Version, damit Clients den Stand holen). */
    public void assignDeviceType(UUID modelId, String deviceTypeId, Instant now) {
        jdbc.update(
            "update equipment_model set device_type_id = :type, version = version + 1, updated_at = :now where id = :id",
            new MapSqlParameterSource("id", modelId).addValue("type", deviceTypeId).addValue("now", Timestamp.from(now))
        );
    }

    /**
     * Hebt die Sperre eines Herstellermodells mit bisher unbekanntem Gerätetyp auf (#133, FA-HERST-05): grobe Art aus dem
     * freigegebenen Typ, danach geprüft und in der Gerätesuche. Ohne Sperre ändert sich nichts.
     */
    public void releaseHold(UUID modelId, String kindId, Instant now) {
        jdbc.update(
            """
            update equipment_model set catalog_hold = false, review_status = 'reviewed', type_id = :kind, version = version + 1, updated_at = :now
            where id = :id and catalog_hold""",
            new MapSqlParameterSource("id", modelId).addValue("kind", kindId).addValue("now", Timestamp.from(now))
        );
    }

    public void assignManufacturer(UUID modelId, UUID manufacturerId) {
        jdbc.update(
            "update equipment_model set manufacturer_id = :manufacturer where id = :id",
            new MapSqlParameterSource("id", modelId).addValue("manufacturer", manufacturerId)
        );
    }

    // --- Importe der Administration ---

    public record ImportRow(UUID id, String kind, String status, String dataVersion, Instant previewedAt, Instant executedAt, String preview, String result) {}

    public void insertImport(UUID id, String kind, String dataVersion, String sha256, byte[] content, String preview, Instant now) {
        jdbc.update(
            """
            insert into equipment_catalog_import (id, kind, status, data_version, sha256, content, previewed_at, preview)
            values (:id, :kind, 'previewed', :version, :sha, :content, :now, cast(:preview as jsonb))""",
            new MapSqlParameterSource()
                .addValue("id", id)
                .addValue("kind", kind)
                .addValue("version", dataVersion)
                .addValue("sha", sha256)
                .addValue("content", content)
                .addValue("now", Timestamp.from(now))
                .addValue("preview", preview)
        );
    }

    private static ImportRow importRow(ResultSet rs, int i) throws SQLException {
        Timestamp executed = rs.getTimestamp("executed_at");
        return new ImportRow(
            rs.getObject("id", UUID.class),
            rs.getString("kind"),
            rs.getString("status"),
            rs.getString("data_version"),
            rs.getTimestamp("previewed_at").toInstant(),
            executed == null ? null : executed.toInstant(),
            rs.getString("preview"),
            rs.getString("result")
        );
    }

    private static final String IMPORT_SELECT = "select id, kind, status, data_version, previewed_at, executed_at, preview::text as preview, result::text as result from equipment_catalog_import";

    public Optional<ImportRow> findImport(UUID id) {
        return jdbc.query(IMPORT_SELECT + " where id = :id", new MapSqlParameterSource("id", id), EquipmentCatalogStore::importRow).stream().findFirst();
    }

    public List<ImportRow> recentImports(int limit) {
        return jdbc.query(IMPORT_SELECT + " order by previewed_at desc, id limit :limit", new MapSqlParameterSource("limit", limit), EquipmentCatalogStore::importRow);
    }

    /** Inhalt einer offenen Vorschau, gesperrt bis zum Ende der Transaktion. */
    public Optional<byte[]> lockPreviewContent(UUID id) {
        return jdbc
            .query(
                "select content from equipment_catalog_import where id = :id and status = 'previewed' for update",
                new MapSqlParameterSource("id", id),
                (rs, i) -> rs.getBytes(1)
            )
            .stream()
            .findFirst();
    }

    public void markExecuted(UUID id, String result, Instant now) {
        jdbc.update(
            "update equipment_catalog_import set status = 'executed', executed_at = :now, result = cast(:result as jsonb), content = null where id = :id",
            new MapSqlParameterSource("id", id).addValue("result", result).addValue("now", Timestamp.from(now))
        );
    }

    public boolean discardImport(UUID id) {
        return jdbc.update(
            "update equipment_catalog_import set status = 'discarded', content = null where id = :id and status = 'previewed'",
            new MapSqlParameterSource("id", id)
        ) == 1;
    }

    // --- Gyms und Hersteller (#134) ---

    /** Hersteller eines Gyms in ihrer Reihenfolge. */
    public Map<UUID, Integer> gymManufacturers(UUID gymId) {
        Map<UUID, Integer> result = new LinkedHashMap<>();
        jdbc.query(
            "select manufacturer_id, position from gym_manufacturer where gym_id = :gym order by position",
            new MapSqlParameterSource("gym", gymId),
            rs -> {
                result.put(rs.getObject(1, UUID.class), rs.getInt(2));
            }
        );
        return result;
    }

    /** Hängt die Hersteller eines Gyms beim Zusammenführen um; doppelte fallen weg, das Ziel behält seine Reihenfolge. */
    public long reassignGymManufacturers(UUID fromGymId, UUID toGymId) {
        int moved = jdbc.update(
            """
            insert into gym_manufacturer (gym_id, manufacturer_id, position, created_at)
            select :to, f.manufacturer_id, f.position + coalesce((select max(position) from gym_manufacturer where gym_id = :to), 0), f.created_at
            from gym_manufacturer f where f.gym_id = :from
            on conflict (gym_id, manufacturer_id) do nothing""",
            new MapSqlParameterSource("from", fromGymId).addValue("to", toGymId)
        );
        jdbc.update("delete from gym_manufacturer where gym_id = :from", new MapSqlParameterSource("from", fromGymId));
        return moved;
    }

    // --- Gym bestücken (#135) ---

    /** Hersteller für die Auswahl beim Einrichten: Name, Zahl wählbarer Modelle, Zahl der Gyms mit diesem Hersteller. */
    public record ManufacturerChoice(UUID id, String name, long models, long gyms) {}

    private static final String CHOICE_SELECT = """
        select f.id, f.name,
          (select count(*) from equipment_model m where m.manufacturer_id = f.id and not m.catalog_hold and m.review_status not in ('discarded', 'merged')) as models,
          (select count(*) from gym_manufacturer gm where gm.manufacturer_id = f.id) as gyms
        from manufacturer f""";

    private static ManufacturerChoice choice(ResultSet rs, int i) throws SQLException {
        return new ManufacturerChoice(rs.getObject("id", UUID.class), rs.getString("name"), rs.getLong("models"), rs.getLong("gyms"));
    }

    /** Zugewiesene Hersteller eines Gyms in ihrer Reihenfolge (auch abgeschaltete, damit die Zuweisung sichtbar bleibt). */
    public List<ManufacturerChoice> assignedManufacturers(UUID gymId) {
        return jdbc.query(
            CHOICE_SELECT + " join gym_manufacturer a on a.manufacturer_id = f.id and a.gym_id = :gym order by a.position, f.name",
            new MapSqlParameterSource("gym", gymId),
            EquipmentCatalogStore::choice
        );
    }

    /** Hersteller der anderen Gyms desselben Anbieters, die häufigsten zuerst. */
    public List<ManufacturerChoice> providerManufacturers(UUID providerId, UUID exceptGymId, int limit) {
        return jdbc.query(
            CHOICE_SELECT +
            """
             where f.active and f.id in (select gm.manufacturer_id from gym_manufacturer gm join gym g on g.id = gm.gym_id
               where g.provider_id = :provider and g.id <> :gym and g.status = 'active')
            order by (select count(*) from gym_manufacturer gm join gym g on g.id = gm.gym_id
               where gm.manufacturer_id = f.id and g.provider_id = :provider) desc, f.name limit :limit""",
            new MapSqlParameterSource("provider", providerId).addValue("gym", exceptGymId).addValue("limit", limit),
            EquipmentCatalogStore::choice
        );
    }

    /** Häufige Hersteller (in den meisten Gyms, dann mit den meisten Modellen). */
    public List<ManufacturerChoice> frequentManufacturers(int limit) {
        return jdbc.query(
            "select * from (" + CHOICE_SELECT + " where f.active) c order by c.gyms desc, c.models desc, c.name limit :limit",
            new MapSqlParameterSource("limit", limit),
            EquipmentCatalogStore::choice
        );
    }

    /** Vorhandene, aktive Hersteller aus {@code ids}. */
    public Set<UUID> activeManufacturers(Collection<UUID> ids) {
        if (ids.isEmpty()) {
            return Set.of();
        }
        return new HashSet<>(jdbc.queryForList("select id from manufacturer where active and id in (:ids)", new MapSqlParameterSource("ids", ids), UUID.class));
    }

    /** Ersetzt die Hersteller eines Gyms (Reihenfolge wie angegeben). */
    public void replaceGymManufacturers(UUID gymId, List<UUID> manufacturerIds, Instant now) {
        MapSqlParameterSource gym = new MapSqlParameterSource("gym", gymId);
        if (manufacturerIds.isEmpty()) {
            jdbc.update("delete from gym_manufacturer where gym_id = :gym", gym);
            return;
        }
        jdbc.update("delete from gym_manufacturer where gym_id = :gym and manufacturer_id not in (:ids)", gym.addValue("ids", manufacturerIds));
        int position = 0;
        for (UUID id : manufacturerIds) {
            jdbc.update(
                """
                insert into gym_manufacturer (gym_id, manufacturer_id, position, created_at) values (:gym, :manufacturer, :position, :now)
                on conflict (gym_id, manufacturer_id) do update set position = :position""",
                new MapSqlParameterSource("gym", gymId).addValue("manufacturer", id).addValue("position", ++position).addValue("now", Timestamp.from(now))
            );
        }
    }

    /** Wählbares Modell eines Herstellers für die Abhakliste, nur mit den nötigen Feldern. */
    public record ManufacturerModelRow(
        UUID id,
        long version,
        String name,
        String typeId,
        String deviceTypeId,
        String modelText,
        String productLine,
        String weightKind,
        java.math.BigDecimal weightMin,
        java.math.BigDecimal weightMax,
        java.math.BigDecimal weightStep,
        String status,
        UUID sourceId,
        java.time.LocalDate sourceAsOf,
        List<UUID> exerciseIds
    ) {}

    /** Wählbare Modelle eines Herstellers (ohne zurückgehaltene, verworfene und zusammengeführte), nach Name. */
    public List<ManufacturerModelRow> manufacturerModels(UUID manufacturerId, int limit) {
        return jdbc.query(
            """
            select m.id, m.version, m.name, m.type_id, m.device_type_id, m.model_text, m.product_line, m.weight_kind, m.weight_min, m.weight_max,
              m.weight_step, m.status, m.source_id, m.source_as_of,
              array(select e.exercise_id from equipment_model_exercise e where e.equipment_model_id = m.id order by e.exercise_id) as exercise_ids
            from equipment_model m
            where m.manufacturer_id = :manufacturer and not m.catalog_hold and m.review_status not in ('discarded', 'merged')
            order by m.status, m.name, m.id limit :limit""",
            new MapSqlParameterSource("manufacturer", manufacturerId).addValue("limit", limit),
            (rs, i) -> {
                java.sql.Date asOf = rs.getDate("source_as_of");
                List<UUID> exercises = new java.util.ArrayList<>();
                for (Object value : (Object[]) rs.getArray("exercise_ids").getArray()) {
                    exercises.add((UUID) value);
                }
                return new ManufacturerModelRow(
                    rs.getObject("id", UUID.class),
                    rs.getLong("version"),
                    rs.getString("name"),
                    rs.getString("type_id"),
                    rs.getString("device_type_id"),
                    rs.getString("model_text"),
                    rs.getString("product_line"),
                    rs.getString("weight_kind"),
                    rs.getBigDecimal("weight_min"),
                    rs.getBigDecimal("weight_max"),
                    rs.getBigDecimal("weight_step"),
                    rs.getString("status"),
                    rs.getObject("source_id", UUID.class),
                    asOf == null ? null : asOf.toLocalDate(),
                    List.copyOf(exercises)
                );
            }
        );
    }

    /** Gym-Vorlage mit ihren Zeilen. */
    public record TemplateRow(String id, long version, int position, String nameDe, String nameEn, String descriptionDe, String descriptionEn, boolean active, Instant curatedAt, List<TemplateItemRow> items) {}

    public record TemplateItemRow(String deviceTypeId, int quantity, String areaDe, String areaEn) {}

    /** Vorlagen nach Position; {@code activeOnly} nur aktive und nur Zeilen mit aktivem Typ. */
    public List<TemplateRow> templates(boolean activeOnly) {
        Map<String, List<TemplateItemRow>> items = new LinkedHashMap<>();
        jdbc.query(
            """
            select i.template_id, i.device_type_id, i.quantity, i.area_de, i.area_en from gym_template_item i join device_type t on t.id = i.device_type_id
            where not :activeOnly or t.active order by i.template_id, i.position""",
            new MapSqlParameterSource("activeOnly", activeOnly),
            rs -> {
                items
                    .computeIfAbsent(rs.getString(1), key -> new java.util.ArrayList<>())
                    .add(new TemplateItemRow(rs.getString(2), rs.getInt(3), rs.getString(4), rs.getString(5)));
            }
        );
        return jdbc.query(
            "select id, version, position, name_de, name_en, description_de, description_en, active, curated_at from gym_template where not :activeOnly or active order by position, id",
            new MapSqlParameterSource("activeOnly", activeOnly),
            (rs, i) -> {
                Timestamp curated = rs.getTimestamp("curated_at");
                String id = rs.getString("id");
                return new TemplateRow(
                    id,
                    rs.getLong("version"),
                    rs.getInt("position"),
                    rs.getString("name_de"),
                    rs.getString("name_en"),
                    rs.getString("description_de"),
                    rs.getString("description_en"),
                    rs.getBoolean("active"),
                    curated == null ? null : curated.toInstant(),
                    List.copyOf(items.getOrDefault(id, List.of()))
                );
            }
        );
    }

    /** Schaltet eine Vorlage an oder ab (Administration); danach lässt der Dateiimport sie stehen. */
    public boolean setTemplateActive(String id, long version, boolean active, Instant now) {
        return jdbc.update(
            "update gym_template set active = :active, curated_at = :now, version = version + 1, updated_at = :now where id = :id and version = :version",
            new MapSqlParameterSource("id", id).addValue("version", version).addValue("active", active).addValue("now", Timestamp.from(now))
        ) == 1;
    }
}
