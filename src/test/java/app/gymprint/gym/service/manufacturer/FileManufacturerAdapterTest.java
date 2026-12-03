package app.gymprint.gym.service.manufacturer;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import app.gymprint.gym.service.manufacturer.ManufacturerAdapter.Result;
import app.gymprint.gym.service.manufacturer.ManufacturerAdapter.RowError;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;
import org.junit.jupiter.api.Test;

/**
 * Datei-Adapter der Herstellerabfrage (#133, ADR 0103/0105): CSV nach Vorlage und xlsx (erstes Blatt) ergeben die
 * normierte Zwischenform; vorbereitete Dateien (externe Entitäten, Zip-Bombe, HTML, Formeln) werden abgewiesen.
 */
class FileManufacturerAdapterTest {

    private static final Path SAMPLE = Path.of("docs/hersteller/beispiel/beispielwerk-produktliste.csv");
    private static final String HEADER = String.join(",", FileManufacturerAdapter.COLUMNS);

    private final FileManufacturerAdapter adapter = new FileManufacturerAdapter();

    @Test
    void readsTheSampleListIntoTheIntermediateForm() throws IOException {
        Result result = adapter.read(Files.readAllBytes(SAMPLE), Map.of());

        assertThat(result.errors()).isEmpty();
        assertThat(result.records()).hasSize(8);
        ManufacturerRecord legPress = result.records().getFirst();
        assertThat(legPress.externalId()).isEqualTo("bw-1001");
        assertThat(legPress.articleNumber()).isEqualTo("BW-1001");
        assertThat(legPress.modelName()).isEqualTo("Leg Press 45°");
        assertThat(legPress.typeHint()).isEqualTo("Leg Press");
        assertThat(legPress.weightKind()).isEqualTo("plates");
        assertThat(legPress.weightMaxKg()).isEqualByComparingTo("400");
        assertThat(legPress.weightStepKg()).isEqualByComparingTo("1.25");
        assertThat(legPress.adjustments()).containsExactly("Rückenlehne", "Fußplatte");
        assertThat(legPress.exercises()).containsExactly("Leg Press", "Calf Press");
    }

    @Test
    void convertsPoundsToKilogramsWithTwoDecimals() throws IOException {
        ManufacturerRecord chestPress = record("bw-1006");

        assertThat(chestPress.weightMinKg()).isEqualTo(new BigDecimal("4.54"));
        assertThat(chestPress.weightMaxKg()).isEqualTo(new BigDecimal("90.72"));
        assertThat(chestPress.weightStepKg()).isEqualTo(new BigDecimal("4.54"));
        assertThat(chestPress.status()).isEqualTo("discontinued");
    }

    @Test
    void acceptsBodyweightWithoutWeights() throws IOException {
        ManufacturerRecord assist = record("bw-1007");

        assertThat(assist.weightKind()).isEqualTo("bodyweight");
        assertThat(assist.weightMinKg()).isNull();
        assertThat(assist.weightMaxKg()).isNull();
    }

    @Test
    void usesTheArticleNumberWithoutExternalIdAndRejectsRowsWithNeither() {
        Result result = csv(
            "article_number,model_name,external_id",
            "BW-1,Bankdrücken,",
            ",Ohne Kennung,",
            "BW-1,Doppelt,"
        );

        assertThat(result.records()).extracting(ManufacturerRecord::externalId).containsExactly("BW-1");
        assertThat(result.errors()).containsExactly(new RowError(3, "missing-id"), new RowError(4, "duplicate-id"));
    }

    @Test
    void readsSemicolonsCommaDecimalsAndAColumnMapping() {
        byte[] content = ("﻿Artikel;Bezeichnung;Von;Bis;Einheit\nA-1;\"Butterfly; Reverse\";2,5;80;kg\n").getBytes(StandardCharsets.UTF_8);
        Map<String, String> mapping = new LinkedHashMap<>();
        mapping.put("article_number", "Artikel");
        mapping.put("model_name", "Bezeichnung");
        mapping.put("weight_min", "Von");
        mapping.put("weight_max", "Bis");
        mapping.put("weight_unit", "Einheit");

        Result result = adapter.read(content, mapping);

        assertThat(result.errors()).isEmpty();
        ManufacturerRecord butterfly = result.records().getFirst();
        assertThat(butterfly.modelName()).isEqualTo("Butterfly; Reverse");
        assertThat(butterfly.weightMinKg()).isEqualTo(new BigDecimal("2.50"));
    }

