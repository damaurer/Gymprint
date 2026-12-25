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
        assertThat(device.path("properties").propertyNames()).containsExactly("observation", "position", "explanation", "count", "weightUnit", "weightMin", "weightMax", "weightStep", "candidates");
        assertThat(device.path("required").valueStream().map(JsonNode::asString).toList()).containsExactly("observation", "position", "explanation", "count", "weightUnit", "weightMin", "weightMax", "weightStep", "candidates");
        assertThat(schema.at("/properties/devices/maxItems").asInt()).isEqualTo(EquipmentPhotoPrompt.MAX_DEVICES);
        assertThat(device.at("/properties/candidates/items/properties/deviceTypeId/enum").valueStream().map(JsonNode::asString).toList())
            .containsExactly("eq-pec-deck", "eq-pec-deck-rear-delt");
    }

    @Test
    void anthropicFormOfTheSchemaKeepsTheOrder() {
        JsonNode schema = json.readTree(AnthropicSchemas.normalize(EquipmentPhotoPrompt.schema(List.of("eq-pec-deck"), json)));

        JsonNode device = schema.at("/properties/devices/items");
        assertThat(device.path("properties").propertyNames()).containsExactly("observation", "position", "explanation", "count", "weightUnit", "weightMin", "weightMax", "weightStep", "candidates");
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

    @Test
    void surveySchemaHasPhotoNumbersAndNoExplanation() {
        JsonNode schema = json.readTree(EquipmentPhotoPrompt.schema(List.of("eq-pec-deck"), json, EquipmentPhotoPrompt.Mode.SURVEY, 4));

        JsonNode device = schema.at("/properties/devices/items");
        assertThat(device.path("properties").propertyNames()).containsExactly("observation", "photos", "position", "count", "weightUnit", "weightMin", "weightMax", "weightStep", "candidates");
        assertThat(device.at("/properties/photos/items/maximum").asInt()).isEqualTo(4);
        assertThat(schema.at("/properties/devices/maxItems").asInt()).isEqualTo(EquipmentPhotoPrompt.MAX_SURVEY_DEVICES);
        assertThat(device.at("/properties/weightUnit/enum").valueStream().map(node -> node.isNull() ? null : node.asString()).toList()).containsExactly("kg", "lb", null);
        // Claude-Form: Grenzen fallen weg, minItems 1 bleibt
        JsonNode anthropic = json.readTree(AnthropicSchemas.normalize(EquipmentPhotoPrompt.schema(List.of("eq-pec-deck"), json, EquipmentPhotoPrompt.Mode.SURVEY, 4)));
        assertThat(anthropic.at("/properties/devices/items/properties/photos/minItems").asInt()).isEqualTo(1);
        assertThat(anthropic.at("/properties/devices/items/properties/photos/items/maximum").isMissingNode()).isTrue();
    }

    @Test
    void surveyTextAsksForEachPhysicalDeviceOnceAndForReadableWeights() {
        String system = EquipmentPhotoPrompt.system(List.of(new EquipmentPhotoPrompt.Type("eq-dumbbells", "Dumbbells", List.of())), EquipmentPhotoPrompt.Mode.SURVEY);

        assertThat(system).contains("several photos of the same gym").contains("List each physical device only once").contains("at most 60");
        assertThat(system).contains("Weight rules").contains("never typical values from memory").contains("eq-dumbbells: Dumbbells");
        assertThat(system).doesNotContain("\"explanation\"");
        assertThat(EquipmentPhotoPrompt.surveyUser("en", 3)).startsWith("Here are 3 photos of one gym.").endsWith("English.");
        assertThat(EquipmentPhotoPrompt.format(EquipmentPhotoPrompt.Mode.SURVEY)).contains("\"photos\": [2, 5]").doesNotContain("explanation");
        // Ein Foto: Gewichte gelten auch dort
        assertThat(EquipmentPhotoPrompt.system(List.of())).contains("Weight rules").contains("\"explanation\"");
    }

    @Test
    void surveyParseKeepsValidPhotoNumbersCountsAndConvertsPounds() {
        String output =
            """
            {"devices": [
              {"observation": "Stack", "photos": [3, 1, 3, 9, 0], "position": "hinten", "explanation": "nicht gewünscht", "count": 3,
               "weightUnit": "lb", "weightMin": 10, "weightMax": 200, "weightStep": 10,
               "candidates": [{"deviceTypeId": "eq-pec-deck", "confidence": 0.8}]},
              {"observation": "Rack", "photos": [], "position": "links", "count": 500, "weightUnit": "kg", "weightMin": 2, "weightMax": 40, "weightStep": 2,
               "candidates": [{"deviceTypeId": "eq-dumbbells", "confidence": 0.7}]},
              {"observation": "Odd", "photos": [2], "count": -1, "weightUnit": "kg", "weightMin": 80, "weightMax": 20, "weightStep": 500,
               "candidates": [{"deviceTypeId": "eq-dumbbells", "confidence": 0.7}]},
              {"observation": "Bench", "photos": [2], "count": 1, "weightUnit": null, "weightMin": null, "weightMax": null, "weightStep": null,
               "candidates": [{"deviceTypeId": "eq-dumbbells", "confidence": 0.7}]}
            ]}
            """;

        List<EquipmentPhotoPrompt.Device> devices = EquipmentPhotoPrompt.parse(output, ALLOWED, json, EquipmentPhotoPrompt.Mode.SURVEY, 3);

        assertThat(devices).extracting(EquipmentPhotoPrompt.Device::photos).containsExactly(List.of(3, 1), List.of(1), List.of(2), List.of(2));
        assertThat(devices).extracting(EquipmentPhotoPrompt.Device::count).containsExactly(3, EquipmentPhotoPrompt.MAX_COUNT, 1, 1);
        assertThat(devices.getFirst().explanation()).isNull();
        // 10 lb = 4,54 kg, 200 lb = 90,72 kg
        assertThat(devices.getFirst().weights()).isEqualTo(new EquipmentPhotoPrompt.Weights(4.54, 90.72, 4.54));
        assertThat(devices.get(1).weights()).isEqualTo(new EquipmentPhotoPrompt.Weights(2.0, 40.0, 2.0));
        // Kleinstes über größtem: beide weg; Abstufung über dem Gewicht: weg
        assertThat(devices.get(2).weights()).isNull();
        assertThat(devices.get(3).weights()).isNull();
    }

    @Test
    void aSurveyCutOffInTheMiddleKeepsTheCompleteDevicesAndSaysSo() {
        String device = "{\"observation\": \"Rack } ] \\\" \", \"photos\": [1], \"candidates\": [{\"deviceTypeId\": \"eq-dumbbells\", \"confidence\": 0.5}]}";
        String cut = "{\"devices\": [" + device + "," + device + ",{\"observation\": \"Lat pull";

        assertThat(EquipmentPhotoPrompt.parse(cut, ALLOWED, json, EquipmentPhotoPrompt.Mode.SURVEY, 1)).hasSize(2);
        assertThat(EquipmentPhotoPrompt.incomplete(cut, json)).isTrue();
        assertThat(EquipmentPhotoPrompt.incomplete("{\"devices\": [" + device + "]}", json)).isFalse();
        assertThat(EquipmentPhotoPrompt.incomplete("kein JSON", json)).isFalse();
    }

    @Test
    void surveyKeepsUpToSixtyDevices() {
        StringBuilder many = new StringBuilder("{\"devices\": [");
        for (int i = 0; i < 70; i++) {
            many.append(i == 0 ? "" : ",").append("{\"photos\": [1], \"candidates\": [{\"deviceTypeId\": \"eq-dumbbells\", \"confidence\": 0.5}]}");
        }
        many.append("]}");

        assertThat(EquipmentPhotoPrompt.parse(many.toString(), ALLOWED, json, EquipmentPhotoPrompt.Mode.SURVEY, 1)).hasSize(EquipmentPhotoPrompt.MAX_SURVEY_DEVICES);
        // Ein Foto: Gewichte und Anzahl gelten auch dort
        List<EquipmentPhotoPrompt.Device> single = EquipmentPhotoPrompt.parse(
            "{\"devices\": [{\"count\": 2, \"weightMin\": 5, \"weightMax\": 50, \"weightStep\": 5, \"candidates\": [{\"deviceTypeId\": \"eq-dumbbells\", \"confidence\": 0.5}]}]}",
            ALLOWED,
            json
        );
        assertThat(single.getFirst().count()).isEqualTo(2);
        assertThat(single.getFirst().photos()).containsExactly(1);
        assertThat(single.getFirst().weights()).isEqualTo(new EquipmentPhotoPrompt.Weights(5.0, 50.0, 5.0));
    }
}
