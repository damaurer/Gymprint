package app.gymprint.account;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.account.data.UserDataDocument;
import app.gymprint.account.data.UserDataExport;
import app.gymprint.account.data.UserDataRegistry;
import app.gymprint.example.service.ExampleNoteService;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import java.util.TreeSet;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Datenauskunft (#52, FA-SET-06): gestreamte Datei mit Schemaversion, gleicher Inhalt wie der Export im Speicher,
 * nur die eigenen Daten, Abschnitte abwählbar und im Schema unter {@code docs/formate/} beschrieben.
 */
class AccountExportIT extends AbstractRepositoryIT {

    /** Abschnitte nur aus Tests (Beispielmodul) oder ohne Datensätze im Export. */
    private static final Set<String> NOT_IN_SCHEMA = Set.of("example", "sync", "events");

    @Autowired
    private UserDataRegistry registry;

    @Autowired
    private ExampleNoteService notes;

    @Autowired
    private JsonMapper json;

    @Test
    void exportContainsAllOwnDataWithSchemaVersionAsDownload() throws Exception {
        TestUser user = newUser();
        TestUser other = newUser();
        notes.create(user.ownerId(), null, "Kniebeugen");
        notes.create(user.ownerId(), null, "Kreuzheben");
        notes.create(other.ownerId(), null, "Fremd");

        var response = mockMvc
            .perform(get("/api/account/export").with(user.login()))
            .andExpect(status().isOk())
            .andExpect(header().string("Content-Type", org.hamcrest.Matchers.startsWith(MediaType.APPLICATION_JSON_VALUE)))
            .andExpect(header().string("Content-Disposition", org.hamcrest.Matchers.matchesPattern("attachment; filename=\"gymprint-export-\\d{4}-\\d{2}-\\d{2}\\.json\"")))
            .andExpect(header().string("Cache-Control", org.hamcrest.Matchers.containsString("no-store")))
            .andReturn()
            .getResponse();
        JsonNode export = json.readTree(response.getContentAsByteArray());

        assertThat(export.get("format").asString()).isEqualTo(UserDataExport.FORMAT);
        assertThat(export.get("schemaVersion").asInt()).isEqualTo(UserDataExport.SCHEMA_VERSION);
        assertThat(Instant.parse(export.get("exportedAt").asString())).isNotNull();
        JsonNode sections = export.get("sections");
        assertThat(sections.get("profile").get("profile").get(0).get("id").asString()).isEqualTo(user.ownerId().toString());
        assertThat(sections.get("consent").get("privacyNotice")).hasSize(1);
        assertThat(sections.get("example").get("note")).extracting(note -> note.get("text").asString()).containsExactly("Kniebeugen", "Kreuzheben");
        // Ohne Datensätze kein Abschnitt (die Synchronisation exportiert nichts)
        assertThat(sections.has("sync")).isFalse();
        assertThat(sections.has("settings")).isFalse();

        // Gestreamt und im Speicher ergeben dasselbe
        UserDataDocument document = registry.export(user.ownerId());
        assertThat(sections).isEqualTo(json.valueToTree(document.sections()));
    }

    @Test
    void excludedSectionsAreLeftOut() throws Exception {
        TestUser user = newUser();
        notes.create(user.ownerId(), null, "Rudern");

        byte[] body = mockMvc
            .perform(get("/api/account/export").param("exclude", "example", "consent").with(user.login()))
            .andExpect(status().isOk())
            .andReturn()
            .getResponse()
            .getContentAsByteArray();

        assertThat(fieldNames(json.readTree(body).get("sections"))).containsExactly("profile");
    }

    @Test
    void exportNeedsLoginButNoConsent() throws Exception {
        mockMvc.perform(get("/api/account/export")).andExpect(status().isUnauthorized());
        mockMvc.perform(get("/api/account/export").with(newUserWithoutConsent().login())).andExpect(status().isOk());
    }

    @Test
    void schemaDescribesFormatVersionAndEverySection() throws Exception {
        JsonNode schema = json.readTree(Files.readString(Path.of("docs/formate/gymprint-export.schema.json")));
        JsonNode properties = schema.get("properties");
        assertThat(properties.get("format").get("const").asString()).isEqualTo(UserDataExport.FORMAT);
        assertThat(properties.get("schemaVersion").get("const").asInt()).isEqualTo(UserDataExport.SCHEMA_VERSION);

        Set<String> described = new TreeSet<>(fieldNames(properties.get("sections").get("properties")));
        Set<String> expected = new TreeSet<>(registry.sections());
        expected.removeAll(NOT_IN_SCHEMA);
        assertThat(described).as("Abschnitte im Schema").isEqualTo(expected);
    }

    private static List<String> fieldNames(JsonNode node) {
        List<String> names = new ArrayList<>();
        node.propertyNames().forEach(names::add);
        return names;
    }
}
