package app.gymprint.gym.service.catalog;

import app.gymprint.exercise.domain.Exercise;
import app.gymprint.gym.domain.GymSearchText;
import app.gymprint.gym.service.catalog.EquipmentCatalogFiles.Assignment;
import app.gymprint.gym.service.catalog.EquipmentCatalogFiles.AssignmentFile;
import app.gymprint.gym.service.catalog.EquipmentCatalogFiles.DeviceType;
import app.gymprint.gym.service.catalog.EquipmentCatalogFiles.DeviceTypeFile;
import app.gymprint.gym.service.catalog.EquipmentCatalogFiles.Manufacturer;
import app.gymprint.gym.service.catalog.EquipmentCatalogFiles.ManufacturerFile;
import app.gymprint.gym.service.catalog.EquipmentCatalogFiles.Template;
import app.gymprint.gym.service.catalog.EquipmentCatalogFiles.TemplateFile;
import app.gymprint.gym.service.catalog.EquipmentCatalogFiles.TemplateItem;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeSet;
import java.util.UUID;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.jdbc.datasource.SingleConnectionDataSource;
import tools.jackson.databind.json.JsonMapper;

/**
 * Gleicht die Dateien des Gerätekatalogs mit der Datenbank ab (#132, ADR 0104), wie {@code ExerciseLibraryImporter} auf
 * einer JDBC-Verbindung, damit Liquibase ({@link EquipmentCatalogChange}) und die Administration
 * ({@link CatalogImportService}) denselben Abgleich nutzen; die Transaktion gehört dem Aufrufer.
 *
 * <ul>
 *   <li><b>Gerätetypen</b> über die Slug-ID: neue anlegen, geänderte aktualisieren, fehlende deaktivieren (nie löschen,
 *       Datensätze verweisen darauf). Von der Administration geänderte Typen ({@code curated_at}) bleiben stehen.
 *   <li><b>Zuordnung:</b> Zeilen mit Herkunft {@code file} folgen der Datei; Zeilen der Administration bleiben. Übungen,
 *       die es nicht (mehr) gibt, und unbekannte Typen zählen als übersprungen.
 *   <li><b>Hersteller</b> über die Slug-ID (sonst den normalisierten Namen); danach werden freie Herstellertexte der
 *       Gerätedatensätze zugeordnet: eindeutiger Name oder Alias direkt, sonst ein Prüfpunkt {@code unknown-manufacturer}
 *       mit Vorschlag, wenn ein Hersteller als ganzes Wort im Text steht.
 * </ul>
 *
 * Ändert sich, was ein Gerät ausführbar macht (Zuordnung oder aktiver Typ), werden die Gyms mit Geräten dieser Typen
 * fällig ({@code gym_executability.due_at}); jede Änderung erhöht die Revision des Katalogs (Spiegel im Client).
 */
public final class EquipmentCatalogImporter {

    private static final JsonMapper JSON = JsonMapper.builder().build();

    /**
     * Zählungen eines Abgleichs. {@code removed}: deaktivierte Typen oder Hersteller bzw. entfernte Zuordnungen;
     * {@code kept}: von der Administration gepflegt, nicht angefasst; {@code skipped}: Zeilen mit unbekannter Übung
     * oder unbekanntem Typ; {@code assigned}/{@code review}: zugeordnete freie Herstellertexte bzw. neue Prüfpunkte;
     * {@code gyms}: Gyms, deren Ausführbarkeit neu berechnet wird.
     */
    public record Result(int created, int updated, int removed, int unchanged, int kept, int skipped, int assigned, int review, int gyms) {
        public boolean changed() {
            return created + updated + removed + assigned + review > 0;
        }
    }

    /** Ergebnis mit den betroffenen Gerätetypen (Vorschau: wer ist betroffen). */
    public record Details(Result result, Set<String> affectedTypes, List<String> created, List<String> updated, List<String> removed) {}

    private final NamedParameterJdbcTemplate jdbc;

    public EquipmentCatalogImporter(Connection connection) {
        this.jdbc = new NamedParameterJdbcTemplate(new SingleConnectionDataSource(connection, true));
    }

