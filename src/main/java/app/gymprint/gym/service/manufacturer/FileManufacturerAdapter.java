package app.gymprint.gym.service.manufacturer;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;
import org.springframework.stereotype.Component;

/**
 * Allgemeiner Datei-Adapter (#133, ADR 0103): CSV nach der Vorlage {@code docs/hersteller/produktliste-vorlage.csv}
 * oder Excel (xlsx, erstes Blatt). Fremde Spaltennamen ordnet die Spaltenzuordnung der Quelle zu, damit ein neuer
 * Hersteller nur Konfiguration braucht.
 *
 * <p>Regeln der Zwischenform: Gewichte in kg, {@code lb} wird umgerechnet und auf zwei Nachkommastellen gerundet; ohne
 * externe ID gilt die Artikelnummer, ohne beides wird die Zeile abgewiesen. Alles ist reiner Text mit Längengrenzen;
 * Zellen mit HTML-Zeichen, Steuerzeichen oder Formelanfang ({@code =}, {@code +}, {@code -}, {@code @}) weisen die Zeile
 * ab, ebenso eine doppelte externe ID.
 */
@Component
public class FileManufacturerAdapter implements ManufacturerAdapter {

    public static final String ID = "file";
    public static final int MAX_BYTES = 10 * 1024 * 1024;
    public static final int MAX_ROWS = 20_000;
    static final int MAX_CELL = 2_000;
    static final BigDecimal MAX_WEIGHT = new BigDecimal("1000");
    static final BigDecimal KG_PER_LB = new BigDecimal("0.45359237");

    /** Spalten der Vorlage; die Spaltenzuordnung einer Quelle nennt je Spalte den Namen in ihrer Datei. */
    public static final List<String> COLUMNS = List.of(
        "article_number",
        "model_name",
        "product_line",
        "equipment_type",
        "weight_kind",
        "weight_min",
        "weight_max",
        "weight_step",
        "weight_unit",
        "adjustments",
        "exercises",
        "status",
        "external_id"
    );

    static final Set<String> WEIGHT_KINDS = Set.of("plates", "stack", "set", "bodyweight");
    static final Set<String> STATUS = Set.of("current", "discontinued");
    private static final Pattern CONTROL = Pattern.compile("[\\p{Cntrl}&&[^\\t]]");

    @Override
    public String id() {
        return ID;
    }

    @Override
    public Result read(byte[] content, Map<String, String> columnMapping) {
        if (content == null || content.length == 0) {
            throw new ManufacturerFileException("empty");
        }
        if (content.length > MAX_BYTES) {
            throw new ManufacturerFileException("too-large");
        }
        List<List<String>> table = XlsxTable.looksLikeXlsx(content) ? XlsxTable.read(content, MAX_ROWS, MAX_CELL) : CsvTable.read(content, MAX_ROWS, MAX_CELL);
        if (table.isEmpty()) {
            throw new ManufacturerFileException("empty");
        }
        Map<String, Integer> index = header(table.getFirst(), columnMapping == null ? Map.of() : columnMapping);
        List<ManufacturerRecord> records = new ArrayList<>();
        List<RowError> errors = new ArrayList<>();
        Set<String> seen = new HashSet<>();
        for (int i = 1; i < table.size(); i++) {
            List<String> cells = table.get(i);
            int row = i + 1;
            if (cells.stream().allMatch(String::isBlank)) {
                continue;
            }
            try {
                ManufacturerRecord record = record(row, cells, index);
                if (!seen.add(record.externalId())) {
                    errors.add(new RowError(row, "duplicate-id"));
                } else {
                    records.add(record);
                }
            } catch (RowException e) {
                errors.add(new RowError(row, e.reason));
            }
        }
        return new Result(records, errors);
    }

    /**
     * Formatprüfung beim Hochladen (#134): xlsx (Zip-Kopf) oder Text ohne NUL-Zeichen in den ersten 4 KB (CSV). Alles
     * andere (PDF, Bilder, alte xls-Dateien) wird sofort abgewiesen.
     */
    public static boolean looksLikeTable(byte[] content) {
        if (XlsxTable.looksLikeXlsx(content)) {
            return true;
        }
        for (int i = 0; i < Math.min(content.length, 4096); i++) {
            if (content[i] == 0) {
                return false;
            }
        }
        return !(content.length >= 4 && content[0] == '%' && content[1] == 'P' && content[2] == 'D' && content[3] == 'F');
    }

