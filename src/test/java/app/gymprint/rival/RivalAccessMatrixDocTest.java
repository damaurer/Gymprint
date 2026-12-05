package app.gymprint.rival;

import static org.assertj.core.api.Assertions.assertThat;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

/**
 * Die Prüfmatrix steht lesbar in docs/03 A9b.7 (#122): Die Tabelle dort muss Zelle für Zelle
 * {@code src/test/resources/rival-access-matrix.csv} entsprechen, die {@link RivalAccessMatrixIT} prüft.
 */
class RivalAccessMatrixDocTest {

    private static final Map<String, String> DATA = Map.of(
        "Name",
        "name",
        "Startmitteilung",
        "start",
        "Bestleistung mit Wert",
        "record-value",
        "Bestleistung ohne Wert",
        "record-no-value",
        "Reaktion",
        "reaction",
        "Zustand pausiert",
        "paused",
        "Geschlecht",
        "gender"
    );

    @Test
    void theHandbookTableMatchesTheMatrix() throws IOException {
        Map<String, String> expected = new LinkedHashMap<>();
        List<String> csv = Files.readAllLines(Path.of("src/test/resources/rival-access-matrix.csv"), StandardCharsets.UTF_8);
        for (String line : csv.subList(1, csv.size())) {
            if (!line.isBlank() && !line.startsWith("#")) {
                String[] parts = line.split(",");
                expected.put(parts[0] + "/" + parts[1], parts[2]);
            }
        }

        String handbook = Files.readString(Path.of("docs/03-betriebshandbuch.md"), StandardCharsets.UTF_8);
        String section = handbook.substring(handbook.indexOf("### A9b.7"), handbook.indexOf("## A10."));
        Map<String, String> documented = new LinkedHashMap<>();
        for (String line : section.lines().toList()) {
            if (!line.startsWith("| ") || line.startsWith("| Datum")) {
                continue;
            }
            String[] cells = line.substring(2, line.length() - 2).split(" \\| ");
            String datum = DATA.get(cells[0]);
            assertThat(datum).as("unbekannte Zeile: " + cells[0]).isNotNull();
            assertThat(cells).hasSize(RivalAccessMatrixIT.ROLES.size() + 1);
            for (int i = 0; i < RivalAccessMatrixIT.ROLES.size(); i++) {
                documented.put(datum + "/" + RivalAccessMatrixIT.ROLES.get(i), cells[i + 1]);
            }
        }
        assertThat(documented).containsExactlyInAnyOrderEntriesOf(expected);
    }
}