    // --- Gerätetypen ---

    private record TypeRow(int position, String kind, String nameDe, String nameEn, String library, String weightKind, BigDecimal min, BigDecimal max, BigDecimal step, String adjustments, String synonyms, boolean active, boolean curated) {
        boolean sameAs(TypeRow other) {
            return position == other.position && kind.equals(other.kind) && nameDe.equals(other.nameDe) && nameEn.equals(other.nameEn) && library.equals(other.library) &&
                Objects.equals(weightKind, other.weightKind) && same(min, other.min) && same(max, other.max) && same(step, other.step) &&
                adjustments.equals(other.adjustments) && synonyms.equals(other.synonyms) && active == other.active;
        }
    }

    public Details importDeviceTypes(DeviceTypeFile file, Instant now) {
        Map<String, TypeRow> existing = new LinkedHashMap<>();
        jdbc.query(
            "select id, position, kind_id, name_de, name_en, library_equipment, weight_kind, weight_min, weight_max, weight_step, adjustments::text, synonyms::text, active, curated_at from device_type",
            Map.of(),
            rs -> {
                existing.put(
                    rs.getString("id"),
                    new TypeRow(
                        rs.getInt("position"),
                        rs.getString("kind_id"),
                        rs.getString("name_de"),
                        rs.getString("name_en"),
                        rs.getString("library_equipment"),
                        rs.getString("weight_kind"),
                        rs.getBigDecimal("weight_min"),
                        rs.getBigDecimal("weight_max"),
                        rs.getBigDecimal("weight_step"),
                        canonical(rs.getString(11)),
                        canonical(rs.getString(12)),
                        rs.getBoolean("active"),
                        rs.getTimestamp("curated_at") != null
                    )
                );
            }
        );
        List<String> created = new ArrayList<>();
        List<String> updated = new ArrayList<>();
        List<String> removed = new ArrayList<>();
        Set<String> affected = new TreeSet<>();
        int unchanged = 0;
        int kept = 0;
        Set<String> inFile = new HashSet<>();
        int position = 0;
        for (DeviceType type : file.types()) {
            position++;
            inFile.add(type.id());
            TypeRow next = new TypeRow(
                position,
                type.kind(),
                type.nameDe(),
                type.nameEn(),
                String.join(",", type.libraryEquipment()),
                type.weightKind(),
                type.weightMin(),
                type.weightMax(),
                type.weightStep(),
                canonical(JSON.writeValueAsString(type.adjustments())),
                canonical(JSON.writeValueAsString(type.synonyms())),
                true,
                false
            );
            TypeRow before = existing.get(type.id());
            if (before != null && before.curated()) {
                kept++;
                continue;
            }
            if (before != null && before.sameAs(next)) {
                unchanged++;
                continue;
            }
            jdbc.update(
                """
                insert into device_type (id, version, updated_at, position, kind_id, name_de, name_en, library_equipment, weight_kind,
                  weight_min, weight_max, weight_step, adjustments, synonyms, active)
                values (:id, 0, :now, :position, :kind, :nameDe, :nameEn, :library, :weightKind, :min, :max, :step,
                  cast(:adjustments as jsonb), cast(:synonyms as jsonb), true)
                on conflict (id) do update set version = device_type.version + 1, updated_at = :now, position = :position,
                  kind_id = :kind, name_de = :nameDe, name_en = :nameEn, library_equipment = :library, weight_kind = :weightKind,
                  weight_min = :min, weight_max = :max, weight_step = :step, adjustments = cast(:adjustments as jsonb),
                  synonyms = cast(:synonyms as jsonb), active = true""",
                new MapSqlParameterSource()
                    .addValue("id", type.id())
                    .addValue("now", Timestamp.from(now))
                    .addValue("position", position)
                    .addValue("kind", next.kind())
                    .addValue("nameDe", next.nameDe())
                    .addValue("nameEn", next.nameEn())
                    .addValue("library", next.library())
                    .addValue("weightKind", next.weightKind())
                    .addValue("min", next.min(), java.sql.Types.NUMERIC)
                    .addValue("max", next.max(), java.sql.Types.NUMERIC)
                    .addValue("step", next.step(), java.sql.Types.NUMERIC)
                    .addValue("adjustments", next.adjustments())
                    .addValue("synonyms", next.synonyms())
            );
            if (before == null) {
                created.add(type.id());
            } else {
                updated.add(type.id());
                if (!before.active()) {
                    affected.add(type.id());
                }
            }
        }
        for (Map.Entry<String, TypeRow> entry : existing.entrySet()) {
            if (inFile.contains(entry.getKey()) || !entry.getValue().active()) {
                continue;
            }
            if (entry.getValue().curated()) {
                kept++;
                continue;
            }
            jdbc.update(
                "update device_type set active = false, version = version + 1, updated_at = :now where id = :id",
                new MapSqlParameterSource("id", entry.getKey()).addValue("now", Timestamp.from(now))
            );
            removed.add(entry.getKey());
            affected.add(entry.getKey());
        }
        int gyms = markDue(affected, now);
        Result result = new Result(created.size(), updated.size(), removed.size(), unchanged, kept, 0, 0, 0, gyms);
        finish("device_types_version", file.version(), result.changed());
        return new Details(result, affected, created, updated, removed);
    }

