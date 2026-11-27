package app.gymprint.ai.tool;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import app.gymprint.exercise.domain.Equipment;
import app.gymprint.exercise.domain.MuscleGroup;
import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import tools.jackson.databind.json.JsonMapper;

/** Prüfung und Begrenzung der Werkzeug-Argumente (#99, docs/02 §3.7.8). */
class ToolArgumentsTest {

    private static final JsonMapper JSON = JsonMapper.builder().build();

    private static ToolArguments args(String json) {
        return new ToolArguments(JSON.readTree(json));
    }

    @Test
    void numbersAreClampedAndToleratedAsText() {
        ToolArguments args = args("{\"limit\":500,\"days\":\"3\",\"low\":-4,\"weight\":\"82,5\",\"round\":2.6}");
        assertThat(args.integer("limit", 5, 1, 20)).isEqualTo(20);
        assertThat(args.integer("days", 7, 1, 30)).isEqualTo(3);
        assertThat(args.integer("low", 7, 1, 30)).isEqualTo(1);
        assertThat(args.integer("missing", 7, 1, 30)).isEqualTo(7);
        assertThat(args.integer("round", 7, 1, 30)).isEqualTo(3);
        assertThat(args.decimal("weight", BigDecimal.ZERO, new BigDecimal("500"))).contains(new BigDecimal("82.5"));
        assertThatThrownBy(() -> args("{\"limit\":\"viele\"}").integer("limit", 5, 1, 20)).isInstanceOf(ToolArgumentException.class);
        assertThatThrownBy(() -> args("{\"limit\":[1]}").integer("limit", 5, 1, 20)).isInstanceOf(ToolArgumentException.class);
    }

    @Test
    void textIsTrimmedEmptyIsMissingAndTooLongIsAnError() {
        ToolArguments args = args("{\"name\":\"  Dips  \",\"empty\":\"  \",\"nothing\":null,\"long\":\"" + "x".repeat(101) + "\",\"list\":[\"a\"]}");
        assertThat(args.text("name", 100)).contains("Dips");
        assertThat(args.text("empty", 100)).isEmpty();
        assertThat(args.text("nothing", 100)).isEmpty();
        assertThat(args.has("nothing")).isFalse();
        assertThat(args.has("name")).isTrue();
        assertThatThrownBy(() -> args.text("long", 100)).isInstanceOf(ToolArgumentException.class);
        assertThatThrownBy(() -> args.text("list", 100)).isInstanceOf(ToolArgumentException.class);
        assertThatThrownBy(() -> args.requiredText("empty", 100)).isInstanceOf(ToolArgumentException.class).hasMessage("empty is required");
    }

    @Test
    void normalizedValuesTolerateCaseDashesSpacesAndMissingUnderscores() {
        assertThat(args("{\"m\":\"Upper-Back\"}").wire("m", MuscleGroup.class)).contains(MuscleGroup.UPPER_BACK);
        assertThat(args("{\"m\":\"rear delts\"}").wire("m", MuscleGroup.class)).contains(MuscleGroup.REAR_DELTS);
        assertThat(args("{\"e\":\"Body-Weight\"}").wire("e", Equipment.class)).contains(Equipment.BODYWEIGHT);
        assertThatThrownBy(() -> args("{\"m\":\"wings\"}").wire("m", MuscleGroup.class)).isInstanceOf(ToolArgumentException.class);
        assertThat(args("{\"m\":[\"chest\",\"Chest\",\"triceps\"]}").wireList("m", MuscleGroup.class, 3)).containsExactly(MuscleGroup.CHEST, MuscleGroup.TRICEPS);
        assertThat(args("{\"m\":\"chest\"}").wireList("m", MuscleGroup.class, 3)).containsExactly(MuscleGroup.CHEST);
        assertThatThrownBy(() -> args("{\"m\":[\"chest\",\"lats\"]}").wireList("m", MuscleGroup.class, 1)).isInstanceOf(ToolArgumentException.class);
        assertThatThrownBy(() -> args("{\"m\":[1]}").wireList("m", MuscleGroup.class, 3)).isInstanceOf(ToolArgumentException.class);
        assertThat(ToolArguments.wireValues(Equipment.class)).contains("cardio_machine", "bodyweight");
    }

    @Test
    void listsAndObjectsAreBounded() {
        ToolArguments args = args("{\"tags\":[\" a \",\"\",\"b\"],\"sets\":[{\"reps\":5},{\"reps\":6}]}");
        assertThat(args.textList("tags", 5, 10)).containsExactly("a", "b");
        assertThat(args.objects("sets", 5)).hasSize(2).first().satisfies(set -> assertThat(set.integer("reps", 0, 1, 100)).isEqualTo(5));
        assertThatThrownBy(() -> args.objects("sets", 1)).isInstanceOf(ToolArgumentException.class);
        assertThatThrownBy(() -> args("{\"sets\":[1]}").objects("sets", 5)).isInstanceOf(ToolArgumentException.class);
        assertThatThrownBy(() -> args("{\"tags\":\"a\"}").textList("tags", 5, 10)).isInstanceOf(ToolArgumentException.class);
        assertThatThrownBy(() -> args.textList("tags", 1, 10)).isInstanceOf(ToolArgumentException.class);
    }

    @Test
    void referencesAreRealIdsOrUnknown() {
        UUID id = UUID.randomUUID();
        assertThat(args("{\"planId\":\"" + id + "\"}").reference("planId")).contains(id);
        assertThat(args("{}").reference("planId")).isEmpty();
        assertThatThrownBy(() -> args("{\"planId\":\"P1\"}").reference("planId")).isInstanceOf(UnknownToolReferenceException.class);
    }

    @Test
    void argumentsMustBeAnObject() {
        assertThatThrownBy(() -> args("[1]")).isInstanceOf(ToolArgumentException.class);
        assertThat(args("null").has("x")).isFalse();
    }
}
