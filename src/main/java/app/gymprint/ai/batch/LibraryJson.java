package app.gymprint.ai.batch;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import tools.jackson.core.util.DefaultIndenter;
import tools.jackson.core.util.DefaultPrettyPrinter;
import tools.jackson.core.util.Separators;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.node.ObjectNode;

/**
 * Liest und schreibt die Übungsdatei so, wie sie im Repository liegt (ein Leerzeichen Einzug, {@code "a": 1}, leere
 * Listen als {@code []}, kein Zeilenumbruch am Ende, Umlaute unverändert): Der Diff einer neuen Fassung zeigt dann nur
 * die geänderten Felder (#104).
 */
public final class LibraryJson {

    private static final JsonMapper JSON = JsonMapper.builder().build();

    private LibraryJson() {}

    public static ObjectNode read(Path file) throws IOException {
        JsonNode root = JSON.readTree(Files.readAllBytes(file));
        if (!(root instanceof ObjectNode object)) {
            throw new IOException("exercise library file is not a JSON object");
        }
        return object;
    }

    public static ObjectNode parse(String text) {
        return (ObjectNode) JSON.readTree(text);
    }

    public static String format(JsonNode root) {
        DefaultIndenter indenter = new DefaultIndenter(" ", "\n");
        Separators separators = Separators.createDefaultInstance()
            .withObjectNameValueSpacing(Separators.Spacing.AFTER)
            .withObjectEmptySeparator("")
            .withArrayEmptySeparator("");
        DefaultPrettyPrinter printer = new DefaultPrettyPrinter(separators).withObjectIndenter(indenter).withArrayIndenter(indenter);
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        JSON.writer().with(printer).writeValue(out, root);
        return out.toString(StandardCharsets.UTF_8);
    }

    public static void write(Path file, JsonNode root) throws IOException {
        Path parent = file.toAbsolutePath().getParent();
        if (parent != null) {
            Files.createDirectories(parent);
        }
        Path temp = Files.createTempFile(parent, "uebungen", ".json");
        Files.writeString(temp, format(root), StandardCharsets.UTF_8);
        Files.move(temp, file, java.nio.file.StandardCopyOption.REPLACE_EXISTING, java.nio.file.StandardCopyOption.ATOMIC_MOVE);
    }
}