    // --- Zuordnung ---

    public Details importAssignments(AssignmentFile file, Instant now) {
        Set<String> types = new HashSet<>(jdbc.queryForList("select id from device_type", Map.of(), String.class));
        Set<UUID> exercises = new HashSet<>(
            jdbc.queryForList("select id from exercise where owner_id is null", Map.of(), UUID.class)
        );
        Map<String, String> fileRows = new HashMap<>();
        Map<String, String> adminRows = new HashMap<>();
        jdbc.query("select device_type_id, exercise_id, role, origin from device_type_exercise", Map.of(), rs -> {
            String key = rs.getString(1) + " " + rs.getObject(2, UUID.class);
            ("file".equals(rs.getString(4)) ? fileRows : adminRows).put(key, rs.getString(3));
        });
        Map<String, String> wanted = new LinkedHashMap<>();
        Map<String, String> labels = new HashMap<>();
        int skipped = 0;
        int kept = 0;
        for (Assignment assignment : file.assignments()) {
            if ("none".equals(assignment.role())) {
                continue;
            }
            UUID exercise = Exercise.libraryId(assignment.exercise());
            if (!types.contains(assignment.deviceType()) || !exercises.contains(exercise)) {
                skipped++;
                continue;
            }
            String key = assignment.deviceType() + " " + exercise;
            if (adminRows.containsKey(key)) {
                kept++;
                continue;
            }
            wanted.put(key, assignment.role());
            labels.put(key, assignment.deviceType() + "/" + assignment.exercise());
        }
        List<String> created = new ArrayList<>();
        List<String> updated = new ArrayList<>();
        List<String> removed = new ArrayList<>();
        Set<String> affected = new TreeSet<>();
        int unchanged = 0;
        for (Map.Entry<String, String> entry : wanted.entrySet()) {
            String before = fileRows.get(entry.getKey());
            if (entry.getValue().equals(before)) {
                unchanged++;
                continue;
            }
            String[] parts = entry.getKey().split(" ");
            jdbc.update(
                """
                insert into device_type_exercise (device_type_id, exercise_id, role, origin, updated_at) values (:type, :exercise, :role, 'file', :now)
                on conflict (device_type_id, exercise_id) do update set role = :role, updated_at = :now""",
                new MapSqlParameterSource()
                    .addValue("type", parts[0])
                    .addValue("exercise", UUID.fromString(parts[1]))
                    .addValue("role", entry.getValue())
                    .addValue("now", Timestamp.from(now))
            );
            (before == null ? created : updated).add(labels.get(entry.getKey()));
            if ("required".equals(entry.getValue()) || "required".equals(before)) {
                affected.add(parts[0]);
            }
        }
        for (Map.Entry<String, String> entry : fileRows.entrySet()) {
            if (wanted.containsKey(entry.getKey())) {
                continue;
            }
            String[] parts = entry.getKey().split(" ");
            jdbc.update(
                "delete from device_type_exercise where device_type_id = :type and exercise_id = :exercise and origin = 'file'",
                new MapSqlParameterSource("type", parts[0]).addValue("exercise", UUID.fromString(parts[1]))
            );
            removed.add(parts[0] + "/" + parts[1]);
            if ("required".equals(entry.getValue())) {
                affected.add(parts[0]);
            }
        }
        int gyms = markDue(affected, now);
        Result result = new Result(created.size(), updated.size(), removed.size(), unchanged, kept, skipped, 0, 0, gyms);
        finish("assignments_version", file.version(), result.changed());
        return new Details(result, affected, created, updated, removed);
    }

