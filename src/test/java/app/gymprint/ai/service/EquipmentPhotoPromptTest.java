package app.gymprint.ai.service;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.Set;
import org.junit.jupiter.api.Test;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Prompt, Schema und Prüfung der Geräteerkennung per Foto (#253, ADR 0109). */
class EquipmentPhotoPromptTest {

    private final JsonMapper json = JsonMapper.builder().build();

    @Test
    void schemaAsksForTheObservationBeforeTheCandidates() {
        JsonNode schema = json.readTree(EquipmentPhotoPrompt.schema(List.of("eq-pec-deck", "eq-pec-deck-rear-delt"), json));

        assertThat(schema.path("required").valueStream().map(JsonNode::asString).toList()).containsExactly("observation", "candidates");
        assertThat(schema.path("properties").propertyNames()).containsExactly("observation", "candidates");
        assertThat(schema.at("/properties/candidates/items/properties/deviceTypeId/enum").valueStream().map(JsonNode::asString).toList())
            .containsExactly("eq-pec-deck", "eq-pec-deck-rear-delt");
    }

    @Test
    void anthropicFormOfTheSchemaKeepsTheOrder() {
        JsonNode schema = json.readTree(AnthropicSchemas.normalize(EquipmentPhotoPrompt.schema(List.of("eq-pec-deck"), json)));

        assertThat(schema.path("properties").propertyNames()).containsExactly("observation", "candidates");
        assertThat(schema.at("/properties/observation/maxLength").isMissingNode()).isTrue();
    }

    @Test
    void systemTextListsTheTypesAndAsksForTheClosestGuess() {
        String system = EquipmentPhotoPrompt.system(
            List.of(new EquipmentPhotoPrompt.Type("eq-pec-deck-rear-delt", "Pec fly/rear delt combo", List.of("Pec Fly/Rear Delt", "Butterfly/Reverse")))
        );

        assertThat(system).contains("eq-pec-deck-rear-delt: Pec fly/rear delt combo | Pec Fly/Rear Delt, Butterfly/Reverse");
        assertThat(system).contains("closest types with a low confidence").contains("Return an empty list only if there is no gym equipment at all");
        assertThat(system).contains("Combination machines");
        assertThat(EquipmentPhotoPrompt.format()).startsWith("Answer ONLY with JSON: {\"observation\"");
    }

    @Test
    void parseIgnoresTheObservation() {
        String output =
            """
            {"observation": "Seated machine with swivelling arms, weight stack, Matrix logo",
             "candidates": [
               {"deviceTypeId": "eq-pec-deck", "confidence": 0.3, "manufacturer": null, "model": null, "features": []},
               {"deviceTypeId": "eq-pec-deck-rear-delt", "confidence": 0.85, "manufacturer": "Matrix", "model": null,
                "features": ["Schwenkarme", "Steckgewicht"]}
             ]}
            """;

        List<EquipmentPhotoPrompt.Candidate> candidates = EquipmentPhotoPrompt.parse(output, Set.of("eq-pec-deck", "eq-pec-deck-rear-delt"), json);

        assertThat(candidates).extracting(EquipmentPhotoPrompt.Candidate::deviceTypeId).containsExactly("eq-pec-deck-rear-delt", "eq-pec-deck");
        assertThat(candidates.getFirst().manufacturer()).isEqualTo("Matrix");
        assertThat(candidates.getFirst().features()).containsExactly("Schwenkarme", "Steckgewicht");
    }
}
