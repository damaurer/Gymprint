package app.gymprint.rival;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

import app.gymprint.ai.anonymization.AiAnonymizer;
import app.gymprint.ai.anonymization.AiRun;
import app.gymprint.ai.domain.AiTask;
import app.gymprint.ai.tool.ToolRegistry;
import app.gymprint.test.TestUser;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvFileSource;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;
import tools.jackson.databind.JsonNode;

/**
 * Prüfmatrix des Kontrahenten-Modus (#122, TNFA-15, NFA-14, docs/03 A9b.7): Für jedes Datum der Person „selbst“ und
 * jede Rolle legt {@code src/test/resources/rival-access-matrix.csv} fest, ob die Rolle es sieht. Gesehen ist, was in
 * irgendeiner Antwort steht, die die Rolle abrufen kann: Mitglieder über alle Endpunkte des Modus und den Abgleich
 * (Erstbefüllung), die Administration über ihre Endpunkte, das Modul {@code ai} über die lesenden Werkzeuge des
 * Trainers für den verbundenen Kontrahenten (Rohergebnisse vor der Anonymisierung).
 *
 * <p>Die Welt entsteht einmal über die echten Wege: Ereignisse aus {@code workout}, Versand, Reaktionen, Beenden und
 * Blockieren über die API.
 */
class RivalAccessMatrixIT extends AbstractRivalPrivacyIT {

    static final List<String> DATA = List.of("name", "start", "record-value", "record-no-value", "reaction", "paused", "gender");
    static final List<String> ROLES = List.of("self", "rival", "muted", "paused", "ended", "blocked", "third", "admin", "ai");

    /** Werkzeuge des Trainers ohne Schreibzugriff und ohne Netz. */
    private static final Map<String, String> READ_TOOLS = Map.of(
        "get_exercise_library",
        "{\"limit\":5}",
        "get_workout_history",
        "{}",
        "get_existing_plans",
        "{}",
        "get_nutrition_summary",
        "{}",
        "get_gym_equipment",
        "{}",
        "get_statistics",
        "{\"period\":\"all\"}",
        "get_fitness_profile",
        "{}",
        "get_active_program",
        "{}"
    );

    private static World world;

    @Autowired
    private AiAnonymizer anonymizer;

    @Autowired
    private ToolRegistry registry;

    /** Was eine Rolle abrufen kann: alle Antworten und ihr Text. */
    record View(List<JsonNode> responses, String text) {}

    /** Markierungen sind je Lauf eindeutig, damit fremde Testdaten der geteilten Datenbank nicht stören. */
    record World(
        TestUser self,
        String name,
        String plan,
        UUID recordEvent,
        String recordValue,
        UUID hiddenEvent,
        String hiddenValue,
        Map<String, View> views
    ) {}

    @ParameterizedTest(name = "{0} für {1}: {2}")
    @CsvFileSource(resources = "/rival-access-matrix.csv", numLinesToSkip = 1)
    void eachRoleSeesExactlyWhatTheMatrixSays(String datum, String role, String expected) throws Exception {
        World world = world();
        View view = world.views().get(role);
        assertThat(view).as("Rolle " + role).isNotNull();
        assertThat(sees(world, view, datum, role)).as(datum + " für " + role).isEqualTo("ja".equals(expected));
    }

    @Test
    void theMatrixCoversEveryDatumAndRoleExactlyOnce() throws IOException {
        List<String> lines = Files.readAllLines(Path.of("src/test/resources/rival-access-matrix.csv"), StandardCharsets.UTF_8);
        Set<String> cells = new LinkedHashSet<>();
        for (String line : lines.subList(1, lines.size())) {
            if (line.isBlank() || line.startsWith("#")) {
                continue;
            }
            String[] parts = line.split(",");
            assertThat(parts).hasSize(3);
            assertThat(parts[2]).isIn("ja", "nein");
            assertThat(cells.add(parts[0] + "/" + parts[1])).as("doppelt: " + line).isTrue();
        }
        List<String> all = new ArrayList<>();
        DATA.forEach(datum -> ROLES.forEach(role -> all.add(datum + "/" + role)));
        assertThat(cells).containsExactlyInAnyOrderElementsOf(all);
    }