    // --- Hersteller ---

    private record ManufacturerRow(UUID id, String slug, String name, String country, String website, String wikidata, String source, String aliases, boolean active, boolean curated) {}

    public Details importManufacturers(ManufacturerFile file, Instant now) {
        Map<String, ManufacturerRow> bySlug = new HashMap<>();
        Map<String, ManufacturerRow> byName = new HashMap<>();
        jdbc.query("select id, slug, name, search_name, country, website, wikidata_id, source, aliases::text, active, curated_at from manufacturer", Map.of(), rs -> {
            ManufacturerRow row = new ManufacturerRow(
                rs.getObject("id", UUID.class),
                rs.getString("slug"),
                rs.getString("name"),
                rs.getString("country"),
                rs.getString("website"),
                rs.getString("wikidata_id"),
                rs.getString("source"),
                canonical(rs.getString(9)),
                rs.getBoolean("active"),
                rs.getTimestamp("curated_at") != null
            );
            if (row.slug() != null) {
                bySlug.put(row.slug(), row);
            }
            byName.put(rs.getString("search_name"), row);
        });
        List<String> created = new ArrayList<>();
        List<String> updated = new ArrayList<>();
        List<String> removed = new ArrayList<>();
        int unchanged = 0;
        int kept = 0;
        Set<String> inFile = new HashSet<>();
        for (Manufacturer manufacturer : file.manufacturers()) {
            inFile.add(manufacturer.id());
            String searchName = GymSearchText.normalize(manufacturer.name());
            ManufacturerRow before = bySlug.get(manufacturer.id());
            if (before == null) {
                ManufacturerRow sameName = byName.get(searchName);
                if (sameName != null && sameName.slug() == null) {
                    before = sameName;
                }
            }
            String aliases = canonical(JSON.writeValueAsString(manufacturer.aliases()));
            if (before != null && before.curated()) {
                kept++;
                continue;
            }
            if (
                before != null && manufacturer.id().equals(before.slug()) && manufacturer.name().equals(before.name()) && Objects.equals(manufacturer.country(), before.country()) &&
                Objects.equals(manufacturer.website(), before.website()) && Objects.equals(manufacturer.wikidataId(), before.wikidata()) &&
                manufacturer.source().equals(before.source()) && aliases.equals(before.aliases()) && before.active()
            ) {
                unchanged++;
                continue;
            }
            MapSqlParameterSource params = new MapSqlParameterSource()
                .addValue("id", before == null ? UUID.randomUUID() : before.id())
                .addValue("slug", manufacturer.id())
                .addValue("name", manufacturer.name())
                .addValue("searchName", searchName)
                .addValue("country", manufacturer.country())
                .addValue("website", manufacturer.website())
                .addValue("wikidata", manufacturer.wikidataId())
                .addValue("source", manufacturer.source())
                .addValue("aliases", aliases)
                .addValue("now", Timestamp.from(now));
            if (before == null) {
                jdbc.update(
                    """
                    insert into manufacturer (id, version, created_at, updated_at, slug, name, search_name, country, website, wikidata_id, source, aliases, active)
                    values (:id, 0, :now, :now, :slug, :name, :searchName, :country, :website, :wikidata, :source, cast(:aliases as jsonb), true)""",
                    params
                );
                created.add(manufacturer.id());
            } else {
                jdbc.update(
                    """
                    update manufacturer set version = version + 1, updated_at = :now, slug = :slug, name = :name, search_name = :searchName,
                      country = :country, website = :website, wikidata_id = :wikidata, source = :source, aliases = cast(:aliases as jsonb), active = true
                    where id = :id""",
                    params
                );
                updated.add(manufacturer.id());
            }
        }
        for (ManufacturerRow row : bySlug.values()) {
            if (inFile.contains(row.slug()) || !row.active()) {
                continue;
            }
            if (row.curated()) {
                kept++;
                continue;
            }
            jdbc.update("update manufacturer set active = false, version = version + 1, updated_at = :now where id = :id", new MapSqlParameterSource("id", row.id()).addValue("now", Timestamp.from(now)));
            removed.add(row.slug());
        }
        int[] texts = assignManufacturerTexts(now);
        Result result = new Result(created.size(), updated.size(), removed.size(), unchanged, kept, 0, texts[0], texts[1], 0);
        finish("manufacturers_version", file.version(), result.changed());
        return new Details(result, Set.of(), created, updated, removed);
    }

