package app.gymprint.gym.catalog;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import app.gymprint.exercise.domain.Equipment;
import app.gymprint.gym.domain.EquipmentEnums;
import app.gymprint.gym.domain.EquipmentType;
import app.gymprint.gym.domain.GymSearchText;
import app.gymprint.gym.service.catalog.DeviceTypeMatcher;
import app.gymprint.gym.service.catalog.EquipmentCatalogFiles;
import app.gymprint.gym.service.catalog.EquipmentCatalogFiles.AssignmentFile;
import app.gymprint.gym.service.catalog.EquipmentCatalogFiles.DeviceType;
import app.gymprint.gym.service.catalog.EquipmentCatalogFiles.DeviceTypeFile;
import app.gymprint.gym.service.catalog.EquipmentCatalogFiles.ManufacturerFile;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Stream;
import org.junit.jupiter.api.Test;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Die Dateien des Gerätekatalogs (#132, ADR 0104) sind gültig, passen zu ihren Schemata und zum Code, und die
 * Synonyme decken die Gerätearten der Beispiel-Herstellerliste aus #131 ab.
 */
class EquipmentCatalogFilesTest {

    private static final Path TYPES = Path.of("docs/daten/geraetetypen.json");
    private static final Path ASSIGNMENTS = Path.of("docs/daten/geraetetypen-uebungen.json");
    private static final Path MANUFACTURERS = Path.of("docs/daten/hersteller.json");
    private static final Path LIBRARY = Path.of("docs/daten/uebungen-grundbestand.json");
    private static final Path SAMPLE = Path.of("docs/hersteller/beispiel/beispielwerk-produktliste.csv");
    private static final Path TEMPLATES = Path.of("docs/daten/gym-vorlagen.json");
    private static final JsonMapper JSON = JsonMapper.builder().build();

    @Test
    void theFilesAreValidAndRecognisedByTheirContent() throws IOException {
        DeviceTypeFile types = types();
        assertThat(types.types()).hasSizeGreaterThan(100);
        assertThat(kind(TYPES)).isEqualTo(EquipmentCatalogFiles.Kind.DEVICE_TYPES);
        assertThat(kind(ASSIGNMENTS)).isEqualTo(EquipmentCatalogFiles.Kind.ASSIGNMENTS);
        assertThat(kind(MANUFACTURERS)).isEqualTo(EquipmentCatalogFiles.Kind.MANUFACTURERS);
        try (InputStream input = Files.newInputStream(MANUFACTURERS)) {
            ManufacturerFile makers = EquipmentCatalogFiles.readManufacturers(input);
            assertThat(makers.manufacturers()).hasSizeGreaterThanOrEqualTo(20);
        }
    }

    @Test
    void everyAssignmentNamesAKnownExerciseAndType() throws IOException {
        Set<String> typeIds = new HashSet<>();
        types().types().forEach(type -> typeIds.add(type.id()));
        Set<String> exercises = new HashSet<>();
        JSON.readTree(Files.readString(LIBRARY)).get("exercises").forEach(item -> exercises.add(item.get("id").asString()));
        AssignmentFile file;
        try (InputStream input = Files.newInputStream(ASSIGNMENTS)) {
            file = EquipmentCatalogFiles.readAssignments(input);
        }
        assertThat(file.assignments()).isNotEmpty().allSatisfy(assignment -> {
            assertThat(exercises).contains(assignment.exercise());
            if (!"none".equals(assignment.role())) {
                assertThat(typeIds).contains(assignment.deviceType());
            }
        });
        // Jede Übung der Bibliothek mit Gerät (Körpergewicht braucht keinen Typ, FR-11) ist zugeordnet oder steht in der Liste der offenen Fälle
        Set<String> assigned = new HashSet<>();
        file.assignments().forEach(assignment -> assigned.add(assignment.exercise()));
        String open = Files.readString(Path.of("docs/daten/geraetetypen-offen.md"));
        List<String> missing = new ArrayList<>();
        JSON.readTree(Files.readString(LIBRARY)).get("exercises").forEach(item -> {
            String id = item.get("id").asString();
            boolean needsDevice = !"bodyweight".equals(item.get("equipment").asString());
            if (needsDevice && !assigned.contains(id) && !open.contains(id)) {
                missing.add(id);
            }
        });
        assertThat(missing).isEmpty();
    }

    @Test
    void theSchemasUseTheValuesOfTheCode() throws IOException {
        JsonNode type = JSON.readTree(Files.readString(Path.of("docs/formate/geraetetypen.schema.json")))
            .get("properties").get("deviceTypes").get("items").get("properties");
        assertThat(values(type.get("kind").get("enum"))).containsExactlyElementsOf(
            Arrays.stream(EquipmentType.values()).map(EquipmentType::id).toList()
        );
        assertThat(values(type.get("libraryEquipment").get("items").get("enum"))).containsExactlyElementsOf(
            Arrays.stream(Equipment.values()).map(Equipment::wire).toList()
        );
        List<String> weightKinds = new ArrayList<>(Arrays.stream(EquipmentEnums.WeightKind.values()).map(EquipmentEnums.WeightKind::wire).toList());
        weightKinds.add(null);
        assertThat(values(type.get("weightKind").get("enum"))).containsExactlyElementsOf(weightKinds);
        // Jeder Typ gehört zu seiner Art: die Equipment-Klassen der Bibliothek passen zur Art des MVP
        for (DeviceType deviceType : types().types()) {
            EquipmentType kind = EquipmentType.of(deviceType.kind()).orElseThrow();
            assertThat(deviceType.libraryEquipment()).as(deviceType.id()).isNotEmpty();
            assertThat(kind).as(deviceType.id()).isNotNull();
        }
    }

    @Test
    void theSynonymsCoverTheTypesOfTheSampleManufacturerList() throws IOException {
        DeviceTypeMatcher matcher = matcher();
        List<String> lines = Files.readAllLines(SAMPLE, StandardCharsets.UTF_8);
        int column = Arrays.asList(lines.getFirst().split(",", -1)).indexOf("equipment_type");
        Set<String> sampleTypes = new HashSet<>();
        lines.stream().skip(1).map(line -> line.split(",", -1)[column]).forEach(sampleTypes::add);
        List<String> unmatched = sampleTypes.stream().filter(text -> matcher.suggest(null, text, null).isEmpty()).sorted().toList();
        assertThat(unmatched).isEmpty();
        // Genau gleich (nach GymSearchText) wie ein Name oder Synonym: alle bis auf die absichtlich ungewöhnliche Angabe,
        // die über den Vorschlag in die Prüfliste geht
        Set<String> names = new HashSet<>();
        types().types().forEach(type -> Stream.concat(Stream.of(type.nameDe(), type.nameEn()), type.synonyms().stream()).map(GymSearchText::normalize).forEach(names::add));
        assertThat(sampleTypes.stream().filter(text -> !names.contains(GymSearchText.normalize(text))).toList()).containsExactly("Hip Thrust Station Pro");
    }

    @Test
    void invalidFilesAreRejected() {
        assertThatThrownBy(() -> read("{\"version\":\"1\"}")).isInstanceOf(IllegalArgumentException.class);
        assertThatThrownBy(() -> read("{\"version\":\"1\",\"deviceTypes\":[{\"id\":\"EQ\"}]}")).isInstanceOf(IllegalArgumentException.class);
        assertThatThrownBy(() -> read("{\"version\":\"1\",\"manufacturers\":[{\"id\":\"mf-a\",\"name\":\"<b>\",\"country\":\"DE\",\"source\":\"manuell\",\"aliases\":[]}]}"))
            .isInstanceOf(IllegalArgumentException.class);
        assertThatThrownBy(() -> read("{\"version\":\"1\",\"assignments\":[{\"exercise\":\"ex-a\",\"deviceType\":\"eq-a\",\"role\":\"maybe\",\"basis\":\"regel\"}]}"))
            .isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void theTemplatesNameKnownTypesAndFollowTheirSchema() throws IOException {
        assertThat(kind(TEMPLATES)).isEqualTo(EquipmentCatalogFiles.Kind.TEMPLATES);
        Set<String> known = new HashSet<>();
        types().types().forEach(type -> known.add(type.id()));
        EquipmentCatalogFiles.TemplateFile file;
        try (InputStream input = Files.newInputStream(TEMPLATES)) {
            file = EquipmentCatalogFiles.readTemplates(input);
        }
        assertThat(file.templates()).extracting(EquipmentCatalogFiles.Template::id).contains("tpl-typical-gym", "tpl-small-studio", "tpl-home-gym");
        for (EquipmentCatalogFiles.Template template : file.templates()) {
            assertThat(template.items()).allSatisfy(item -> {
                assertThat(known).as(template.id()).contains(item.deviceType());
                assertThat(item.quantity()).isBetween(1, 99);
            });
        }
        JsonNode schema = JSON.readTree(Files.readString(Path.of("docs/formate/gym-vorlagen.schema.json")));
        assertThat(schema.get("properties").get("templates")).isNotNull();
        assertThatThrownBy(() -> read(
            "{\"version\":\"1\",\"templates\":[{\"id\":\"tpl-a\",\"nameDe\":\"A\",\"nameEn\":\"A\",\"descriptionDe\":\"\",\"descriptionEn\":\"\","
                + "\"items\":[{\"deviceType\":\"eq-a\",\"quantity\":1},{\"deviceType\":\"eq-a\",\"quantity\":2}]}]}"
        )).isInstanceOf(IllegalArgumentException.class);
    }

    static DeviceTypeMatcher matcher() throws IOException {
        List<DeviceTypeMatcher.Candidate> candidates = types().types().stream()
            .map(type -> new DeviceTypeMatcher.Candidate(type.id(), type.kind(), Stream.concat(Stream.of(type.nameDe(), type.nameEn()), type.synonyms().stream()).toList()))
            .toList();
        return new DeviceTypeMatcher(candidates);
    }

    private static DeviceTypeFile types() throws IOException {
        try (InputStream input = Files.newInputStream(TYPES)) {
            return EquipmentCatalogFiles.readDeviceTypes(input);
        }
    }

    private static EquipmentCatalogFiles.Kind kind(Path path) throws IOException {
        try (InputStream input = Files.newInputStream(path)) {
            return EquipmentCatalogFiles.read(input).kind();
        }
    }

    private static Object read(String json) throws IOException {
        return EquipmentCatalogFiles.read(new ByteArrayInputStream(json.getBytes(StandardCharsets.UTF_8)));
    }

    private static List<String> values(JsonNode array) {
        List<String> values = new ArrayList<>();
        array.forEach(item -> values.add(item.isNull() ? null : item.asString()));
        return values.stream().map(value -> Objects.toString(value, null)).toList();
    }
}
