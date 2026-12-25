package app.gymprint.ai.service;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.Set;
import org.junit.jupiter.api.Test;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Prompt, Schema und Prüfung der Geräteerkennung per Foto (#253, ADR 0109). */
class EquipmentPhotoPromptTest {

    private static final Set<String> ALLOWED = Set.of("eq-pec-deck", "eq-pec-deck-rear-delt", "eq-dumbbells");

    private final JsonMapper json = JsonMapper.builder().build();

    @Test
    void schemaListsDevicesWithTheObservationBeforeTheCandidates() {
        JsonNode schema = json.readTree(EquipmentPhotoPrompt.schema(List.of("eq-pec-deck", "eq-pec-deck-rear-delt"), json));

        assertThat(schema.path("required").valueStream().map(JsonNode::asString).toList()).containsExactly("devices");
        JsonNode device = schema.at("/properties/devices/items");
        assertThat(device.path("properties").propertyNames()).containsExactly("observation", "position", "explanation", "candidates");
        assertThat(device.path("required").valueStream().map(JsonNode::asString).toList()).containsExactly("observation", "position", "explanation", "candidates");
        assertThat(schema.at("/properties/devices/maxItems").asInt()).isEqualTo(EquipmentPhotoPrompt.MAX_DEVICES);
        assertThat(device.at("/properties/candidates/items/properties/deviceTypeId/enum").valueStream().map(JsonNode::asString).toList())
            .containsExactly("eq-pec-deck", "eq-pec-deck-rear-delt");
    }

    @Test
    void anthropicFormOfTheSchemaKeepsTheOrder() {
        JsonNode schema = json.readTree(AnthropicSchemas.normalize(EquipmentPhotoPrompt.schema(List.of("eq-pec-deck"), json)));

        JsonNode device = schema.at("/properties/devices/items");
        assertThat(device.path("properties").propertyNames()).containsExactly("observation", "position", "explanation", "candidates");
        assertThat(device.path("additionalProperties").asBoolean(true)).isFalse();
        assertThat(device.at("/properties/observation/maxLength").isMissingNode()).isTrue();
        assertThat(schema.at("/properties/devices/maxItems").isMissingNode()).isTrue();
    }

    @Test
    void systemTextListsTheTypesAndAsksForEveryDeviceAndTheClosestGuess() {
        String system = EquipmentPhotoPrompt.system(
            List.of(new EquipmentPhotoPrompt.Type("eq-pec-deck-rear-delt", "Pec fly/rear delt combo", List.of("Pec Fly/Rear Delt", "Butterfly/Reverse")))
        );

        assertThat(system).contains("eq-pec-deck-rear-delt: Pec fly/rear delt combo | Pec Fly/Rear Delt, Butterfly/Reverse");
        assertThat(system).contains("List every distinct piece of gym equipment").contains("at most 6");
        assertThat(system).contains("give the closest types").contains("Return an empty device list only if there is no gym equipment at all");
        assertThat(system).contains("Combination machines");
        assertThat(EquipmentPhotoPrompt.format()).startsWith("Answer ONLY with JSON: {\"devices\": [{\"observation\"");
        assertThat(EquipmentPhotoPrompt.user("de")).contains("Which device types are in this photo?").endsWith("German.");
    }

    @Test
    void parseKeepsDevicesInOrderAndIgnoresTheObservation() {
        String output =
            """
            {"devices": [
              {"observation": "Seated machine with swivelling arms, weight stack, Matrix logo", "position": "vorne", "explanation": "Butterfly-Maschine:\\n Arme vor der Brust\\u0000 schließen.",
               "candidates": [
                 {"deviceTypeId": "eq-pec-deck", "confidence": 0.3, "manufacturer": null, "model": null, "features": []},
                 {"deviceTypeId": "eq-pec-deck-rear-delt", "confidence": 0.85, "manufacturer": "Matrix", "model": null,
                  "features": ["Schwenkarme", "Steckgewicht"]}
               ]},
              {"observation": "Something", "position": "rechts",
               "candidates": [{"deviceTypeId": "eq-invented", "confidence": 0.9, "manufacturer": null, "model": null, "features": []}]},
              {"observation": "Dumbbell rack", "position": "hinten\\u0000 links",
               "candidates": [{"deviceTypeId": "eq-dumbbells", "confidence": 0.6, "manufacturer": null, "model": null, "features": []}]}
            ]}
            """;

        List<EquipmentPhotoPrompt.Device> devices = EquipmentPhotoPrompt.parse(output, ALLOWED, json);

        assertThat(devices).extracting(EquipmentPhotoPrompt.Device::position).containsExactly("vorne", "hinten links");
        // Erklärung ohne Steuerzeichen; fehlt sie, bleibt sie leer
        assertThat(devices).extracting(EquipmentPhotoPrompt.Device::explanation).containsExactly("Butterfly-Maschine: Arme vor der Brust schließen.", null);
        List<EquipmentPhotoPrompt.Candidate> first = devices.getFirst().candidates();
        assertThat(first).extracting(EquipmentPhotoPrompt.Candidate::deviceTypeId).containsExactly("eq-pec-deck-rear-delt", "eq-pec-deck");
        assertThat(first.getFirst().manufacturer()).isEqualTo("Matrix");
        assertThat(first.getFirst().features()).containsExactly("Schwenkarme", "Steckgewicht");
    }

    @Test
    void parseKeepsAtMostSixDevicesAndToleratesGarbage() {
        StringBuilder many = new StringBuilder("{\"devices\": [");
        for (int i = 0; i < 8; i++) {
            many.append(i == 0 ? "" : ",").append("{\"position\": \"p").append(i).append("\", \"candidates\": [{\"deviceTypeId\": \"eq-dumbbells\", \"confidence\": 0.5}]}");
        }
        many.append("]}");

        assertThat(EquipmentPhotoPrompt.parse(many.toString(), ALLOWED, json)).hasSize(EquipmentPhotoPrompt.MAX_DEVICES);
        assertThat(EquipmentPhotoPrompt.parse("Das ist kein JSON.", ALLOWED, json)).isEmpty();
        assertThat(EquipmentPhotoPrompt.parse("{\"candidates\": []}", ALLOWED, json)).isEmpty();
    }
}