    @Test
    void aValueTheSenderKeepsNeverLeavesTheServer() throws Exception {
        World world = world();
        for (Map.Entry<String, View> entry : world.views().entrySet()) {
            assertThat(containsValue(entry.getValue().text(), world.hiddenValue())).as("Wert ohne Freigabe bei " + entry.getKey()).isFalse();
        }
    }

    // --- Prüfung je Datum

    private static boolean sees(World world, View view, String datum, String role) {
        String text = view.text();
        return switch (datum) {
            case "name" -> text.contains(world.name());
            case "start" -> text.contains(world.plan());
            case "record-value" -> text.contains(world.recordEvent().toString()) && containsValue(text, world.recordValue());
            case "record-no-value" -> text.contains(world.hiddenEvent().toString()) && !containsValue(text, world.hiddenValue());
            case "reaction" -> sawReaction(world, view, role);
            case "paused" -> sawPaused(world, view, role);
            case "gender" -> text.contains("female");
            default -> throw new IllegalArgumentException(datum);
        };
    }

    /** 123.5 als Zahl oder 123,5 im Text. */
    private static boolean containsValue(String text, String value) {
        return text.contains(value) || text.contains(value.replace('.', ','));
    }

    /**
     * Reaktionen von „selbst“: bei der Gegenseite als Zeile mit der Person, bei „selbst“ als eigene Wahl an fremden
     * Mitteilungen.
     */
    private static boolean sawReaction(World world, View view, String role) {
        String id = world.self().ownerId().toString();
        for (JsonNode response : view.responses()) {
            for (JsonNode node : response.findParents("personId")) {
                if (id.equals(node.get("personId").asString()) && node.has("text")) {
                    return true;
                }
            }
            if ("self".equals(role)) {
                for (JsonNode node : response.findParents("chosen")) {
                    if (!node.get("chosen").isNull() && !node.path("own").asBoolean()) {
                        return true;
                    }
                }
            }
        }
        return false;
    }

    /** Zustand pausiert: bei Kontrahenten am Eintrag der Person, bei „selbst“ als eigener Zustand. */
    private static boolean sawPaused(World world, View view, String role) {
        String id = world.self().ownerId().toString();
        for (JsonNode response : view.responses()) {
            if ("self".equals(role) && "paused".equals(response.path("status").asString(""))) {
                return true;
            }
            for (JsonNode node : response.findParents("paused")) {
                if (id.equals(node.path("id").asString("")) && node.get("paused").asBoolean()) {
                    return true;
                }
            }
        }
        return false;
    }

    // --- Welt

    private World world() throws Exception {
        if (world == null) {
            world = build();
        }
        return world;
    }

    private World build() throws Exception {
        int n = ThreadLocalRandom.current().nextInt(100_000, 999_999);
        String name = "Quokka Matrix" + n;
        String plan = "Quokkatag" + n;
        // Zwei Bestleistungen (Bankdrücken, bisher 100 kg); erkennbar an der Mitteilung und am Wert
        String recordValue = "143.5";
        String hiddenValue = "187.5";

        TestUser self = rival(name);
        sex(self, "female");
        TestUser rival = rival("Rita Rival" + n);
        TestUser muted = rival("Mats Stumm" + n);
        TestUser paused = rival("Paula Pause" + n);
        TestUser ended = rival("Emil Ende" + n);
        TestUser blocked = rival("Bea Block" + n);
        TestUser third = rival("Theo Dritt" + n);
        TestUser admin = newUser();
        for (TestUser other : List.of(rival, muted, paused, ended, blocked)) {
            connect(self, other);
        }
        mute(muted, self);

        // Jede verbundene Rolle teilt einen Start, „selbst“ reagiert darauf
        Map<TestUser, UUID> theirs = new LinkedHashMap<>();
        for (TestUser other : List.of(rival, muted, paused, ended, blocked)) {
            theirs.put(other, start(other, "Fremdtag" + n));
        }
        for (UUID event : theirs.values()) {
            react(self, event);
        }
        // Pausiert vor den Mitteilungen von „selbst“: nichts wird nachgereicht
        pause(paused);

        start(self, plan);
        UUID recordEvent = record(self, "Bankdrücken", recordValue);
        jdbc.update("update rival_profile set share_values = false where id = ?", self.ownerId());
        UUID hiddenEvent = record(self, "Bankdrücken", hiddenValue);
        // Gemeldet (die Administration sieht die Meldung, aber nur Nummern)
        report(rival, self, null);

        end(ended, self);
        block(self, blocked);
        pause(self);

        Map<String, View> views = new LinkedHashMap<>();
        views.put("self", member(self, self));
        views.put("rival", member(rival, self));
        views.put("muted", member(muted, self));
        views.put("paused", member(paused, self));
        views.put("ended", member(ended, self));
        views.put("blocked", member(blocked, self));
        views.put("third", member(third, self));
        views.put("admin", adminView(admin));
        views.put("ai", agent(rival));
        return new World(self, name, plan, recordEvent, recordValue, hiddenEvent, hiddenValue, views);
    }