    /**
     * Ordnet freie Herstellertexte der Gerätedatensätze einem Hersteller zu (Übernahme der MVP-Daten): gleicher
     * normalisierter Name oder Alias eines aktiven Herstellers direkt; sonst ein offener Prüfpunkt, mit Vorschlag, wenn
     * genau ein Hersteller als ganzes Wort im Text vorkommt. Datensätze mit offenem Prüfpunkt bleiben unberührt.
     *
     * @return {zugeordnet, neue Prüfpunkte}
     */
    public int[] assignManufacturerTexts(Instant now) {
        Map<String, UUID> keys = new HashMap<>();
        jdbc.query("select id, name, aliases::text from manufacturer where active", Map.of(), rs -> {
            UUID id = rs.getObject("id", UUID.class);
            keys.put(GymSearchText.normalize(rs.getString("name")), id);
            for (String alias : JSON.readValue(rs.getString(3), String[].class)) {
                keys.putIfAbsent(GymSearchText.normalize(alias), id);
            }
        });
        if (keys.isEmpty()) {
            return new int[] { 0, 0 };
        }
        record Candidate(UUID id, String text) {}
        List<Candidate> candidates = jdbc.query(
            """
            select m.id, m.manufacturer_text from equipment_model m
            where m.manufacturer_id is null and m.manufacturer_text is not null and m.review_status not in ('discarded', 'merged')
              and not exists (select 1 from catalog_review_item r where r.equipment_model_id = m.id and r.kind = 'unknown-manufacturer' and r.status = 'open')
            order by m.id""",
            Map.of(),
            (rs, i) -> new Candidate(rs.getObject(1, UUID.class), rs.getString(2))
        );
        int assigned = 0;
        int review = 0;
        for (Candidate candidate : candidates) {
            String text = GymSearchText.normalize(candidate.text());
            if (text.isEmpty()) {
                continue;
            }
            UUID exact = keys.get(text);
            if (exact != null) {
                jdbc.update("update equipment_model set manufacturer_id = :manufacturer where id = :id", new MapSqlParameterSource("id", candidate.id()).addValue("manufacturer", exact));
                assigned++;
                continue;
            }
            Set<UUID> contained = new HashSet<>();
            String padded = " " + text + " ";
            keys.forEach((key, id) -> {
                if (padded.contains(" " + key + " ")) {
                    contained.add(id);
                }
            });
            jdbc.update(
                """
                insert into catalog_review_item (id, created_at, kind, equipment_model_id, suggested_manufacturer_id, status)
                values (:id, :now, 'unknown-manufacturer', :model, :suggested, 'open')""",
                new MapSqlParameterSource()
                    .addValue("id", UUID.randomUUID())
                    .addValue("now", Timestamp.from(now))
                    .addValue("model", candidate.id())
                    .addValue("suggested", contained.size() == 1 ? contained.iterator().next() : null)
            );
            review++;
        }
        return new int[] { assigned, review };
    }

