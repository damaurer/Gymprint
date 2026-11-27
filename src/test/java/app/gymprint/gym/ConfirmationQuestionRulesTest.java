package app.gymprint.gym;

import static org.assertj.core.api.Assertions.assertThat;

import app.gymprint.gym.service.ConfirmationQuestionRules;
import app.gymprint.gym.service.ConfirmationQuestionRules.Device;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Bestätigungsfrage (#87): dieselben Fälle wie der Client ({@code confirmation-question.spec.ts}). */
class ConfirmationQuestionRulesTest {

    private static final JsonMapper JSON = JsonMapper.builder().build();
    private static final JsonNode FIXTURES = read();

    private static JsonNode read() {
        try {
            return JSON.readTree(Files.readString(Path.of("docs/formate/bestaetigungsfrage-fixtures.json")));
        } catch (java.io.IOException e) {
            throw new IllegalStateException(e);
        }
    }

    record Named(String name, JsonNode node) {
        @Override
        public String toString() {
            return name;
        }
    }

    static Stream<Named> cases() {
        List<Named> result = new ArrayList<>();
        FIXTURES.get("cases").forEach(node -> result.add(new Named(node.get("name").asString(), node)));
        return result.stream();
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("cases")
    void choosesAtMostOneDevice(Named named) {
        JsonNode node = named.node();
        List<Device> devices = new ArrayList<>();
        node
            .get("devices")
            .forEach(device ->
                devices.add(
                    new Device(
                        device.get("id").asString(),
                        device.get("name").asString(),
                        device.get("status").asString(),
                        device.get("ownReport").isNull() ? null : device.get("ownReport").asString(),
                        device.get("pendingByOthers").asBoolean(),
                        device.get("lastConfirmedAt").isNull() ? null : Instant.parse(device.get("lastConfirmedAt").asString()),
                        texts(device.get("exerciseIds"))
                    )
                )
            );
        String chosen = ConfirmationQuestionRules.choose(
            devices,
            new HashSet<>(texts(node.get("sessionExercises"))),
            Set.copyOf(texts(node.get("excluded"))),
            Instant.parse(FIXTURES.get("now").asString()),
            Duration.ofDays(FIXTURES.get("questionAfterDays").asInt())
        )
            .map(Device::id)
            .orElse(null);
        assertThat(chosen).isEqualTo(node.get("expected").isNull() ? null : node.get("expected").asString());
    }

    private static List<String> texts(JsonNode array) {
        List<String> texts = new ArrayList<>();
        array.forEach(item -> texts.add(item.asString()));
        return texts;
    }
}
