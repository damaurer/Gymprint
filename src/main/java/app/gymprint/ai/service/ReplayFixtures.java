package app.gymprint.ai.service;

import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Optional;
import org.springframework.core.io.Resource;
import org.springframework.core.io.support.PathMatchingResourcePatternResolver;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Aufzeichnungen für {@link ReplayChatModel} (#96): JSON-Dateien mit einer Liste {@code fixtures}, gelesen in der
 * Reihenfolge der Dateinamen. Eine Aufzeichnung passt, wenn die letzte Nachricht die Rolle {@code role}
 * ({@code user}, {@code tool}, {@code system}) hat und {@code contains} enthält; sie antwortet mit {@code text} und
 * optional {@code toolCalls} ({@code name}, {@code arguments} als JSON-Objekt).
 */
final class ReplayFixtures {

    private final List<Fixture> fixtures;

    ReplayFixtures(List<Fixture> fixtures) {
        this.fixtures = List.copyOf(fixtures);
    }

    static ReplayFixtures load(String pattern, JsonMapper json) {
        try {
            Resource[] resources = new PathMatchingResourcePatternResolver().getResources(pattern);
            Arrays.sort(resources, Comparator.comparing(resource -> String.valueOf(resource.getFilename())));
            List<Fixture> all = new ArrayList<>();
            for (Resource resource : resources) {
                try (InputStream in = resource.getInputStream()) {
                    all.addAll(parse(json.readTree(in), json));
                }
            }
            return new ReplayFixtures(all);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    static List<Fixture> parse(JsonNode root, JsonMapper json) {
        List<Fixture> parsed = new ArrayList<>();
        for (JsonNode node : root.path("fixtures")) {
            List<ToolCall> calls = new ArrayList<>();
            for (JsonNode call : node.path("toolCalls")) {
                calls.add(new ToolCall(call.path("name").asString(), json.writeValueAsString(call.path("arguments"))));
            }
            parsed.add(new Fixture(node.path("role").asString("user"), node.path("contains").asString(""), node.path("text").asString(""), calls));
        }
        return parsed;
    }

    Optional<Fixture> find(String role, String text) {
        return fixtures.stream().filter(fixture -> fixture.role().equals(role) && text.contains(fixture.contains())).findFirst();
    }

    int size() {
        return fixtures.size();
    }

    record Fixture(String role, String contains, String text, List<ToolCall> toolCalls) {}

    /** {@code arguments} als JSON-Text, wie ihn ein Anbieter liefert. */
    record ToolCall(String name, String arguments) {}
}