    /** Zielspalte der Vorlage mit der zugeordneten Spalte der Datei (oder {@code null}) und den ersten Werten. */
    public record ColumnPreview(String column, String fileColumn, List<String> samples) {}

    /** Vorschau der Spaltenzuordnung: je Zielspalte Treffer und erste Werte, dazu die nicht zugeordneten Spalten. */
    public record Columns(List<ColumnPreview> columns, List<String> unmapped) {}

    static final int PREVIEW_CELL = 80;

    /**
     * Vorschau der Spaltenzuordnung mit den ersten {@code rows} Zeilen (#134), auch wenn Pflichtspalten fehlen. Werte
     * werden auf {@value #PREVIEW_CELL} Zeichen gekürzt, Steuerzeichen entfernt; es sind nur Angaben des Herstellers.
     */
    public Columns columns(byte[] content, Map<String, String> columnMapping, int rows) {
        if (content == null || content.length == 0 || content.length > MAX_BYTES) {
            throw new ManufacturerFileException(content == null || content.length == 0 ? "empty" : "too-large");
        }
        List<List<String>> table = XlsxTable.looksLikeXlsx(content) ? XlsxTable.read(content, MAX_ROWS, MAX_CELL) : CsvTable.read(content, MAX_ROWS, MAX_CELL);
        if (table.isEmpty()) {
            throw new ManufacturerFileException("empty");
        }
        Map<String, String> mapping = columnMapping == null ? Map.of() : columnMapping;
        List<String> header = table.getFirst().stream().map(String::strip).toList();
        Map<String, Integer> byName = new HashMap<>();
        for (int i = 0; i < header.size(); i++) {
            String name = header.get(i).toLowerCase(Locale.ROOT);
            if (!name.isEmpty()) {
                byName.putIfAbsent(name, i);
            }
        }
        Set<Integer> used = new HashSet<>();
        List<ColumnPreview> columns = new ArrayList<>();
        for (String column : COLUMNS) {
            String name = mapping.getOrDefault(column, column);
            Integer position = name == null ? null : byName.get(name.strip().toLowerCase(Locale.ROOT));
            List<String> samples = new ArrayList<>();
            if (position != null) {
                used.add(position);
                for (int i = 1; i < table.size() && samples.size() < rows; i++) {
                    List<String> cells = table.get(i);
                    if (cells.stream().allMatch(String::isBlank)) {
                        continue;
                    }
                    samples.add(preview(position < cells.size() ? cells.get(position) : ""));
                }
            }
            columns.add(new ColumnPreview(column, position == null ? null : preview(header.get(position)), samples));
        }
        List<String> unmapped = new ArrayList<>();
        for (int i = 0; i < header.size(); i++) {
            if (!used.contains(i) && !header.get(i).isEmpty()) {
                unmapped.add(preview(header.get(i)));
            }
        }
        return new Columns(columns, unmapped);
    }

    private static String preview(String value) {
        String clean = CONTROL.matcher(value == null ? "" : value).replaceAll(" ").strip();
        return clean.length() > PREVIEW_CELL ? clean.substring(0, PREVIEW_CELL) + "…" : clean;
    }

    /** Spaltenpositionen je Zielspalte; Pflicht sind der Modellname und Artikelnummer oder externe ID. */
    private static Map<String, Integer> header(List<String> header, Map<String, String> mapping) {
        Map<String, Integer> byName = new HashMap<>();
        for (int i = 0; i < header.size(); i++) {
            String name = header.get(i).strip().toLowerCase(Locale.ROOT);
            if (!name.isEmpty()) {
                byName.putIfAbsent(name, i);
            }
        }
        Map<String, Integer> index = new HashMap<>();
        for (String column : COLUMNS) {
            String name = mapping.getOrDefault(column, column);
            Integer position = name == null ? null : byName.get(name.strip().toLowerCase(Locale.ROOT));
            if (position != null) {
                index.put(column, position);
            }
        }
        if (!index.containsKey("model_name") || (!index.containsKey("article_number") && !index.containsKey("external_id"))) {
            throw new ManufacturerFileException("missing-column");
        }
        return index;
    }

