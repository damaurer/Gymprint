package app.gymprint.gym.repository;

import java.math.BigDecimal;
import java.sql.Date;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.sql.Types;
import java.time.Instant;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Collection;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Repository;
import tools.jackson.databind.json.JsonMapper;

/**
 * Abfragen der Herstellerabfrage (#133, ADR 0105): Quellen mit Zeitplan, Pause und hochgeladener Datei, Läufe mit
 * Zählern, Abgleich der Gerätedatensätze einer Quelle, Weitergabe an die Gym-Geräte und Prüfpunkte. JDBC wie
 * {@link EquipmentCatalogStore}, weil der Abgleich Sammelabfragen braucht und die Herstellerspalten am Datensatz nur hier
 * geschrieben werden. Personenbezogene Daten kommen nicht vor.
 */
@Repository
public class ManufacturerSourceStore {

    private static final JsonMapper JSON = JsonMapper.builder().build();

    private final NamedParameterJdbcTemplate jdbc;

    public ManufacturerSourceStore(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    // --- Quellen ---

    public record SourceRow(
        UUID id,
        long version,
        Instant createdAt,
        UUID manufacturerId,
        String manufacturerName,
        String kind,
        String address,
        String credentialRef,
        String adapter,
        Integer intervalDays,
        String licenseRef,
        String attribution,
        String columnMapping,
        String state,
        Instant endedAt,
        Instant lastRunAt,
        String lastResult,
        String checksum,
        Instant nextRunAt,
        int consecutiveFailures,
        Instant pausedAt,
        String pendingSha256,
        LocalDate pendingDataAsOf,
        Instant pendingUploadedAt,
        String trialSha256
    ) {}

    private static final String SOURCE_SELECT = """
        select s.id, s.version, s.created_at, s.manufacturer_id, m.name as manufacturer_name, s.kind, s.address, s.credential_ref, s.adapter,
          s.interval_days, s.license_ref, s.attribution, s.column_mapping::text as column_mapping, s.state, s.ended_at, s.last_run_at, s.last_result,
          s.checksum, s.next_run_at, s.consecutive_failures, s.paused_at, s.pending_sha256, s.pending_data_as_of, s.pending_uploaded_at, s.trial_sha256
        from manufacturer_source s join manufacturer m on m.id = s.manufacturer_id""";

    private static SourceRow source(ResultSet rs, int i) throws SQLException {
        Date asOf = rs.getDate("pending_data_as_of");
        return new SourceRow(
            rs.getObject("id", UUID.class),
            rs.getLong("version"),
            instant(rs, "created_at"),
            rs.getObject("manufacturer_id", UUID.class),
            rs.getString("manufacturer_name"),
            rs.getString("kind"),
            rs.getString("address"),
            rs.getString("credential_ref"),
            rs.getString("adapter"),
            (Integer) rs.getObject("interval_days"),
            rs.getString("license_ref"),
            rs.getString("attribution"),
            rs.getString("column_mapping"),
            rs.getString("state"),
            instant(rs, "ended_at"),
            instant(rs, "last_run_at"),
            rs.getString("last_result"),
            rs.getString("checksum"),
            instant(rs, "next_run_at"),
            rs.getInt("consecutive_failures"),
            instant(rs, "paused_at"),
            rs.getString("pending_sha256"),
            asOf == null ? null : asOf.toLocalDate(),
            instant(rs, "pending_uploaded_at"),
            rs.getString("trial_sha256")
        );
    }

    public List<SourceRow> sources() {
        return jdbc.query(SOURCE_SELECT + " order by m.name, s.created_at, s.id", Map.of(), ManufacturerSourceStore::source);
    }

    public Optional<SourceRow> source(UUID id) {
        return jdbc.query(SOURCE_SELECT + " where s.id = :id", new MapSqlParameterSource("id", id), ManufacturerSourceStore::source).stream().findFirst();
    }

    /** Sperrt die Quelle bis zum Ende der Transaktion (ein Lauf je Quelle zur Zeit). */
    public Optional<SourceRow> lock(UUID id) {
        return jdbc.query(SOURCE_SELECT + " where s.id = :id for update of s", new MapSqlParameterSource("id", id), ManufacturerSourceStore::source).stream().findFirst();
    }

    /** Aktive, nicht pausierte Quellen, deren nächster Lauf fällig ist. */
    public List<UUID> dueSources(Instant now, int limit) {
        return jdbc.queryForList(
            """
            select id from manufacturer_source where state = 'active' and paused_at is null and (next_run_at is null or next_run_at <= :now)
            order by next_run_at nulls first, id limit :limit""",
            new MapSqlParameterSource("now", Timestamp.from(now)).addValue("limit", limit),
            UUID.class
        );
    }

    public void insertSource(
        UUID id,
        UUID manufacturerId,
        String kind,
        String address,
        String credentialRef,
        String adapter,
        int intervalDays,
        String licenseRef,
        String attribution,
        String columnMapping,
        Instant now
    ) {
        jdbc.update(
            """
            insert into manufacturer_source (id, version, created_at, updated_at, manufacturer_id, kind, address, credential_ref, adapter, interval_days,
              license_ref, attribution, column_mapping, state)
            values (:id, 0, :now, :now, :manufacturer, :kind, :address, :credential, :adapter, :interval, :license, :attribution, cast(:mapping as jsonb), 'inactive')""",
            new MapSqlParameterSource()
                .addValue("id", id)
                .addValue("manufacturer", manufacturerId)
                .addValue("kind", kind)
                .addValue("address", address)
                .addValue("credential", credentialRef)
                .addValue("adapter", adapter)
                .addValue("interval", intervalDays)
                .addValue("license", licenseRef)
                .addValue("attribution", attribution)
                .addValue("mapping", columnMapping)
                .addValue("now", Timestamp.from(now))
        );
    }

    /** Ändert Angaben der Quelle; eine neue Adresse oder Spaltenzuordnung verlangt einen neuen Probelauf. */
    public boolean updateSource(
        UUID id,
        long version,
        String address,
        String credentialRef,
        int intervalDays,
        String licenseRef,
        String attribution,
        String columnMapping,
        boolean resetTrial,
        Instant now
    ) {
        return (
            jdbc.update(
                """
                update manufacturer_source set version = version + 1, updated_at = :now, address = :address, credential_ref = :credential,
                  interval_days = :interval, license_ref = :license, attribution = :attribution, column_mapping = cast(:mapping as jsonb),
                  trial_sha256 = case when :reset then null else trial_sha256 end
                where id = :id and version = :version and state <> 'ended'""",
                new MapSqlParameterSource()
                    .addValue("id", id)
                    .addValue("version", version)
                    .addValue("address", address)
                    .addValue("credential", credentialRef)
                    .addValue("interval", intervalDays)
                    .addValue("license", licenseRef)
                    .addValue("attribution", attribution)
                    .addValue("mapping", columnMapping)
                    .addValue("reset", resetTrial)
                    .addValue("now", Timestamp.from(now))
            ) ==
            1
        );
    }

    /** Neue Datei einer Datei-Quelle; der regelmäßige Lauf übernimmt sie, sobald die Quelle aktiv ist. */
    public void setPending(UUID id, byte[] content, String sha256, LocalDate dataAsOf, Instant now) {
        jdbc.update(
            """
            update manufacturer_source set version = version + 1, updated_at = :now, pending_content = :content, pending_sha256 = :sha,
              pending_data_as_of = :asOf, pending_uploaded_at = :now where id = :id""",
            new MapSqlParameterSource()
                .addValue("id", id)
                .addValue("content", content)
                .addValue("sha", sha256)
                .addValue("asOf", Date.valueOf(dataAsOf))
                .addValue("now", Timestamp.from(now))
        );
    }

    public Optional<byte[]> pendingContent(UUID id) {
        return jdbc
            .query("select pending_content from manufacturer_source where id = :id and pending_content is not null", new MapSqlParameterSource("id", id), (rs, i) -> rs.getBytes(1))
            .stream()
            .findFirst();
    }

    /** Merkt den bestandenen Probelauf (Prüfsumme der geprüften Daten). */
    public void markTrial(UUID id, String sha256) {
        jdbc.update("update manufacturer_source set trial_sha256 = :sha where id = :id", new MapSqlParameterSource("id", id).addValue("sha", sha256));
    }

    public void changeState(UUID id, String state, Instant nextRunAt, Instant now) {
        jdbc.update(
            """
            update manufacturer_source set version = version + 1, updated_at = :now, state = :state, next_run_at = :next,
              paused_at = null, consecutive_failures = 0 where id = :id""",
            new MapSqlParameterSource().addValue("id", id).addValue("state", state).addValue("next", ts(nextRunAt)).addValue("now", Timestamp.from(now))
        );
    }

    public void pause(UUID id, Instant now) {
        jdbc.update(
            "update manufacturer_source set version = version + 1, updated_at = :now, paused_at = :now where id = :id",
            new MapSqlParameterSource("id", id).addValue("now", Timestamp.from(now))
        );
    }

    public void resume(UUID id, Instant nextRunAt, Instant now) {
        jdbc.update(
            "update manufacturer_source set version = version + 1, updated_at = :now, paused_at = null, consecutive_failures = 0, next_run_at = :next where id = :id",
            new MapSqlParameterSource("id", id).addValue("next", ts(nextRunAt)).addValue("now", Timestamp.from(now))
        );
    }

    /** Erfolgreicher Lauf: Fehlschläge zurück auf 0, Prüfsumme der übernommenen Daten, nächster Termin. */
    public void recordSuccess(UUID id, String result, String checksum, Instant nextRunAt, Instant now) {
        jdbc.update(
            """
            update manufacturer_source set last_run_at = :now, last_result = :result, checksum = coalesce(:checksum, checksum),
              consecutive_failures = 0, next_run_at = :next where id = :id""",
            new MapSqlParameterSource()
                .addValue("id", id)
                .addValue("result", result)
                .addValue("checksum", checksum)
                .addValue("next", ts(nextRunAt))
                .addValue("now", Timestamp.from(now))
        );
    }

    /** Fehlschlag: Zähler hoch, nächster Versuch mit wachsendem Abstand; {@code pause} hält die Quelle an. */
    public void recordFailure(UUID id, int failures, boolean pause, Instant nextRunAt, Instant now) {
        jdbc.update(
            """
            update manufacturer_source set last_run_at = :now, last_result = 'failed', consecutive_failures = :failures, next_run_at = :next,
              paused_at = case when :pause then :now else paused_at end where id = :id""",
            new MapSqlParameterSource()
                .addValue("id", id)
                .addValue("failures", failures)
                .addValue("pause", pause)
                .addValue("next", ts(nextRunAt))
                .addValue("now", Timestamp.from(now))
        );
    }

    public long countPaused() {
        Long count = jdbc.queryForObject("select count(*) from manufacturer_source where state = 'active' and paused_at is not null", Map.of(), Long.class);
        return count == null ? 0 : count;
    }

    /** Herkunftsangaben für den Spiegel: Quellen mit Quellenangabe, die Modelle geliefert haben. */
    public record AttributionRow(UUID sourceId, String manufacturerName, String attribution) {}

    public List<AttributionRow> attributions() {
        return jdbc.query(
            """
            select s.id, m.name, s.attribution from manufacturer_source s join manufacturer m on m.id = s.manufacturer_id
            where s.attribution is not null and s.state in ('active', 'ended') order by m.name, s.id""",
            Map.of(),
            (rs, i) -> new AttributionRow(rs.getObject(1, UUID.class), rs.getString(2), rs.getString(3))
        );
    }

    // --- Läufe ---

    public record RunRow(
        UUID id,
        UUID sourceId,
        Instant startedAt,
        Instant finishedAt,
        LocalDate dataAsOf,
        String status,
        String trigger,
        boolean trial,
        int created,
        int updated,
        int discontinued,
        int review,
        int errors,
        String errorKind,
        String preview
    ) {}

    public void insertRun(UUID id, UUID sourceId, Instant startedAt, String trigger, boolean trial) {
        jdbc.update(
            "insert into catalog_sync_run (id, source_id, started_at, trigger, trial, status) values (:id, :source, :now, :trigger, :trial, 'running')",
            new MapSqlParameterSource()
                .addValue("id", id)
                .addValue("source", sourceId)
                .addValue("now", Timestamp.from(startedAt))
                .addValue("trigger", trigger)
                .addValue("trial", trial)
        );
    }

    public record Counts(int created, int updated, int discontinued, int review, int errors) {}

    public void finishRun(UUID id, String status, Counts counts, LocalDate dataAsOf, String sha256, String errorKind, String preview, Instant now) {
        jdbc.update(
            """
            update catalog_sync_run set finished_at = :now, status = :status, created = :created, updated = :updated, discontinued = :discontinued,
              review = :review, errors = :errors, data_as_of = :asOf, sha256 = :sha, error_kind = :error, preview = cast(:preview as jsonb) where id = :id""",
            new MapSqlParameterSource()
                .addValue("id", id)
                .addValue("status", status)
                .addValue("created", counts.created())
                .addValue("updated", counts.updated())
                .addValue("discontinued", counts.discontinued())
                .addValue("review", counts.review())
                .addValue("errors", counts.errors())
                .addValue("asOf", dataAsOf == null ? null : Date.valueOf(dataAsOf))
                .addValue("sha", sha256)
                .addValue("error", errorKind)
                .addValue("preview", preview)
                .addValue("now", Timestamp.from(now))
        );
    }

    public List<RunRow> runs(UUID sourceId, int limit) {
        return runs(sourceId, limit, null);
    }

    private List<RunRow> runs(UUID sourceId, int limit, UUID runId) {
        return jdbc.query(
            """
            select id, source_id, started_at, finished_at, data_as_of, status, trigger, trial, created, updated, discontinued, review, errors, error_kind,
              preview::text as preview
            from catalog_sync_run where source_id = :source and (cast(:run as uuid) is null or id = :run)
            order by started_at desc, id desc limit :limit""",
            new MapSqlParameterSource("source", sourceId).addValue("limit", limit).addValue("run", runId),
            (rs, i) -> {
                Date asOf = rs.getDate("data_as_of");
                return new RunRow(
                    rs.getObject("id", UUID.class),
                    rs.getObject("source_id", UUID.class),
                    instant(rs, "started_at"),
                    instant(rs, "finished_at"),
                    asOf == null ? null : asOf.toLocalDate(),
                    rs.getString("status"),
                    rs.getString("trigger"),
                    rs.getBoolean("trial"),
                    rs.getInt("created"),
                    rs.getInt("updated"),
                    rs.getInt("discontinued"),
                    rs.getInt("review"),
                    rs.getInt("errors"),
                    rs.getString("error_kind"),
                    rs.getString("preview")
                );
            }
        );
    }

    public Optional<RunRow> run(UUID sourceId, UUID runId) {
        return runs(sourceId, Integer.MAX_VALUE, runId).stream().findFirst();
    }

    /** Läuft gerade eine Abfrage der Quelle („Jetzt abfragen“ ist dann gesperrt)? */
    public boolean running(UUID sourceId) {
        Boolean running = jdbc.queryForObject(
            "select exists (select 1 from catalog_sync_run where source_id = :source and status = 'running' and not trial)",
            new MapSqlParameterSource("source", sourceId),
            Boolean.class
        );
        return Boolean.TRUE.equals(running);
    }

    /** Ein Modell einer Abfrage: neu, geändert (Vorher und Nachher) oder eingestellt, mit betroffenen Gym-Geräten. */
    public record ChangeRow(String kind, UUID modelId, String name, String before, String after, int equipment) {}

    public void insertChanges(UUID runId, List<ChangeRow> changes) {
        if (changes.isEmpty()) {
            return;
        }
        MapSqlParameterSource[] batch = new MapSqlParameterSource[changes.size()];
        for (int i = 0; i < changes.size(); i++) {
            ChangeRow change = changes.get(i);
            batch[i] = new MapSqlParameterSource()
                .addValue("run", runId)
                .addValue("position", i)
                .addValue("kind", change.kind())
                .addValue("model", change.modelId())
                .addValue("name", change.name().length() > 200 ? change.name().substring(0, 200) : change.name())
                .addValue("before", change.before())
                .addValue("after", change.after())
                .addValue("equipment", change.equipment());
        }
        jdbc.batchUpdate(
            """
            insert into catalog_sync_change (run_id, position, kind, equipment_model_id, name, before_values, after_values, equipment)
            values (:run, :position, :kind, :model, :name, cast(:before as jsonb), cast(:after as jsonb), :equipment)""",
            batch
        );
    }

    public List<ChangeRow> changes(UUID runId, int limit) {
        return jdbc.query(
            """
            select kind, equipment_model_id, name, before_values::text as before_values, after_values::text as after_values, equipment
            from catalog_sync_change where run_id = :run order by position limit :limit""",
            new MapSqlParameterSource("run", runId).addValue("limit", limit),
            (rs, i) ->
                new ChangeRow(
                    rs.getString("kind"),
                    rs.getObject("equipment_model_id", UUID.class),
                    rs.getString("name"),
                    rs.getString("before_values"),
                    rs.getString("after_values"),
                    rs.getInt("equipment")
                )
        );
    }

    // --- Beenden einer Quelle (#134, ADR 0103) ---

    /** Wirkung des Beendens: Modelle der Quelle und Gym-Geräte mit diesen Modellen. */
    public record EndImpact(long models, long equipment) {}

    public EndImpact endImpact(UUID sourceId) {
        return jdbc.queryForObject(
            """
            select (select count(*) from equipment_model where source_id = :source),
              (select count(*) from gym_equipment ge join equipment_model m on m.id = ge.equipment_model_id where m.source_id = :source and ge.status <> 'removed')""",
            new MapSqlParameterSource("source", sourceId),
            (rs, i) -> new EndImpact(rs.getLong(1), rs.getLong(2))
        );
    }

    /**
     * Beendet die Quelle: Zustand {@code ended}, Datei, Plan und Quellenangabe weg. Ihre Modelle werden eingestellt,
     * verlieren die Herstellerangaben (Artikelnummer, externe ID, Produktlinie, Quelle, Stand) und gelten als „von
     * Mitgliedern erfasst“; die Werte an den Gym-Geräten bleiben. Liefert die IDs der Modelle.
     */
    public List<UUID> end(UUID sourceId, Instant now) {
        MapSqlParameterSource params = new MapSqlParameterSource("source", sourceId).addValue("now", Timestamp.from(now));
        jdbc.update(
            """
            update manufacturer_source set version = version + 1, updated_at = :now, state = 'ended', ended_at = :now, paused_at = null,
              next_run_at = null, attribution = null, pending_content = null, pending_sha256 = null, pending_data_as_of = null,
              pending_uploaded_at = null, trial_sha256 = null where id = :source""",
            params
        );
        jdbc.update(
            "update catalog_review_item set status = 'dismissed', closed_at = :now where source_id = :source and status = 'open'",
            params
        );
        return jdbc.queryForList(
            """
            update equipment_model set version = version + 1, updated_at = :now, status = 'discontinued', origin = 'member', source_id = null,
              article_number = null, external_id = null, product_line = null, source_as_of = null, source_updated_at = null
            where source_id = :source returning id""",
            params,
            UUID.class
        );
    }

    // --- Gerätedatensätze einer Quelle ---

    /** Datensatz mit den Werten, die der Abgleich vergleicht. */
    public record ModelRow(
        UUID id,
        String externalId,
        String articleNumber,
        String productLine,
        String name,
        String typeId,
        String deviceTypeId,
        String weightKind,
        BigDecimal weightMin,
        BigDecimal weightMax,
        BigDecimal weightStep,
        String status,
        boolean hold,
        UUID sourceId,
        List<String> adjustments,
        List<UUID> exercises
    ) {}

    private static final String MODEL_SELECT = """
        select m.id, m.external_id, m.article_number, m.product_line, m.name, m.type_id, m.device_type_id, m.weight_kind, m.weight_min, m.weight_max,
          m.weight_step, m.status, m.catalog_hold, m.source_id,
          coalesce((select json_agg(a.name order by a.position)::text from equipment_model_adjustment a where a.equipment_model_id = m.id), '[]') as adjustments,
          coalesce((select string_agg(e.exercise_id::text, ',' order by e.exercise_id) from equipment_model_exercise e where e.equipment_model_id = m.id), '') as exercises
        from equipment_model m""";

    private static ModelRow model(ResultSet rs, int i) throws SQLException {
        String exercises = rs.getString("exercises");
        List<UUID> ids = new ArrayList<>();
        if (exercises != null && !exercises.isEmpty()) {
            for (String id : exercises.split(",")) {
                ids.add(UUID.fromString(id));
            }
        }
        return new ModelRow(
            rs.getObject("id", UUID.class),
            rs.getString("external_id"),
            rs.getString("article_number"),
            rs.getString("product_line"),
            rs.getString("name"),
            rs.getString("type_id"),
            rs.getString("device_type_id"),
            rs.getString("weight_kind"),
            rs.getBigDecimal("weight_min"),
            rs.getBigDecimal("weight_max"),
            rs.getBigDecimal("weight_step"),
            rs.getString("status"),
            rs.getBoolean("catalog_hold"),
            rs.getObject("source_id", UUID.class),
            jsonStrings(rs.getString("adjustments")),
            ids
        );
    }

    /** Alle Datensätze der Quelle nach externer ID. */
    public Map<String, ModelRow> modelsOfSource(UUID sourceId) {
        Map<String, ModelRow> models = new LinkedHashMap<>();
        jdbc.query(MODEL_SELECT + " where m.source_id = :source", new MapSqlParameterSource("source", sourceId), ManufacturerSourceStore::model).forEach(row ->
            models.put(row.externalId(), row)
        );
        return models;
    }

    /** Datensätze des Herstellers nach Artikelnummer, die zu keiner Quelle mehr gehören (z. B. nach einer beendeten). */
    public Map<String, ModelRow> modelsByArticle(UUID manufacturerId) {
        Map<String, ModelRow> models = new HashMap<>();
        jdbc
            .query(
                MODEL_SELECT + " where m.manufacturer_id = :manufacturer and m.article_number is not null and m.source_id is null and m.review_status not in ('discarded', 'merged')",
                new MapSqlParameterSource("manufacturer", manufacturerId),
                ManufacturerSourceStore::model
            )
            .forEach(row -> models.putIfAbsent(row.articleNumber(), row));
        return models;
    }

    /** Werte eines neuen oder geänderten Datensatzes der Quelle; die Suchspalten rechnet der Dienst. */
    public record ModelValues(
        String name,
        String typeId,
        String deviceTypeId,
        String manufacturerText,
        String modelText,
        String weightKind,
        BigDecimal weightMin,
        BigDecimal weightMax,
        BigDecimal weightStep,
        String status,
        String productLine,
        String articleNumber,
        String externalId,
        String searchName,
        String searchManufacturer,
        String searchText
    ) {}

    public void insertModel(UUID id, UUID manufacturerId, UUID sourceId, ModelValues values, boolean hold, LocalDate asOf, Instant now) {
        jdbc.update(
            """
            insert into equipment_model (id, version, created_at, updated_at, name, type_id, manufacturer_text, model_text, weight_kind, weight_min, weight_max,
              weight_step, status, origin, review_status, search_name, search_manufacturer, search_text, manufacturer_id, source_id, product_line, article_number,
              external_id, source_updated_at, device_type_id, catalog_hold, source_as_of)
            values (:id, 0, :now, :now, :name, :type, :manufacturerText, :modelText, :weightKind, :min, :max, :step, :status, 'manufacturer',
              case when :hold then 'unreviewed' else 'reviewed' end, :searchName, :searchManufacturer, :searchText, :manufacturer, :source, :productLine, :article,
              :external, :now, :deviceType, :hold, :asOf)""",
            values(values)
                .addValue("id", id)
                .addValue("manufacturer", manufacturerId)
                .addValue("source", sourceId)
                .addValue("hold", hold)
                .addValue("asOf", Date.valueOf(asOf))
                .addValue("now", Timestamp.from(now))
        );
    }

    /**
     * Übernimmt geänderte Werte; neue Version, damit Clients den Stand holen. Ein gefundener Datensatz ohne Quelle (nach
     * Artikelnummer) gehört danach zur Quelle.
     */
    public void updateModel(UUID id, UUID sourceId, ModelValues values, LocalDate asOf, Instant now) {
        jdbc.update(
            """
            update equipment_model set version = version + 1, updated_at = :now, name = :name, type_id = :type, manufacturer_text = :manufacturerText,
              model_text = :modelText, weight_kind = :weightKind, weight_min = :min, weight_max = :max, weight_step = :step, status = :status,
              search_name = :searchName, search_manufacturer = :searchManufacturer, search_text = :searchText, product_line = :productLine,
              article_number = :article, external_id = :external, source_id = :source, device_type_id = coalesce(device_type_id, :deviceType),
              source_updated_at = :now, source_as_of = :asOf
            where id = :id""",
            values(values).addValue("id", id).addValue("source", sourceId).addValue("asOf", Date.valueOf(asOf)).addValue("now", Timestamp.from(now))
        );
    }

    private static MapSqlParameterSource values(ModelValues values) {
        return new MapSqlParameterSource()
            .addValue("name", values.name())
            .addValue("type", values.typeId())
            .addValue("deviceType", values.deviceTypeId())
            .addValue("manufacturerText", values.manufacturerText())
            .addValue("modelText", values.modelText())
            .addValue("weightKind", values.weightKind())
            .addValue("min", values.weightMin(), Types.NUMERIC)
            .addValue("max", values.weightMax(), Types.NUMERIC)
            .addValue("step", values.weightStep(), Types.NUMERIC)
            .addValue("status", values.status())
            .addValue("productLine", values.productLine())
            .addValue("article", values.articleNumber())
            .addValue("external", values.externalId())
            .addValue("searchName", values.searchName())
            .addValue("searchManufacturer", values.searchManufacturer())
            .addValue("searchText", values.searchText());
    }

    public void replaceAdjustments(UUID modelId, List<String> names) {
        MapSqlParameterSource params = new MapSqlParameterSource("model", modelId);
        jdbc.update("delete from equipment_model_adjustment where equipment_model_id = :model", params);
        for (int i = 0; i < names.size(); i++) {
            jdbc.update(
                "insert into equipment_model_adjustment (equipment_model_id, position, name) values (:model, :position, :name)",
                new MapSqlParameterSource("model", modelId).addValue("position", i).addValue("name", names.get(i))
            );
        }
    }

    /** Fügt eine Übung mit Herkunft „Hersteller“ hinzu; vorhandene bleiben unverändert (nichts wird entfernt). */
    public boolean addExercise(UUID modelId, UUID exerciseId, Instant now) {
        return (
            jdbc.update(
                """
                insert into equipment_model_exercise (equipment_model_id, exercise_id, origin, added_at) values (:model, :exercise, 'manufacturer', :now)
                on conflict do nothing""",
                new MapSqlParameterSource("model", modelId).addValue("exercise", exerciseId).addValue("now", Timestamp.from(now))
            ) ==
            1
        );
    }

    /** Neue Version des Datensatzes (z. B. nach einer freigegebenen Übung), damit Clients den Stand holen. */
    public void touchModel(UUID modelId, Instant now) {
        jdbc.update(
            "update equipment_model set version = version + 1, updated_at = :now where id = :id",
            new MapSqlParameterSource("id", modelId).addValue("now", Timestamp.from(now))
        );
    }

    /** Beim Gesamtvergleich: Datensätze der Quelle, die nicht mehr geliefert werden, gelten als eingestellt (nie gelöscht). */
    public List<UUID> discontinueMissing(UUID sourceId, Collection<String> seenExternalIds, LocalDate asOf, Instant now) {
        MapSqlParameterSource params = new MapSqlParameterSource("source", sourceId)
            .addValue("seen", seenExternalIds.isEmpty() ? List.of("") : seenExternalIds)
            .addValue("asOf", Date.valueOf(asOf))
            .addValue("now", Timestamp.from(now));
        return jdbc.queryForList(
            """
            update equipment_model set status = 'discontinued', version = version + 1, updated_at = :now, source_updated_at = :now, source_as_of = :asOf
            where source_id = :source and status = 'current' and external_id not in (:seen) returning id""",
            params,
            UUID.class
        );
    }

    /** Zahl der Gym-Geräte eines Datensatzes, deren Gewicht sich ändern würde (Vorschau ohne Schreiben). */
    public long equipmentFollowing(UUID modelId, BigDecimal min, BigDecimal max, BigDecimal step) {
        Long count = jdbc.queryForObject(
            """
            select count(*) from gym_equipment where equipment_model_id = :model and (
              (not weight_min_custom and weight_min is distinct from cast(:min as numeric)) or
              (not weight_max_custom and weight_max is distinct from cast(:max as numeric)) or
              (not weight_step_custom and weight_step is distinct from cast(:step as numeric)))""",
            new MapSqlParameterSource("model", modelId).addValue("min", min, Types.NUMERIC).addValue("max", max, Types.NUMERIC).addValue("step", step, Types.NUMERIC),
            Long.class
        );
        return count == null ? 0 : count;
    }

    /** Gyms mit einem Gerät der Datensätze (Vorschau: Wirkung). */
    public long gymsWith(Collection<UUID> modelIds) {
        if (modelIds.isEmpty()) {
            return 0;
        }
        Long count = jdbc.queryForObject(
            "select count(distinct gym_id) from gym_equipment where equipment_model_id in (:models) and status <> 'removed'",
            new MapSqlParameterSource("models", modelIds),
            Long.class
        );
        return count == null ? 0 : count;
    }

    /** Gym-Gerät nach der Weitergabe: neue Version und Gewichte vorher und nachher. */
    public record PropagatedEquipment(
        UUID id,
        UUID gymId,
        long version,
        BigDecimal oldMin,
        BigDecimal oldMax,
        BigDecimal oldStep,
        BigDecimal newMin,
        BigDecimal newMax,
        BigDecimal newStep
    ) {}

    /**
     * Gibt die Gewichtswerte des Datensatzes an alle Gym-Geräte weiter, deren Wert nicht als abweichend markiert ist
     * (FR-19), und erhöht bei allen Geräten des Datensatzes die Version. Liefert alte und neue Werte für den Verlauf.
     */
    public List<PropagatedEquipment> propagate(UUID modelId, BigDecimal min, BigDecimal max, BigDecimal step, Instant now) {
        return jdbc.query(
            """
            with old as (select id, weight_min, weight_max, weight_step from gym_equipment where equipment_model_id = :model for update)
            update gym_equipment g set version = g.version + 1, updated_at = :now,
              weight_min = case when g.weight_min_custom then g.weight_min else :min end,
              weight_max = case when g.weight_max_custom then g.weight_max else :max end,
              weight_step = case when g.weight_step_custom then g.weight_step else :step end
            from old where g.id = old.id
            returning g.id, g.gym_id, g.version, old.weight_min as old_min, old.weight_max as old_max, old.weight_step as old_step,
              g.weight_min as new_min, g.weight_max as new_max, g.weight_step as new_step""",
            new MapSqlParameterSource()
                .addValue("model", modelId)
                .addValue("min", min, Types.NUMERIC)
                .addValue("max", max, Types.NUMERIC)
                .addValue("step", step, Types.NUMERIC)
                .addValue("now", Timestamp.from(now)),
            (rs, i) ->
                new PropagatedEquipment(
                    rs.getObject("id", UUID.class),
                    rs.getObject("gym_id", UUID.class),
                    rs.getLong("version"),
                    rs.getBigDecimal("old_min"),
                    rs.getBigDecimal("old_max"),
                    rs.getBigDecimal("old_step"),
                    rs.getBigDecimal("new_min"),
                    rs.getBigDecimal("new_max"),
                    rs.getBigDecimal("new_step")
                )
        );
    }

    // --- Prüfpunkte ---

    /**
     * Herkunft eines Prüfpunkts: Abfrage ({@code runId}, im Probelauf {@code null}), Sicherheit des Vorschlags (0 bis 1,
     * ohne Vorschlag {@code null}) und Herkunft des Vorschlags ({@code rule} oder {@code model}).
     */
    public record Suggestion(UUID runId, BigDecimal confidence, String origin) {
        public static Suggestion of(UUID runId, double confidence) {
            return new Suggestion(runId, BigDecimal.valueOf(Math.max(0, Math.min(1, confidence))).setScale(2, java.math.RoundingMode.HALF_UP), "rule");
        }

        public static Suggestion none(UUID runId) {
            return new Suggestion(runId, null, null);
        }

        MapSqlParameterSource params() {
            return new MapSqlParameterSource().addValue("run", runId).addValue("confidence", confidence, Types.NUMERIC).addValue("origin", origin);
        }
    }

    /** Unbekannter Gerätetyp eines Herstellermodells (höchstens ein offener je Datensatz). */
    public boolean insertUnknownType(UUID modelId, String suggestedDeviceTypeId, UUID sourceId, String typeHint, Suggestion suggestion, Instant now) {
        return (
            jdbc.update(
                """
                insert into catalog_review_item (id, created_at, kind, equipment_model_id, suggested_device_type_id, source_id, detail_text, status, run_id,
                  confidence, suggestion_origin)
                values (:id, :now, 'unknown-type', :model, :type, :source, :detail, 'open', :run, :confidence, :origin) on conflict do nothing""",
                suggestion
                    .params()
                    .addValue("id", UUID.randomUUID())
                    .addValue("now", Timestamp.from(now))
                    .addValue("model", modelId)
                    .addValue("type", suggestedDeviceTypeId)
                    .addValue("source", sourceId)
                    .addValue("detail", typeHint)
            ) ==
            1
        );
    }

    /** Unsichere Übungszuordnung; je Datensatz und Text nur einmal (auch nicht nach dem Verwerfen). */
    public boolean insertUncertainExercise(UUID modelId, String text, UUID suggestedExerciseId, UUID sourceId, Suggestion suggestion, Instant now) {
        return (
            jdbc.update(
                """
                insert into catalog_review_item (id, created_at, kind, equipment_model_id, suggested_exercise_id, source_id, detail_text, status, run_id,
                  confidence, suggestion_origin)
                select :id, :now, 'uncertain-exercise', :model, :exercise, :source, :text, 'open', :run, :confidence, :origin
                where not exists (select 1 from catalog_review_item r where r.equipment_model_id = :model and r.kind = 'uncertain-exercise' and r.detail_text = :text)""",
                suggestion
                    .params()
                    .addValue("id", UUID.randomUUID())
                    .addValue("now", Timestamp.from(now))
                    .addValue("model", modelId)
                    .addValue("exercise", suggestedExerciseId)
                    .addValue("source", sourceId)
                    .addValue("text", text)
            ) ==
            1
        );
    }

    /** Wahrscheinliche Dublette: Mitgliederdatensatz {@code memberModelId} gleicht dem Herstellermodell. */
    public boolean insertManufacturerDuplicate(UUID memberModelId, UUID manufacturerModelId, UUID sourceId, Suggestion suggestion, Instant now) {
        return (
            jdbc.update(
                """
                insert into catalog_review_item (id, created_at, kind, equipment_model_id, suggested_model_id, source_id, status, run_id, confidence,
                  suggestion_origin)
                select :id, :now, 'manufacturer-duplicate', :member, :model, :source, 'open', :run, :confidence, :origin
                where not exists (select 1 from catalog_review_item r where r.kind = 'manufacturer-duplicate' and r.equipment_model_id = :member
                  and r.suggested_model_id = :model)""",
                suggestion
                    .params()
                    .addValue("id", UUID.randomUUID())
                    .addValue("now", Timestamp.from(now))
                    .addValue("member", memberModelId)
                    .addValue("model", manufacturerModelId)
                    .addValue("source", sourceId)
            ) ==
            1
        );
    }

    /**
     * Mitgliederdatensätze, die einem Herstellermodell wahrscheinlich gleichen: gleiche Art, Hersteller zugeordnet oder
     * als Text gleich (normalisiert, auch Aliasnamen), Bezeichnung oder Modelltext ähnlich ab {@code threshold}.
     */
    public record DuplicateCandidate(UUID id, double score) {}

    public List<DuplicateCandidate> memberDuplicates(UUID manufacturerId, Collection<String> manufacturerKeys, String typeId, String searchName, double threshold, int limit) {
        return jdbc.query(
            """
            select m.id, greatest(similarity(m.search_name, :name), word_similarity(:name, m.search_text)) as score from equipment_model m
            where m.origin = 'member' and m.review_status not in ('discarded', 'merged') and m.type_id = :type
              and (m.manufacturer_id = :manufacturer or m.search_manufacturer in (:keys))
              and greatest(similarity(m.search_name, :name), word_similarity(:name, m.search_text)) >= :threshold
            order by greatest(similarity(m.search_name, :name), word_similarity(:name, m.search_text)) desc, m.id limit :limit""",
            new MapSqlParameterSource()
                .addValue("manufacturer", manufacturerId)
                .addValue("keys", manufacturerKeys.isEmpty() ? List.of("") : manufacturerKeys)
                .addValue("type", typeId)
                .addValue("name", searchName)
                .addValue("threshold", threshold)
                .addValue("limit", limit),
            (rs, i) -> new DuplicateCandidate(rs.getObject("id", UUID.class), rs.getDouble("score"))
        );
    }

    /** Offener Prüfpunkt der Herstellerabfrage mit den Angaben für die Administration. */
    public record ReviewRow(
        UUID id,
        String kind,
        Instant createdAt,
        UUID modelId,
        String modelName,
        String manufacturerText,
        String modelText,
        UUID suggestedModelId,
        String suggestedModelName,
        UUID suggestedExerciseId,
        String detailText,
        UUID sourceId,
        long gyms,
        UUID runId,
        String sourceName,
        String suggestedDeviceTypeId,
        BigDecimal confidence,
        String suggestionOrigin,
        String suggestedWeights,
        String modelWeights
    ) {}

    /** Prüfpunkte der Herstellerabfrage: unsichere Übung, Dublette, unbekannter Typ (nur aus einer Quelle). */
    static final String REVIEW_KINDS = "(r.kind in ('uncertain-exercise', 'manufacturer-duplicate') or (r.kind = 'unknown-type' and r.source_id is not null))";

    private static final String REVIEW_SELECT = """
        select r.id, r.kind, r.created_at, m.id as model_id, m.name, m.manufacturer_text, m.model_text, r.suggested_model_id, s.name as suggested_name,
          r.suggested_exercise_id, r.detail_text, r.source_id, r.run_id, r.suggested_device_type_id, r.confidence, r.suggestion_origin, sm.name as source_name,
          concat_ws('|', m.weight_kind, m.weight_min, m.weight_max, m.weight_step) as model_weights,
          concat_ws('|', s.weight_kind, s.weight_min, s.weight_max, s.weight_step) as suggested_weights,
          (select count(distinct ge.gym_id) from gym_equipment ge where ge.equipment_model_id = m.id) as gyms
        from catalog_review_item r join equipment_model m on m.id = r.equipment_model_id left join equipment_model s on s.id = r.suggested_model_id
          left join manufacturer_source src on src.id = r.source_id left join manufacturer sm on sm.id = src.manufacturer_id""";

    private static ReviewRow review(ResultSet rs, int i) throws SQLException {
        return new ReviewRow(
            rs.getObject("id", UUID.class),
            rs.getString("kind"),
            instant(rs, "created_at"),
            rs.getObject("model_id", UUID.class),
            rs.getString("name"),
            rs.getString("manufacturer_text"),
            rs.getString("model_text"),
            rs.getObject("suggested_model_id", UUID.class),
            rs.getString("suggested_name"),
            rs.getObject("suggested_exercise_id", UUID.class),
            rs.getString("detail_text"),
            rs.getObject("source_id", UUID.class),
            rs.getLong("gyms"),
            rs.getObject("run_id", UUID.class),
            rs.getString("source_name"),
            rs.getString("suggested_device_type_id"),
            rs.getBigDecimal("confidence"),
            rs.getString("suggestion_origin"),
            rs.getString("suggested_weights"),
            rs.getString("model_weights")
        );
    }

    /** Offene Prüfpunkte, optional nach Quelle, Abfrage und Art gefiltert; meistgenutzte zuerst. */
    public List<ReviewRow> openReviews(UUID sourceId, UUID runId, String kind, int limit) {
        return jdbc.query(
            REVIEW_SELECT +
            " where r.status = 'open' and " +
            REVIEW_KINDS +
            " and (cast(:source as uuid) is null or r.source_id = :source) and (cast(:run as uuid) is null or r.run_id = :run)" +
            " and (cast(:kind as varchar) is null or r.kind = :kind) order by gyms desc, r.created_at, r.id limit :limit",
            new MapSqlParameterSource("limit", limit).addValue("source", sourceId).addValue("run", runId).addValue("kind", kind),
            ManufacturerSourceStore::review
        );
    }

    /** Offene Prüfpunkte je Quelle (Status „12 Änderungen offen“). */
    public Map<UUID, Long> openReviewsBySource() {
        Map<UUID, Long> counts = new HashMap<>();
        jdbc.query(
            "select r.source_id, count(*) from catalog_review_item r where r.status = 'open' and r.source_id is not null and " + REVIEW_KINDS + " group by r.source_id",
            Map.of(),
            rs -> {
                counts.put(rs.getObject(1, UUID.class), rs.getLong(2));
            }
        );
        return counts;
    }

    /** Prüfpunkte einer Abfrage mit Zustand (offen, freigegeben, verworfen) für das Detail. */
    public record RunReviewRow(UUID id, String kind, String status, String modelName, String detailText) {}

    public List<RunReviewRow> runReviews(UUID runId, int limit) {
        return jdbc.query(
            """
            select r.id, r.kind, r.status, m.name, r.detail_text from catalog_review_item r join equipment_model m on m.id = r.equipment_model_id
            where r.run_id = :run order by r.created_at, r.id limit :limit""",
            new MapSqlParameterSource("run", runId).addValue("limit", limit),
            (rs, i) -> new RunReviewRow(rs.getObject(1, UUID.class), rs.getString(2), rs.getString(3), rs.getString(4), rs.getString(5))
        );
    }

    public Optional<ReviewRow> lockOpenReview(UUID id) {
        return jdbc
            .query(
                REVIEW_SELECT + " where r.id = :id and r.status = 'open' and " + REVIEW_KINDS + " for update of r",
                new MapSqlParameterSource("id", id),
                ManufacturerSourceStore::review
            )
            .stream()
            .findFirst();
    }

    public long countOpenReviews() {
        Long count = jdbc.queryForObject(
            "select count(*) from catalog_review_item r where r.status = 'open' and " + REVIEW_KINDS,
            Map.of(),
            Long.class
        );
        return count == null ? 0 : count;
    }

    /** Alter des ältesten offenen Prüfpunkts aller Arten in Sekunden (Alarm „Prüfliste länger als 14 Tage“), sonst 0. */
    public double oldestOpenReviewAgeSeconds(Instant now) {
        Timestamp oldest = jdbc.queryForObject("select min(created_at) from catalog_review_item where status = 'open'", Map.of(), Timestamp.class);
        return oldest == null ? 0 : Math.max(0, now.getEpochSecond() - oldest.toInstant().getEpochSecond());
    }

    public void closeReview(UUID id, String status, Instant now) {
        jdbc.update(
            "update catalog_review_item set status = :status, closed_at = :now where id = :id and status = 'open'",
            new MapSqlParameterSource("id", id).addValue("status", status).addValue("now", Timestamp.from(now))
        );
    }

    private static Instant instant(ResultSet rs, String column) throws SQLException {
        Timestamp value = rs.getTimestamp(column);
        return value == null ? null : value.toInstant();
    }

    private static Timestamp ts(Instant value) {
        return value == null ? null : Timestamp.from(value);
    }

    private static List<String> jsonStrings(String json) {
        List<String> values = new ArrayList<>();
        if (json == null || json.length() < 2) {
            return values;
        }
        for (String value : JSON.readValue(json, String[].class)) {
            values.add(value);
        }
        return values;
    }
}