    // --- Gym-Vorlagen (#135) ---

    private record TemplateRow(int position, String nameDe, String nameEn, String descriptionDe, String descriptionEn, String items, boolean active, boolean curated) {
        boolean sameAs(TemplateRow other) {
            return position == other.position && nameDe.equals(other.nameDe) && nameEn.equals(other.nameEn) && descriptionDe.equals(other.descriptionDe) &&
                descriptionEn.equals(other.descriptionEn) && items.equals(other.items) && active == other.active;
        }
    }

    /**
     * Gleicht die Gym-Vorlagen ab (ADR 0107): neue und geänderte Vorlagen samt Zeilen, Vorlagen ohne Zeile in der Datei
     * werden abgeschaltet; von der Administration gepflegte bleiben. Zeilen mit unbekanntem oder abgeschaltetem Typ zählen
     * als übersprungen. Danach die Typmodelle ({@link TypeModels}).
     */
    public Details importTemplates(TemplateFile file, Instant now) {
        Set<String> knownTypes = new HashSet<>(jdbc.queryForList("select id from device_type where active", Map.of(), String.class));
        Map<String, TemplateRow> existing = new LinkedHashMap<>();
        Map<String, StringBuilder> existingItems = new HashMap<>();
        jdbc.query(
            "select template_id, device_type_id, quantity, area_de, area_en from gym_template_item order by template_id, position",
            Map.of(),
            rs -> {
                existingItems
                    .computeIfAbsent(rs.getString(1), key -> new StringBuilder())
                    .append(rs.getString(2))
                    .append('|')
                    .append(rs.getInt(3))
                    .append('|')
                    .append(rs.getString(4))
                    .append('|')
                    .append(rs.getString(5))
                    .append('\n');
            }
        );
        jdbc.query(
            "select id, position, name_de, name_en, description_de, description_en, active, curated_at from gym_template",
            Map.of(),
            rs -> {
                String id = rs.getString("id");
                existing.put(
                    id,
                    new TemplateRow(
                        rs.getInt("position"),
                        rs.getString("name_de"),
                        rs.getString("name_en"),
                        rs.getString("description_de"),
                        rs.getString("description_en"),
                        existingItems.getOrDefault(id, new StringBuilder()).toString(),
                        rs.getBoolean("active"),
                        rs.getTimestamp("curated_at") != null
                    )
                );
            }
        );
        List<String> created = new ArrayList<>();
        List<String> updated = new ArrayList<>();
        List<String> removed = new ArrayList<>();
        int unchanged = 0;
        int kept = 0;
        int skipped = 0;
        int position = 0;
        Set<String> inFile = new HashSet<>();
        for (Template template : file.templates()) {
            position++;
            inFile.add(template.id());
            List<TemplateItem> items = new ArrayList<>();
            for (TemplateItem item : template.items()) {
                if (knownTypes.contains(item.deviceType())) {
                    items.add(item);
                } else {
                    skipped++;
                }
            }
            StringBuilder itemKey = new StringBuilder();
            for (TemplateItem item : items) {
                itemKey.append(item.deviceType()).append('|').append(item.quantity()).append('|').append(item.areaDe()).append('|').append(item.areaEn()).append('\n');
            }
            TemplateRow next = new TemplateRow(position, template.nameDe(), template.nameEn(), template.descriptionDe(), template.descriptionEn(), itemKey.toString(), true, false);
            TemplateRow before = existing.get(template.id());
            if (before != null && before.curated()) {
                kept++;
                continue;
            }
            if (before != null && before.sameAs(next)) {
                unchanged++;
                continue;
            }
            MapSqlParameterSource params = new MapSqlParameterSource()
                .addValue("id", template.id())
                .addValue("now", Timestamp.from(now))
                .addValue("position", position)
                .addValue("nameDe", template.nameDe())
                .addValue("nameEn", template.nameEn())
                .addValue("descriptionDe", template.descriptionDe())
                .addValue("descriptionEn", template.descriptionEn());
            jdbc.update(
                """
                insert into gym_template (id, version, updated_at, position, name_de, name_en, description_de, description_en, active)
                values (:id, 0, :now, :position, :nameDe, :nameEn, :descriptionDe, :descriptionEn, true)
                on conflict (id) do update set version = gym_template.version + 1, updated_at = :now, position = :position, name_de = :nameDe,
                  name_en = :nameEn, description_de = :descriptionDe, description_en = :descriptionEn, active = true""",
                params
            );
            jdbc.update("delete from gym_template_item where template_id = :id", params);
            int itemPosition = 0;
            for (TemplateItem item : items) {
                jdbc.update(
                    """
                    insert into gym_template_item (template_id, device_type_id, position, quantity, area_de, area_en)
                    values (:template, :type, :position, :quantity, :areaDe, :areaEn)""",
                    new MapSqlParameterSource()
                        .addValue("template", template.id())
                        .addValue("type", item.deviceType())
                        .addValue("position", ++itemPosition)
                        .addValue("quantity", item.quantity())
                        .addValue("areaDe", item.areaDe())
                        .addValue("areaEn", item.areaEn())
                );
            }
            (before == null ? created : updated).add(template.id());
        }
        for (Map.Entry<String, TemplateRow> entry : existing.entrySet()) {
            if (inFile.contains(entry.getKey()) || !entry.getValue().active()) {
                continue;
            }
            if (entry.getValue().curated()) {
                kept++;
                continue;
            }
            jdbc.update(
                "update gym_template set active = false, version = version + 1, updated_at = :now where id = :id",
                new MapSqlParameterSource("id", entry.getKey()).addValue("now", Timestamp.from(now))
            );
            removed.add(entry.getKey());
        }
        TypeModels.Result models = syncTypeModels(now);
        Result result = new Result(created.size(), updated.size(), removed.size(), unchanged, kept, skipped, 0, 0, models.gyms());
        finish("templates_version", file.version(), result.changed() || models.created() + models.updated() > 0);
        return new Details(result, Set.of(), created, updated, removed);
    }

