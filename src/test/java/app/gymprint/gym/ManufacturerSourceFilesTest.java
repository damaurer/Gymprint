package app.gymprint.gym;

import static org.assertj.core.api.Assertions.assertThat;

import app.gymprint.gym.domain.EquipmentEnums;
import app.gymprint.gym.domain.EquipmentEnums.Wire;
import java.io.IOException;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import java.util.Set;
import org.junit.jupiter.api.Test;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Vorlage der Herstellerliste, erfundene Beispieldaten und normierte Zwischenform (#131, ADR 0103) passen zusammen und
 * verwenden die Werte, die der Gerätekatalog kennt. #133 baut den Datei-Adapter gegen genau diese Dateien.
 */
class ManufacturerSourceFilesTest {

    private static final Path TEMPLATE = Path.of("docs/hersteller/produktliste-vorlage.csv");
    private static final Path SAMPLE = Path.of("docs/hersteller/beispiel/beispielwerk-produktliste.csv");
    private static final Path SCHEMA = Path.of("docs/formate/hersteller-zwischenform.schema.json");

    private static final List<String> COLUMNS = List.of(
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

    @Test
    void theTemplateHasExactlyTheDocumentedColumns() throws IOException {
        List<String> lines = Files.readAllLines(TEMPLATE, StandardCharsets.UTF_8);
        assertThat(lines).hasSize(1);
        assertThat(Arrays.asList(lines.getFirst().split(",", -1))).containsExactlyElementsOf(COLUMNS);
    }

    @Test
    void theSchemaUsesTheValuesOfTheEquipmentCatalog() throws IOException {
        JsonNode properties = JsonMapper.builder().build().readTree(Files.readString(SCHEMA)).get("properties");
        assertThat(values(properties.get("weightKind").get("enum"))).containsExactlyElementsOf(
            wires(EquipmentEnums.WeightKind.values())
        );
        assertThat(values(properties.get("status").get("enum"))).containsExactlyElementsOf(
            wires(EquipmentEnums.ModelStatus.values())
        );
    }

    @Test
    void everySampleRowIsValidAndTheSampleCoversTheSpecialCases() throws IOException {
        List<String> lines = Files.readAllLines(SAMPLE, StandardCharsets.UTF_8);
        assertThat(lines.getFirst()).isEqualTo(Files.readAllLines(TEMPLATE, StandardCharsets.UTF_8).getFirst());
        List<String[]> rows = lines.stream().skip(1).map(line -> line.split(",", -1)).toList();
        assertThat(rows).isNotEmpty();

        Set<String> weightKinds = Set.copyOf(wires(EquipmentEnums.WeightKind.values()));
        Set<String> statuses = Set.copyOf(wires(EquipmentEnums.ModelStatus.values()));
        for (String[] row : rows) {
            assertThat(row).hasSize(COLUMNS.size());
            assertThat(field(row, "model_name")).isNotBlank();
            assertThat(field(row, "article_number") + field(row, "external_id")).isNotBlank();
            assertThat(statuses).contains(field(row, "status"));
            String kind = field(row, "weight_kind");
            assertThat(kind.isEmpty() || weightKinds.contains(kind)).isTrue();
            assertThat(Set.of("", "kg", "lb")).contains(field(row, "weight_unit"));
            if (!field(row, "weight_min").isEmpty()) {
                BigDecimal min = new BigDecimal(field(row, "weight_min"));
                BigDecimal max = new BigDecimal(field(row, "weight_max"));
                assertThat(min).isLessThanOrEqualTo(max);
                assertThat(new BigDecimal(field(row, "weight_step"))).isPositive();
            }
        }

        assertThat(rows).anyMatch(row -> field(row, "weight_unit").equals("lb"));
        assertThat(rows).anyMatch(row -> field(row, "status").equals("discontinued"));
        assertThat(rows).anyMatch(row -> field(row, "weight_kind").equals("bodyweight") && field(row, "weight_min").isEmpty());
        assertThat(rows).anyMatch(row -> field(row, "exercises").contains("|"));
    }

    private static String field(String[] row, String column) {
        return row[COLUMNS.indexOf(column)];
    }

    private static List<String> values(JsonNode array) {
        return array.valueStream().filter(node -> !node.isNull()).map(JsonNode::asString).toList();
    }

    private static List<String> wires(Wire[] values) {
        return Arrays.stream(values).map(Wire::wire).toList();
    }
}
