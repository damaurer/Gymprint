package app.gymprint.gym.service.catalog;

import app.gymprint.exercise.domain.Equipment;
import app.gymprint.gym.domain.EquipmentEnums;
import app.gymprint.gym.domain.EquipmentEnums.WeightKind;
import app.gymprint.gym.domain.EquipmentType;
import app.gymprint.gym.domain.GymSearchText;
import java.io.IOException;
import java.io.InputStream;
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;
import java.util.stream.Collectors;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Datendateien des Gerätekatalogs (#132, ADR 0104): Gerätetypen ({@code docs/daten/geraetetypen.json}), globale
 * Zuordnung ({@code geraetetypen-uebungen.json}) und Hersteller ({@code hersteller.json}), Aufbau in den Schemas unter
 * {@code docs/formate/}. Wie bei der Übungsdatei bricht jeder Fehler den Import ab, bevor etwas geschrieben wird.
 * Fehlermeldungen nennen nur Feld und ID, nie freie Texte aus der Datei.
 */
public final class EquipmentCatalogFiles {

    static final Pattern TYPE_ID = Pattern.compile("eq-[a-z0-9]+(-[a-z0-9]+)*");
    static final Pattern EXERCISE_ID = Pattern.compile("ex-[a-z0-9]+(-[a-z0-9]+)*");
    static final Pattern TEMPLATE_ID = Pattern.compile("tpl-[a-z0-9]+(-[a-z0-9]+)*");
    static final Pattern MANUFACTURER_ID = Pattern.compile("mf-[a-z0-9]+(-[a-z0-9]+)*");
    static final Pattern COUNTRY = Pattern.compile("[A-Z]{2}");
    static final Pattern WIKIDATA = Pattern.compile("Q[1-9][0-9]*");
    static final int MAX_NAME = 100;
    static final int MAX_MANUFACTURER_NAME = 200;
    static final BigDecimal MAX_WEIGHT = new BigDecimal("1000");

    /** Art der Datei, wie in {@code equipment_catalog_import.kind}. */
    public enum Kind {
        DEVICE_TYPES("device-types", "deviceTypes"),
        ASSIGNMENTS("assignments", "assignments"),
        MANUFACTURERS("manufacturers", "manufacturers"),
        TEMPLATES("templates", "templates");

        private final String wire;
        private final String key;

        Kind(String wire, String key) {
            this.wire = wire;
            this.key = key;
        }

        public String wire() {
            return wire;
        }
    }

    private EquipmentCatalogFiles() {}

    public record Adjustment(String nameDe, String nameEn) {}

    public record DeviceType(
        String id,
        String kind,
        String nameDe,
        String nameEn,
        List<String> libraryEquipment,
        String weightKind,
        BigDecimal weightMin,
        BigDecimal weightMax,
        BigDecimal weightStep,
        List<Adjustment> adjustments,
        List<String> synonyms
    ) {}

    public record DeviceTypeFile(String version, List<DeviceType> types) {}

    /** Zuordnung; {@code role} {@code required}, {@code optional} oder {@code none} (dann ohne Typ, wird nicht gespeichert). */
    public record Assignment(String exercise, String deviceType, String role, String basis) {}

    public record AssignmentFile(String version, List<Assignment> assignments) {}

    public record Manufacturer(String id, String name, String country, String website, String wikidataId, String source, List<String> aliases) {}

    public record ManufacturerFile(String version, List<Manufacturer> manufacturers) {}

    /** Gerätetyp einer Gym-Vorlage mit Standardanzahl und Bereich (#135, ADR 0107). */
    public record TemplateItem(String deviceType, int quantity, String areaDe, String areaEn) {}

    public record Template(String id, String nameDe, String nameEn, String descriptionDe, String descriptionEn, List<TemplateItem> items) {}

    public record TemplateFile(String version, List<Template> templates) {}

    /** Gelesene Datei einer der drei Arten. */
    public sealed interface Parsed permits ParsedTypes, ParsedAssignments, ParsedManufacturers, ParsedTemplates {
        Kind kind();

        String version();
    }

    public record ParsedTypes(DeviceTypeFile file) implements Parsed {
        public Kind kind() {
            return Kind.DEVICE_TYPES;
        }

        public String version() {
            return file.version();
        }
    }

    public record ParsedAssignments(AssignmentFile file) implements Parsed {
        public Kind kind() {
            return Kind.ASSIGNMENTS;
        }

        public String version() {
            return file.version();
        }
    }

    public record ParsedManufacturers(ManufacturerFile file) implements Parsed {
        public Kind kind() {
            return Kind.MANUFACTURERS;
        }

        public String version() {
            return file.version();
        }
    }

    public record ParsedTemplates(TemplateFile file) implements Parsed {
        public Kind kind() {
            return Kind.TEMPLATES;
        }

        public String version() {
            return file.version();
        }
    }

    /** Liest eine hochgeladene Datei; die Art ergibt sich aus dem Schlüssel der Liste. */
    public static Parsed read(InputStream input) throws IOException {
        JsonNode root = JsonMapper.builder().build().readTree(input);
        if (root == null || !root.isObject()) {
            throw new IllegalArgumentException("not an object");
        }
        List<Kind> kinds = Arrays.stream(Kind.values()).filter(kind -> root.has(kind.key)).toList();
        if (kinds.size() != 1) {
            throw new IllegalArgumentException("unknown catalog file");
        }
        return switch (kinds.getFirst()) {
            case DEVICE_TYPES -> new ParsedTypes(deviceTypes(root));
            case ASSIGNMENTS -> new ParsedAssignments(assignments(root));
            case MANUFACTURERS -> new ParsedManufacturers(manufacturers(root));
            case TEMPLATES -> new ParsedTemplates(templates(root));
        };
    }

    public static DeviceTypeFile readDeviceTypes(InputStream input) throws IOException {
        return deviceTypes(JsonMapper.builder().build().readTree(input));
    }

    public static AssignmentFile readAssignments(InputStream input) throws IOException {
        return assignments(JsonMapper.builder().build().readTree(input));
    }

    public static ManufacturerFile readManufacturers(InputStream input) throws IOException {
        return manufacturers(JsonMapper.builder().build().readTree(input));
    }

    public static TemplateFile readTemplates(InputStream input) throws IOException {
        return templates(JsonMapper.builder().build().readTree(input));
    }

    /**
     * Gym-Vorlagen (#135): je Vorlage jeder Typ höchstens einmal, Anzahl 1 bis 99. Ob die Typen existieren, prüft erst der
     * Abgleich gegen die Datenbank (unbekannte zählen als übersprungen).
     */
    static TemplateFile templates(JsonNode root) {
        String version = version(root);
        List<Template> templates = new ArrayList<>();
        Set<String> ids = new HashSet<>();
        Set<String> names = new HashSet<>();
        JsonNode list = array(root, "templates");
        if (list.isEmpty() || list.size() > 50) {
            throw new IllegalArgumentException("invalid number of templates");
        }
        for (JsonNode node : list) {
            String id = pattern(node, "id", TEMPLATE_ID, "templates");
            if (!ids.add(id)) {
                throw new IllegalArgumentException("duplicate template " + id);
            }
            String nameDe = text(node, "nameDe", id, MAX_NAME);
            if (!names.add(GymSearchText.normalize(nameDe))) {
                throw new IllegalArgumentException("duplicate template name in " + id);
            }
            List<TemplateItem> items = new ArrayList<>();
            Set<String> types = new HashSet<>();
            for (JsonNode item : array(node, "items")) {
                String type = pattern(item, "deviceType", TYPE_ID, id);
                if (!types.add(type)) {
                    throw new IllegalArgumentException("duplicate device type " + type + " in " + id);
                }
                JsonNode quantity = item.get("quantity");
                if (quantity == null || !quantity.isIntegralNumber() || quantity.asInt() < 1 || quantity.asInt() > 99) {
                    throw new IllegalArgumentException("invalid quantity in " + id);
                }
                items.add(new TemplateItem(type, quantity.asInt(), text(item, "areaDe", id, MAX_NAME), text(item, "areaEn", id, MAX_NAME)));
            }
            if (items.isEmpty() || items.size() > 200) {
                throw new IllegalArgumentException("invalid number of items in " + id);
            }
            templates.add(
                new Template(id, nameDe, text(node, "nameEn", id, MAX_NAME), text(node, "descriptionDe", id, 200), text(node, "descriptionEn", id, 200), List.copyOf(items))
            );
        }
        return new TemplateFile(version, List.copyOf(templates));
    }

    static DeviceTypeFile deviceTypes(JsonNode root) {
        String version = version(root);
        Set<String> kinds = Arrays.stream(EquipmentType.values()).map(EquipmentType::id).collect(Collectors.toSet());
        Set<String> equipment = Arrays.stream(Equipment.values()).map(Equipment::wire).collect(Collectors.toSet());
        List<DeviceType> types = new ArrayList<>();
        Set<String> ids = new HashSet<>();
        Map<String, String> synonymOwner = new HashMap<>();
        JsonNode list = array(root, "deviceTypes");
        if (list.isEmpty()) {
            throw new IllegalArgumentException("no device types");
        }
        for (JsonNode node : list) {
            String id = pattern(node, "id", TYPE_ID, "deviceTypes");
            if (!ids.add(id)) {
                throw new IllegalArgumentException("duplicate device type " + id);
            }
            String kind = text(node, "kind", id, 40);
            if (!kinds.contains(kind)) {
                throw new IllegalArgumentException("unknown kind in " + id);
            }
            List<String> library = strings(node, "libraryEquipment", id, 40, 30);
            if (library.isEmpty() || !equipment.containsAll(library) || Set.copyOf(library).size() != library.size()) {
                throw new IllegalArgumentException("invalid libraryEquipment in " + id);
            }
            String weightKind = optionalText(node, "weightKind", id, 16);
            if (weightKind != null) {
                try {
                    EquipmentEnums.parse(WeightKind.class, weightKind);
                } catch (IllegalArgumentException e) {
                    throw new IllegalArgumentException("invalid weightKind in " + id);
                }
            }
            BigDecimal min = weight(node, "weightMin", id);
            BigDecimal max = weight(node, "weightMax", id);
            BigDecimal step = weight(node, "weightStep", id);
            if (min != null && max != null && min.compareTo(max) > 0) {
                throw new IllegalArgumentException("weightMin above weightMax in " + id);
            }
            List<Adjustment> adjustments = new ArrayList<>();
            for (JsonNode adjustment : array(node, "adjustments")) {
                adjustments.add(new Adjustment(text(adjustment, "nameDe", id, MAX_NAME), text(adjustment, "nameEn", id, MAX_NAME)));
            }
            if (adjustments.size() > 20) {
                throw new IllegalArgumentException("too many adjustments in " + id);
            }
            List<String> synonyms = strings(node, "synonyms", id, MAX_NAME, 30);
            for (String synonym : synonyms) {
                String key = GymSearchText.normalize(synonym);
                if (key.isEmpty()) {
                    throw new IllegalArgumentException("empty synonym in " + id);
                }
                String owner = synonymOwner.putIfAbsent(key, id);
                if (owner != null && !owner.equals(id)) {
                    throw new IllegalArgumentException("synonym of " + id + " already used by " + owner);
                }
            }
            types.add(
                new DeviceType(
                    id,
                    kind,
                    text(node, "nameDe", id, MAX_NAME),
                    text(node, "nameEn", id, MAX_NAME),
                    library,
                    weightKind,
                    min,
                    max,
                    step,
                    List.copyOf(adjustments),
                    synonyms
                )
            );
        }
        return new DeviceTypeFile(version, List.copyOf(types));
    }

    static AssignmentFile assignments(JsonNode root) {
        String version = version(root);
        List<Assignment> assignments = new ArrayList<>();
        Set<String> seen = new HashSet<>();
        Set<String> none = new HashSet<>();
        Set<String> typed = new HashSet<>();
        for (JsonNode node : array(root, "assignments")) {
            String exercise = pattern(node, "exercise", EXERCISE_ID, "assignments");
            String role = text(node, "role", exercise, 16);
            String basis = text(node, "basis", exercise, 16);
            if (!Set.of("regel", "entschieden").contains(basis)) {
                throw new IllegalArgumentException("invalid basis for " + exercise);
            }
            String deviceType = node.has("deviceType") && !node.get("deviceType").isNull() ? pattern(node, "deviceType", TYPE_ID, exercise) : null;
            switch (role) {
                case "none" -> {
                    if (deviceType != null || !none.add(exercise)) {
                        throw new IllegalArgumentException("invalid none for " + exercise);
                    }
                }
                case "required", "optional" -> {
                    if (deviceType == null || !seen.add(exercise + " " + deviceType)) {
                        throw new IllegalArgumentException("invalid or duplicate assignment for " + exercise);
                    }
                    typed.add(exercise);
                }
                default -> throw new IllegalArgumentException("invalid role for " + exercise);
            }
            assignments.add(new Assignment(exercise, deviceType, role, basis));
        }
        none.retainAll(typed);
        if (!none.isEmpty()) {
            throw new IllegalArgumentException("none and device type for " + none.iterator().next());
        }
        return new AssignmentFile(version, List.copyOf(assignments));
    }

    static ManufacturerFile manufacturers(JsonNode root) {
        String version = version(root);
        List<Manufacturer> manufacturers = new ArrayList<>();
        Set<String> ids = new HashSet<>();
        Map<String, String> names = new HashMap<>();
        for (JsonNode node : array(root, "manufacturers")) {
            String id = pattern(node, "id", MANUFACTURER_ID, "manufacturers");
            if (!ids.add(id)) {
                throw new IllegalArgumentException("duplicate manufacturer " + id);
            }
            String name = text(node, "name", id, MAX_MANUFACTURER_NAME);
            String country = optionalText(node, "country", id, 2);
            if (country != null && !COUNTRY.matcher(country).matches()) {
                throw new IllegalArgumentException("invalid country in " + id);
            }
            String website = optionalText(node, "website", id, 300);
            if (website != null && !website.startsWith("https://")) {
                throw new IllegalArgumentException("invalid website in " + id);
            }
            String wikidata = optionalText(node, "wikidataId", id, 20);
            if (wikidata != null && !WIKIDATA.matcher(wikidata).matches()) {
                throw new IllegalArgumentException("invalid wikidataId in " + id);
            }
            String source = text(node, "source", id, 16);
            if (!Set.of("wikidata", "manuell").contains(source)) {
                throw new IllegalArgumentException("invalid source in " + id);
            }
            List<String> aliases = strings(node, "aliases", id, MAX_MANUFACTURER_NAME, 20);
            List<String> keys = new ArrayList<>();
            keys.add(name);
            keys.addAll(aliases);
            for (String key : keys) {
                String normalized = GymSearchText.normalize(key);
                if (normalized.isEmpty()) {
                    throw new IllegalArgumentException("empty name in " + id);
                }
                String owner = names.putIfAbsent(normalized, id);
                if (owner != null && !owner.equals(id)) {
                    throw new IllegalArgumentException("name of " + id + " already used by " + owner);
                }
            }
            manufacturers.add(new Manufacturer(id, name, country, website, wikidata, source, aliases));
        }
        return new ManufacturerFile(version, List.copyOf(manufacturers));
    }

    private static String version(JsonNode root) {
        if (root == null || !root.isObject()) {
            throw new IllegalArgumentException("not an object");
        }
        return text(root, "version", "file", 20);
    }

    private static JsonNode array(JsonNode node, String field) {
        JsonNode value = node.get(field);
        if (value == null || !value.isArray()) {
            throw new IllegalArgumentException("missing list " + field);
        }
        return value;
    }

    private static String text(JsonNode node, String field, String context, int max) {
        String value = optionalText(node, field, context, max);
        if (value == null) {
            throw new IllegalArgumentException("missing " + field + " in " + context);
        }
        return value;
    }

    private static String optionalText(JsonNode node, String field, String context, int max) {
        JsonNode value = node.get(field);
        if (value == null || value.isNull()) {
            return null;
        }
        if (!value.isString()) {
            throw new IllegalArgumentException("invalid " + field + " in " + context);
        }
        String text = value.asString().strip();
        if (text.isEmpty() || text.length() > max || text.contains("<") || text.contains(">")) {
            throw new IllegalArgumentException("invalid " + field + " in " + context);
        }
        return text;
    }

    private static String pattern(JsonNode node, String field, Pattern pattern, String context) {
        String value = text(node, field, context, 100);
        if (!pattern.matcher(value).matches()) {
            throw new IllegalArgumentException("invalid " + field + " in " + context);
        }
        return value;
    }

    private static List<String> strings(JsonNode node, String field, String context, int max, int count) {
        List<String> values = new ArrayList<>();
        for (JsonNode value : array(node, field)) {
            if (!value.isString()) {
                throw new IllegalArgumentException("invalid " + field + " in " + context);
            }
            String text = value.asString().strip();
            if (text.isEmpty() || text.length() > max || text.contains("<") || text.contains(">")) {
                throw new IllegalArgumentException("invalid " + field + " in " + context);
            }
            values.add(text);
        }
        if (values.size() > count || Set.copyOf(values).size() != values.size()) {
            throw new IllegalArgumentException("invalid " + field + " in " + context);
        }
        return List.copyOf(values);
    }

    private static BigDecimal weight(JsonNode node, String field, String context) {
        JsonNode value = node.get(field);
        if (value == null || value.isNull()) {
            return null;
        }
        if (!value.isNumber()) {
            throw new IllegalArgumentException("invalid " + field + " in " + context);
        }
        BigDecimal weight = value.decimalValue().stripTrailingZeros();
        if (weight.signum() < 0 || weight.compareTo(MAX_WEIGHT) > 0 || weight.scale() > 2) {
            throw new IllegalArgumentException("invalid " + field + " in " + context);
        }
        return weight.setScale(2, java.math.RoundingMode.UNNECESSARY);
    }
}
