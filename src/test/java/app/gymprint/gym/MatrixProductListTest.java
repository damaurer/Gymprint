package app.gymprint.gym;

import static org.assertj.core.api.Assertions.assertThat;

import app.gymprint.gym.domain.GymSearchText;
import app.gymprint.gym.service.manufacturer.FileManufacturerAdapter;
import app.gymprint.gym.service.manufacturer.ManufacturerAdapter;
import app.gymprint.gym.service.manufacturer.ManufacturerRecord;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import org.junit.jupiter.api.Test;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Eigene Modellliste von Matrix (ADR 0117): Format der Vorlage, nur Namen ohne Gewichtsangaben, und jeder Typtext trifft
 * einen Gerätetyp genau, außer den bewusst offenen, die der Abgleich als {@code unknown-type} in die Prüfliste legt.
 */
class MatrixProductListTest {

    private static final Path LIST = Path.of("docs/hersteller/matrix/matrix-produktliste.csv");
    private static final Path TEMPLATE = Path.of("docs/hersteller/produktliste-vorlage.csv");
    private static final Path TYPES = Path.of("docs/daten/geraetetypen.json");
    private static final Path SOURCES = Path.of("docs/hersteller/quellen.md");

    /** Typtexte ohne Gerätetyp; ein neuer Gerätetyp für einen davon nimmt ihn hier heraus. */
    private static final Set<String> OPEN_TYPES = Set.of(
        "Functional training rig",
        "Resisted push trainer",
        "Shoulder press bench station",
        "Sled treadmill",
        "Squat lunge machine",
        "Total body cycle"
    );

    @Test
    void theListReadsWithoutErrorsInTheTemplateFormat() throws IOException {
        assertThat(Files.readAllLines(LIST, StandardCharsets.UTF_8).getFirst()).isEqualTo(
            Files.readAllLines(TEMPLATE, StandardCharsets.UTF_8).getFirst()
        );
        ManufacturerAdapter.Result result = read();
        assertThat(result.errors()).isEmpty();
        assertThat(result.records()).hasSizeGreaterThan(200);
    }

    @Test
    void theListHoldsOnlyNamesAndNoWeights() throws IOException {
        for (ManufacturerRecord record : read().records()) {
            assertThat(record.modelName()).isNotBlank();
            assertThat(record.productLine()).isNotBlank();
            assertThat(record.status()).isEqualTo("current");
            assertThat(record.weightKind()).isNull();
            assertThat(record.weightMinKg()).isNull();
            assertThat(record.weightMaxKg()).isNull();
            assertThat(record.weightStepKg()).isNull();
            assertThat(record.adjustments()).isEmpty();
            assertThat(record.exercises()).isEmpty();
        }
    }

    @Test
    void everyTypeHintMatchesADeviceTypeExceptTheOpenOnes() throws IOException {
        Set<String> names = new HashSet<>();
        JsonNode types = JsonMapper.builder().build().readTree(Files.readString(TYPES)).get("deviceTypes");
        for (JsonNode type : types) {
            names.add(GymSearchText.normalize(type.get("nameDe").asString()));
            names.add(GymSearchText.normalize(type.get("nameEn").asString()));
            type.get("synonyms").forEach(synonym -> names.add(GymSearchText.normalize(synonym.asString())));
        }
        Set<String> unmatched = new TreeSet<>();
        for (ManufacturerRecord record : read().records()) {
            if (!names.contains(GymSearchText.normalize(record.typeHint()))) {
                unmatched.add(record.typeHint());
            }
        }
        assertThat(unmatched).containsExactlyInAnyOrderElementsOf(OPEN_TYPES);
    }

    @Test
    void theSourceIsDocumentedWithTheLicenseAnchor() throws IOException {
        assertThat(Files.readString(SOURCES)).contains("### Matrix: eigene Modellliste");
    }

    private static ManufacturerAdapter.Result read() throws IOException {
        return new FileManufacturerAdapter().read(Files.readAllBytes(LIST), Map.of());
    }
}