    private static ManufacturerRecord record(int row, List<String> cells, Map<String, Integer> index) {
        String article = text(cells, index, "article_number", 100);
        String external = text(cells, index, "external_id", 100);
        if (external == null) {
            external = article;
        }
        if (external == null) {
            throw new RowException("missing-id");
        }
        String name = text(cells, index, "model_name", 200);
        if (name == null) {
            throw new RowException("missing-name");
        }
        String weightKind = lower(text(cells, index, "weight_kind", 20));
        if (weightKind != null && !WEIGHT_KINDS.contains(weightKind)) {
            throw new RowException("weight-kind");
        }
        String unit = lower(text(cells, index, "weight_unit", 10));
        if (unit != null && !unit.equals("kg") && !unit.equals("lb") && !unit.equals("lbs")) {
            throw new RowException("weight-unit");
        }
        boolean pounds = unit != null && unit.startsWith("lb");
        BigDecimal min = weight(cells, index, "weight_min", pounds);
        BigDecimal max = weight(cells, index, "weight_max", pounds);
        BigDecimal step = weight(cells, index, "weight_step", pounds);
        if (min != null && max != null && min.compareTo(max) > 0) {
            throw new RowException("weight-range");
        }
        if (step != null && step.signum() <= 0) {
            throw new RowException("weight-step");
        }
        String status = lower(text(cells, index, "status", 20));
        if (status == null) {
            status = "current";
        } else if (!STATUS.contains(status)) {
            throw new RowException("status");
        }
        List<String> adjustments = list(cells, index, "adjustments", 20, 100);
        List<String> exercises = list(cells, index, "exercises", 50, 200);
        return new ManufacturerRecord(
            row,
            external,
            article,
            text(cells, index, "product_line", 200),
            name,
            text(cells, index, "equipment_type", 200),
            weightKind,
            min,
            max,
            step,
            adjustments,
            exercises,
            status
        );
    }

    private static String text(List<String> cells, Map<String, Integer> index, String column, int max) {
        Integer position = index.get(column);
        if (position == null || position >= cells.size()) {
            return null;
        }
        return clean(cells.get(position), max);
    }

    /** Reiner Text: kein HTML, keine Steuerzeichen, keine Formel; leer = {@code null}. */
    static String clean(String raw, int max) {
        String value = raw == null ? "" : raw.strip();
        if (value.isEmpty()) {
            return null;
        }
        char first = value.charAt(0);
        if (first == '=' || first == '+' || first == '-' || first == '@') {
            throw new RowException("formula");
        }
        if (value.indexOf('<') >= 0 || value.indexOf('>') >= 0 || CONTROL.matcher(value).find()) {
            throw new RowException("markup");
        }
        if (value.length() > max) {
            throw new RowException("too-long");
        }
        return value;
    }

    private static List<String> list(List<String> cells, Map<String, Integer> index, String column, int maxItems, int maxLength) {
        String value = text(cells, index, column, MAX_CELL);
        if (value == null) {
            return List.of();
        }
        List<String> items = new ArrayList<>();
        for (String part : value.split("\\|")) {
            String item = clean(part, maxLength);
            if (item != null && !items.contains(item)) {
                items.add(item);
            }
        }
        if (items.size() > maxItems) {
            throw new RowException("too-many-items");
        }
        return items;
    }

    private static BigDecimal weight(List<String> cells, Map<String, Integer> index, String column, boolean pounds) {
        String value = text(cells, index, column, 20);
        if (value == null) {
            return null;
        }
        String number = value.indexOf('.') < 0 ? value.replace(',', '.') : value;
        BigDecimal parsed;
        try {
            parsed = new BigDecimal(number);
        } catch (NumberFormatException e) {
            throw new RowException("weight-number");
        }
        BigDecimal kg = (pounds ? parsed.multiply(KG_PER_LB) : parsed).setScale(2, RoundingMode.HALF_UP);
        if (kg.signum() < 0 || kg.compareTo(MAX_WEIGHT) > 0) {
            throw new RowException("weight-number");
        }
        return kg;
    }

    private static String lower(String value) {
        return value == null ? null : value.toLowerCase(Locale.ROOT);
    }

    /** Fehler einer Zeile mit festem Schlüssel. */
    static final class RowException extends RuntimeException {

        final String reason;

        RowException(String reason) {
            super(reason, null, false, false);
            this.reason = reason;
        }
    }
}