    /** Alles, was ein Mitglied abrufen kann, auch über Kennungen von „selbst“ und ihren Mitteilungen. */
    private View member(TestUser viewer, TestUser self) throws Exception {
        List<MockHttpServletRequestBuilder> requests = new ArrayList<>();
        requests.add(get("/api/rivals"));
        requests.add(get("/api/rivals/preview").param("language", "de"));
        requests.add(get("/api/rivals/contacts"));
        requests.add(get("/api/rivals/contacts/{id}", self.ownerId()));
        requests.add(get("/api/rivals/history"));
        requests.add(get("/api/rivals/history").param("rival", self.ownerId().toString()));
        requests.add(get("/api/rivals/blocked"));
        requests.add(get("/api/sync/snapshot"));
        requests.add(get("/api/sync/changes"));
        for (UUID event : jdbc.queryForList("select id from rival_event where owner_id = ?", UUID.class, self.ownerId())) {
            requests.add(get("/api/rivals/events/{id}/reaction-options", event));
        }
        List<JsonNode> responses = new ArrayList<>();
        for (MockHttpServletRequestBuilder request : requests) {
            JsonNode response = readIfOk(request.with(viewer.login()));
            if (response != null) {
                responses.add(response);
            }
        }
        return view(responses);
    }

    private View adminView(TestUser admin) throws Exception {
        List<JsonNode> responses = new ArrayList<>();
        for (String path : List.of(
            "/api/admin/overview",
            "/api/admin/kpis",
            "/api/admin/rivals/reaction-templates",
            "/api/admin/rivals/reports",
            "/api/admin/rivals/exclusions",
            "/api/admin/rivals/settings"
        )) {
            JsonNode response = readIfOk(get(path).with(admin(admin)));
            assertThat(response).as(path).isNotNull();
            responses.add(response);
        }
        for (JsonNode report : responses.get(3).get("open")) {
            JsonNode detail = readIfOk(get("/api/admin/rivals/reports/{id}", report.get("id").asString()).with(admin(admin)));
            if (detail != null) {
                responses.add(detail);
            }
        }
        return view(responses);
    }

    /** Rohergebnisse der lesenden Werkzeuge im Lauf des verbundenen Kontrahenten (FA-RIVAL-23). */
    private View agent(TestUser viewer) {
        List<JsonNode> responses = new ArrayList<>();
        try (AiRun run = anonymizer.begin(viewer.ownerId(), AiTask.CHAT)) {
            for (ToolCallback callback : registry.callbacks(viewer.ownerId(), run)) {
                String arguments = READ_TOOLS.get(callback.getToolDefinition().name());
                if (arguments != null) {
                    responses.add(json.readTree(callback.call(arguments)));
                }
            }
        }
        assertThat(responses).hasSize(READ_TOOLS.size());
        return view(responses);
    }

    private View view(List<JsonNode> responses) {
        StringBuilder text = new StringBuilder();
        responses.forEach(response -> text.append(response.toString()).append('\n'));
        return new View(List.copyOf(responses), text.toString());
    }
}
