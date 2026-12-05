package app.gymprint.plan;

import static org.assertj.core.api.Assertions.assertThat;

import app.gymprint.exercise.domain.Category;
import app.gymprint.exercise.domain.Difficulty;
import app.gymprint.exercise.domain.Equipment;
import app.gymprint.exercise.domain.MovementPattern;
import app.gymprint.exercise.domain.MuscleGroup;
import app.gymprint.exercise.domain.TrackingType;
import app.gymprint.exercise.domain.WireValue;
import app.gymprint.plan.domain.IntensityUnit;
import app.gymprint.plan.domain.PlanGroupType;
import app.gymprint.plan.domain.PlanTag;
import app.gymprint.plan.domain.SetSide;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import org.junit.jupiter.api.Test;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Das Schema der Plandatei (#63, ADR 0037) nennt genau die Werte, die die Synchronisation von Plänen und eigenen
 * Übungen annimmt; der Client liest und schreibt die Datei, der Server muss das Ergebnis danach annehmen.
 */
class PlanFileSchemaTest {

    @Test
    void theSchemaListsExactlyTheValuesTheServerAccepts() throws IOException {
        JsonNode schema = JsonMapper.builder().build().readTree(Files.readString(Path.of("docs/formate/gymprint-plan.schema.json")));
        assertThat(schema.get("properties").get("type").get("const").asString()).isEqualTo("gymprint-plan");
        assertThat(schema.get("properties").get("version").get("const").asInt()).isEqualTo(1);

        JsonNode defs = schema.get("$defs");
        JsonNode plan = schema.get("properties").get("plan").get("properties");
        assertThat(values(plan.get("tags").get("items").get("enum"))).containsExactlyElementsOf(wires(PlanTag.values()));

        JsonNode exercise = defs.get("planExercise").get("properties");
        assertThat(values(exercise.get("trackingType").get("enum"))).containsExactlyElementsOf(wires(TrackingType.values()));
        assertThat(values(exercise.get("groupType").get("enum"))).containsExactlyElementsOf(wires(PlanGroupType.values()));

        JsonNode set = defs.get("set").get("properties");
        assertThat(values(set.get("intensityUnit").get("enum"))).containsExactlyElementsOf(wires(IntensityUnit.values()));
        assertThat(values(set.get("side").get("enum"))).containsExactlyElementsOf(wires(SetSide.values()));

        JsonNode definition = defs.get("exerciseDefinition").get("properties");
        assertThat(values(definition.get("category").get("enum"))).containsExactlyElementsOf(wires(Category.values()));
        assertThat(values(definition.get("movementPattern").get("enum"))).containsExactlyElementsOf(wires(MovementPattern.values()));
        assertThat(values(definition.get("equipment").get("enum"))).containsExactlyElementsOf(wires(Equipment.values()));
        assertThat(values(definition.get("muscleGroups").get("items").get("enum"))).containsExactlyElementsOf(wires(MuscleGroup.values()));
        assertThat(values(definition.get("difficulty").get("enum"))).containsExactlyElementsOf(wires(Difficulty.values()));
        assertThat(values(definition.get("defaultTrackingType").get("enum"))).containsExactlyElementsOf(wires(TrackingType.values()));
    }

    private static List<String> values(JsonNode array) {
        return array.valueStream().filter(node -> !node.isNull()).map(JsonNode::asString).toList();
    }

    private static List<String> wires(WireValue[] values) {
        return Arrays.stream(values).map(WireValue::wire).toList();
    }
}