    @Test
    void rejectsFormulasMarkupAndInvalidValuesPerRow() {
        Result result = csv(
            HEADER,
            "A-1,=HYPERLINK(\"x\"),,,,,,,,,,,",
            "A-2,<script>x</script>,,,,,,,,,,,",
            "A-3,Gut,,,stack,90,10,5,kg,,,,",
            "A-4,Gut,,,stack,abc,,,kg,,,,",
            "A-5,Gut,,,stack,,,,stone,,,,",
            "A-6,Gut,,,wheel,,,,,,,,",
            "A-7,Gut,,,,,,,,,,gone,",
            "A-8,@SUM(1),,,,,,,,,,,",
            "A-9,Gut,,,stack,5,10,0,kg,,,,"
        );

        assertThat(result.records()).isEmpty();
        assertThat(result.errors()).extracting(RowError::reason).containsExactly(
            "formula",
            "markup",
            "weight-range",
            "weight-number",
            "weight-unit",
            "weight-kind",
            "status",
            "formula",
            "weight-step"
        );
    }

    @Test
    void rejectsFilesWithoutTheRequiredColumns() {
        assertThatThrownBy(() -> csv("name,weight_min", "Bank,10")).hasMessage("missing-column");
        assertThatThrownBy(() -> adapter.read(new byte[0], Map.of())).hasMessage("empty");
        assertThatThrownBy(() -> adapter.read(new byte[] { (byte) 0xC3, (byte) 0x28, 'a' }, Map.of())).hasMessage("encoding");
        assertThatThrownBy(() -> csv("article_number,model_name", "A-1,\"offen")).hasMessage("csv-quote");
    }

    @Test
    void rejectsTooLargeFiles() {
        byte[] content = new byte[FileManufacturerAdapter.MAX_BYTES + 1];

        assertThatThrownBy(() -> adapter.read(content, Map.of())).hasMessage("too-large");
    }

    @Test
    void readsTheFirstSheetOfAnXlsxWithSharedAndInlineStrings() {
        byte[] xlsx = xlsx(
            Map.of(
                "xl/workbook.xml",
                "<workbook xmlns=\"http://schemas.openxmlformats.org/spreadsheetml/2006/main\" xmlns:r=\"http://schemas.openxmlformats.org/officeDocument/2006/relationships\"><sheets><sheet name=\"Liste\" sheetId=\"1\" r:id=\"rId7\"/></sheets></workbook>",
                "xl/_rels/workbook.xml.rels",
                "<Relationships xmlns=\"http://schemas.openxmlformats.org/package/2006/relationships\"><Relationship Id=\"rId7\" Target=\"worksheets/liste.xml\" Type=\"x\"/></Relationships>",
                "xl/sharedStrings.xml",
                "<sst><si><t>article_number</t></si><si><t>model_name</t></si><si><t>weight_max</t></si><si><r><t>Lat </t></r><r><t>Pulldown</t></r></si></sst>",
                "xl/worksheets/liste.xml",
                "<worksheet><sheetData>" +
                "<row r=\"1\"><c r=\"A1\" t=\"s\"><v>0</v></c><c r=\"B1\" t=\"s\"><v>1</v></c><c r=\"C1\" t=\"s\"><v>2</v></c></row>" +
                "<row r=\"2\"><c r=\"A2\" t=\"inlineStr\"><is><t>BW-1003</t></is></c><c r=\"B2\" t=\"s\"><v>3</v></c><c r=\"C2\"><v>120</v></c></row>" +
                "<row r=\"3\"><c r=\"A3\" t=\"inlineStr\"><is><t>BW-9</t></is></c><c r=\"B3\" t=\"str\"><f>CONCAT(\"a\",\"b\")</f><v>ab</v></c></row>" +
                "</sheetData></worksheet>",
                "xl/worksheets/sheet1.xml",
                "<worksheet><sheetData><row r=\"1\"><c r=\"A1\" t=\"inlineStr\"><is><t>falsches Blatt</t></is></c></row></sheetData></worksheet>"
            )
        );

        Result result = adapter.read(xlsx, Map.of());

        assertThat(result.records()).singleElement().satisfies(record -> {
            assertThat(record.externalId()).isEqualTo("BW-1003");
            assertThat(record.modelName()).isEqualTo("Lat Pulldown");
            assertThat(record.weightMaxKg()).isEqualByComparingTo("120");
        });
        assertThat(result.errors()).containsExactly(new RowError(3, "formula"));
    }