    /** Typmodelle aller Gerätetypen abgleichen (nach jeder Änderung an Typen oder Zuordnung). */
    public TypeModels.Result syncTypeModels(Instant now) {
        return TypeModels.sync(jdbc, now);
    }

    // --- gemeinsam ---

    /** Merkt Gyms mit Geräten dieser Typen zur Neuberechnung vor (sofort fällig). */
    private int markDue(Set<String> types, Instant now) {
        if (types.isEmpty()) {
            return 0;
        }
        List<UUID> gyms = jdbc.queryForList(
            "select distinct ge.gym_id from gym_equipment ge join equipment_model m on m.id = ge.equipment_model_id where m.device_type_id in (:types)",
            new MapSqlParameterSource("types", types),
            UUID.class
        );
        for (UUID gym : gyms) {
            jdbc.update(
                """
                insert into gym_executability (gym_id, due_at) values (:gym, :now)
                on conflict (gym_id) do update set due_at = coalesce(gym_executability.due_at, excluded.due_at)""",
                new MapSqlParameterSource("gym", gym).addValue("now", Timestamp.from(now))
            );
        }
        return gyms.size();
    }

    private void finish(String column, String version, boolean changed) {
        jdbc.update(
            "update equipment_catalog_state set " + column + " = :version, revision = revision + :step where id = 1",
            new MapSqlParameterSource("version", version).addValue("step", changed ? 1 : 0)
        );
    }

    /** Erhöht die Revision nach einer Änderung durch die Administration. */
    public void bumpRevision() {
        jdbc.update("update equipment_catalog_state set revision = revision + 1 where id = 1", Map.of());
    }

    private static String canonical(String json) {
        return JSON.readTree(json).toString();
    }

    private static boolean same(BigDecimal a, BigDecimal b) {
        return a == null ? b == null : b != null && a.compareTo(b) == 0;
    }
}
