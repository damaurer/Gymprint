package app.gymprint.ai.service;

import static org.assertj.core.api.Assertions.assertThat;

import com.anthropic.core.JsonValue;
import com.anthropic.core.http.Headers;
import com.anthropic.errors.AnthropicIoException;
import com.anthropic.errors.RateLimitException;
import com.anthropic.errors.UnauthorizedException;
import org.junit.jupiter.api.Test;
import org.springframework.ai.retry.TransientAiException;
import org.springframework.web.client.ResourceAccessException;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Schemas und Fehler in der Form von Claude (#252). */
class AnthropicSchemasTest {

    private static final JsonMapper JSON = JsonMapper.builder().build();

    @Test
    void everyObjectIsClosedAndUnsupportedLimitsAreDropped() {
        String schema = """
            {"type": "object", "properties": {
              "name": {"type": "string", "minLength": 1, "maxLength": 80},
              "sets": {"type": "integer", "minimum": 1, "maximum": 10},
              "days": {"type": "array", "minItems": 2, "maxItems": 7, "items": {"type": "object", "properties": {"weekday": {"type": "integer"}}}},
              "choice": {"anyOf": [{"type": "object", "properties": {"a": {"type": "string"}}}, {"type": "null"}]}
            }, "required": ["name"]}
            """;

        JsonNode result = JSON.readTree(AnthropicSchemas.normalize(schema));

        assertThat(result.path("additionalProperties").asBoolean(true)).isFalse();
        assertThat(result.path("required").get(0).asString()).isEqualTo("name");
        JsonNode properties = result.path("properties");
        assertThat(properties.path("name").has("minLength")).isFalse();
        assertThat(properties.path("name").has("maxLength")).isFalse();
        assertThat(properties.path("sets").has("minimum")).isFalse();
        assertThat(properties.path("days").has("minItems")).as("nur 0 oder 1 erlaubt").isFalse();
        assertThat(properties.path("days").has("maxItems")).isFalse();
        assertThat(properties.path("days").path("items").path("additionalProperties").asBoolean(true)).isFalse();
        assertThat(properties.path("choice").path("anyOf").get(0).path("additionalProperties").asBoolean(true)).isFalse();
        assertThat(properties.path("choice").path("anyOf").get(1).has("additionalProperties")).isFalse();
    }

    @Test
    void minItemsOfOneStays() {
        JsonNode result = JSON.readTree(AnthropicSchemas.normalize("{\"type\": \"array\", \"minItems\": 1, \"items\": {\"type\": \"string\"}}"));
        assertThat(result.path("minItems").asInt()).isEqualTo(1);
    }

    @Test
    void sdkErrorsBecomeTheErrorsOfTheOtherProvidersWithoutResponseText() {
        RuntimeException rateLimited = AnthropicChatModelAdapter.translate(
            RateLimitException.builder().headers(Headers.builder().build()).body(JsonValue.from("Inhalt der Anfrage")).build()
        );
        assertThat(rateLimited).isInstanceOf(TransientAiException.class).hasMessage("AI provider responded 429");

        RuntimeException unauthorized = AnthropicChatModelAdapter.translate(
            UnauthorizedException.builder().headers(Headers.builder().build()).body(JsonValue.from("x")).build()
        );
        assertThat(unauthorized).isInstanceOfSatisfying(AiHttpErrors.ProviderRejected.class, e -> assertThat(e.status()).isEqualTo(401));

        assertThat(AnthropicChatModelAdapter.translate(new AnthropicIoException("Verbindung zu"))).isInstanceOf(ResourceAccessException.class);
    }
}