    @Test
    void rejectsXlsxWithExternalEntities() {
        byte[] xlsx = xlsx(
            Map.of(
                "xl/worksheets/sheet1.xml",
                "<?xml version=\"1.0\"?><!DOCTYPE x [<!ENTITY xxe SYSTEM \"file:///etc/passwd\">]><worksheet><sheetData><row r=\"1\"><c r=\"A1\" t=\"inlineStr\"><is><t>&xxe;</t></is></c></row></sheetData></worksheet>"
            )
        );

        assertThatThrownBy(() -> adapter.read(xlsx, Map.of())).hasMessage("xml-entities");
    }

    @Test
    void rejectsZipBombs() {
        byte[] xlsx = xlsxBytes(Map.of("xl/worksheets/sheet1.xml", new byte[(int) XlsxTable.MAX_ENTRY_BYTES + 1]));

        assertThatThrownBy(() -> adapter.read(xlsx, Map.of())).hasMessage("zip-bomb");
    }

    @Test
    void rejectsSheetTargetsOutsideTheWorkbook() {
        byte[] xlsx = xlsx(
            Map.of(
                "xl/workbook.xml",
                "<workbook xmlns:r=\"http://schemas.openxmlformats.org/officeDocument/2006/relationships\"><sheets><sheet r:id=\"rId1\"/></sheets></workbook>",
                "xl/_rels/workbook.xml.rels",
                "<Relationships><Relationship Id=\"rId1\" Target=\"../../etc/x.xml\"/></Relationships>"
            )
        );

        assertThatThrownBy(() -> adapter.read(xlsx, Map.of())).hasMessage("xlsx-structure");
    }

    @Test
    void cleanRejectsHtmlControlCharactersAndFormulaPrefixes() {
        assertThat(FileManufacturerAdapter.clean("  Beinpresse  ", 50)).isEqualTo("Beinpresse");
        assertThat(FileManufacturerAdapter.clean("  ", 50)).isNull();
        for (String value : List.of("=1+1", "+1", "-1", "@A1")) {
            assertThatThrownBy(() -> FileManufacturerAdapter.clean(value, 50)).hasMessage("formula");
        }
        assertThatThrownBy(() -> FileManufacturerAdapter.clean("<b>x</b>", 50)).hasMessage("markup");
        assertThatThrownBy(() -> FileManufacturerAdapter.clean("a\u0007b", 50)).hasMessage("markup");
        assertThatThrownBy(() -> FileManufacturerAdapter.clean("abcdef", 5)).hasMessage("too-long");
    }

    private ManufacturerRecord record(String externalId) throws IOException {
        return adapter
            .read(Files.readAllBytes(SAMPLE), Map.of())
            .records()
            .stream()
            .filter(record -> record.externalId().equals(externalId))
            .findFirst()
            .orElseThrow();
    }

    private Result csv(String... lines) {
        return adapter.read((String.join("\n", lines) + "\n").getBytes(StandardCharsets.UTF_8), Map.of());
    }

    private static byte[] xlsx(Map<String, String> parts) {
        Map<String, byte[]> bytes = new LinkedHashMap<>();
        parts.forEach((name, xml) -> bytes.put(name, xml.getBytes(StandardCharsets.UTF_8)));
        return xlsxBytes(bytes);
    }

    private static byte[] xlsxBytes(Map<String, byte[]> parts) {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        try (ZipOutputStream zip = new ZipOutputStream(out)) {
            zip.putNextEntry(new ZipEntry("[Content_Types].xml"));
            zip.write("<Types/>".getBytes(StandardCharsets.UTF_8));
            for (Map.Entry<String, byte[]> part : parts.entrySet()) {
                zip.putNextEntry(new ZipEntry(part.getKey()));
                zip.write(part.getValue());
            }
        } catch (IOException e) {
            throw new IllegalStateException(e);
        }
        return out.toByteArray();
    }
}
