package app.gymprint.ai.tool;

import static org.assertj.core.api.Assertions.assertThat;

import app.gymprint.exercise.service.ExerciseSummaryDto;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Regeln der Planerzeugung (#100, docs/02 §3.7.4), Vorlage LOCALlift {@code src/tests/plan-generator.test.ts}. */
class PlanGeneratorTest {

    private static final JsonMapper JSON = JsonMapper.builder().build();

    private static PlanGenerator.Candidate ex(String id, String equipment, String pattern, String... muscles) {
        return exFull(id, equipment, pattern, "beginner", "strength", muscles);
    }

    private static PlanGenerator.Candidate exFull(String id, String equipment, String pattern, String difficulty, String category, String... muscles) {
        ExerciseSummaryDto dto = new ExerciseSummaryDto(
            UUID.nameUUIDFromBytes(id.getBytes()),
            id,
            id,
            id,
            List.of(),
            category,
            pattern,
            equipment,
            List.of(muscles),
            difficulty,
            "reps_weight",
            List.of("reps_weight"),
            false,
            "library",
            "public",
            "reviewed"
        );
        return new PlanGenerator.Candidate(id, dto);
    }

    private static final List<PlanGenerator.Candidate> LIBRARY = List.of(
        ex("bench", "barbell", "horizontal_press", "chest", "triceps"),
        ex("db-press", "dumbbell", "horizontal_press", "chest", "front_delts"),
        ex("db-fly", "dumbbell", "chest_fly", "chest"),
        ex("ohp", "barbell", "vertical_press", "front_delts", "triceps"),
        ex("db-shoulder-press", "dumbbell", "vertical_press", "front_delts", "triceps"),
        ex("lateral", "dumbbell", "shoulder_raise", "side_delts"),
        ex("dips", "bodyweight", "horizontal_press", "chest", "triceps"),
        ex("cable-fly", "cable", "chest_fly", "chest"),
        ex("squat", "barbell", "squat", "quads", "glutes"),
        ex("curl", "dumbbell", "elbow_flexion", "biceps"),
        ex("kickback", "dumbbell", "elbow_extension", "triceps"),
        ex("skull", "dumbbell", "elbow_extension", "triceps")
    );

    private static PlanGenerator.Resolved resolve(String goal) {
        return resolve(goal, "");
    }

    private static PlanGenerator.Resolved resolve(String goal, String message) {
        return PlanGenerator.resolve(new PlanGenerator.Request(goal, List.of(), List.of(), null, message));
    }

    // --- Anfrage -----------------------------------------------------------------------------------------------------

    @ParameterizedTest
    @CsvSource({ "Beintag für Kraft, strength", "Push-Tag für Muskelaufbau, hypertrophy", "HIIT zum Abnehmen, endurance", "Krafttraining für Anfänger, beginner", "Kraftausdauer, endurance", "Strength day, strength" })
    void detectsTheFocus(String goal, String focus) {
        assertThat(PlanGenerator.focus(goal.toLowerCase()).key()).isEqualTo(focus);
    }

    @Test
    void infersTargetMusclesFromSplitsAndNames() {
        assertThat(resolve("Beintag").muscles()).containsExactly(TargetMuscle.LEGS, TargetMuscle.GLUTES);
        assertThat(resolve("Push-Tag").muscles()).containsExactly(TargetMuscle.CHEST, TargetMuscle.SHOULDERS, TargetMuscle.TRICEPS);
        assertThat(resolve("Pull day").muscles()).containsExactly(TargetMuscle.BACK, TargetMuscle.BICEPS);
        assertThat(resolve("Push-Tag mit Bauch").muscles()).containsExactly(TargetMuscle.CHEST, TargetMuscle.SHOULDERS, TargetMuscle.TRICEPS, TargetMuscle.ABS);
        assertThat(resolve("Ganzkörper für Anfänger").muscles()).containsExactly(TargetMuscle.LEGS, TargetMuscle.CHEST, TargetMuscle.BACK, TargetMuscle.SHOULDERS, TargetMuscle.ABS);
        assertThat(resolve("Muskelaufbau").muscles()).as("ohne Angabe Ganzkörper").hasSize(5);
    }

    @Test
    void aNamedSplitDecidesOverTheModelAndTheModelChoiceIsCompleted() {
        PlanGenerator.Resolved split = PlanGenerator.resolve(new PlanGenerator.Request("Push-Training", List.of(TargetMuscle.CHEST, TargetMuscle.BACK), List.of(), null, ""));
        assertThat(split.muscles()).containsExactly(TargetMuscle.CHEST, TargetMuscle.SHOULDERS, TargetMuscle.TRICEPS);
        PlanGenerator.Resolved chosen = PlanGenerator.resolve(new PlanGenerator.Request("Muskelaufbau", List.of(TargetMuscle.LEGS), List.of(), null, "auch etwas Brust"));
        assertThat(chosen.muscles()).containsExactly(TargetMuscle.LEGS, TargetMuscle.CHEST);
    }

    @Test
    void readsDetailsTheModelDroppedFromTheOriginalMessage() {
        PlanGenerator.Resolved request = PlanGenerator.resolve(
            new PlanGenerator.Request("Ganzkörper", List.of(TargetMuscle.CHEST), List.of("dumbbell"), null, "Ich bin Anfänger und trainiere zu Hause ohne Geräte.")
        );
        assertThat(request.equipment()).containsExactly("bodyweight");
        assertThat(request.bodyweightOnly()).isTrue();
        assertThat(request.focus().key()).isEqualTo("beginner");
        assertThat(request.muscles()).hasSize(5);
    }

    @Test
    void withSeveralSplitsInTheMessageEachPlanKeepsItsOwnSplit() {
        PlanGenerator.Resolved pull = resolve("Pull-Tag", "Erstelle mir Push, Pull und Beine mit Kurzhanteln");
        assertThat(pull.muscles()).containsExactly(TargetMuscle.BACK, TargetMuscle.BICEPS);
        assertThat(resolve("Beine", "Erstelle mir Push, Pull und Beine").muscles()).containsExactly(TargetMuscle.LEGS, TargetMuscle.GLUTES);
        assertThat(resolve("Muskelaufbau", "Ich will einen Push-Tag").muscles()).as("ein Split in der Nachricht zählt").containsExactly(TargetMuscle.CHEST, TargetMuscle.SHOULDERS, TargetMuscle.TRICEPS);
    }

    @Test
    void withSeveralSplitsFocusLevelAndEquipmentStillComeFromTheMessage() {
        PlanGenerator.Resolved pull = resolve("Pull-Tag", "Erstelle mir Push, Pull und Beine für Kraft mit Kurzhanteln");
        assertThat(pull.muscles()).containsExactly(TargetMuscle.BACK, TargetMuscle.BICEPS);
        assertThat(pull.focus().key()).isEqualTo("strength");
        assertThat(pull.equipment()).containsExactly("dumbbell");
        assertThat(resolve("Beine", "Push, Pull und Beine für Anfänger").focus().key()).isEqualTo("beginner");
    }

    @Test
    void readsEquipmentAndCount() {
        assertThat(resolve("Beintag", "Ich trainiere zu Hause nur mit Kurzhanteln.").equipment()).containsExactly("dumbbell");
        assertThat(resolve("Push mit Langhantel und Kurzhanteln").equipment()).containsExactly("dumbbell", "barbell");
        assertThat(resolve("Beintag", "Ich trainiere zu Hause.").equipment()).containsExactly("bodyweight");
        assertThat(resolve("Push-Tag mit 6 Übungen").count()).isEqualTo(6);
        assertThat(resolve("Push-Tag mit 12 Übungen").count()).as("höchstens 8").isEqualTo(8);
        assertThat(resolve("Push-Tag").count()).as("Standard 5").isEqualTo(5);
        assertThat(PlanGenerator.resolve(new PlanGenerator.Request("Push mit 6 Übungen", List.of(), List.of(), 4, "")).count()).isEqualTo(4);
        assertThat(PlanGenerator.clampCount(1)).isEqualTo(3);
    }

    @Test
    void compoundExercisesGetFewerRepsAndLongerRestThanIsolationWithinTheFocus() {
        for (String goal : List.of("kraft", "muskelaufbau", "anfänger", "ausdauer")) {
            PlanGenerator.Focus focus = PlanGenerator.focus(goal);
            PlanGenerator.Range compoundReps = focus.reps(true);
            PlanGenerator.Range isolationReps = focus.reps(false);
            assertThat(compoundReps.max()).as(goal).isLessThan(isolationReps.min());
            assertThat(focus.rest(true).min()).as(goal).isGreaterThan(focus.rest(false).max());
            assertThat(compoundReps.min()).isEqualTo(focus.reps().min());
            assertThat(isolationReps.max()).isEqualTo(focus.reps().max());
            assertThat(focus.rest(true).max()).isEqualTo(focus.rest().max());
            assertThat(focus.rest(false).min()).isEqualTo(focus.rest().min());
        }
    }

    // --- Kandidaten --------------------------------------------------------------------------------------------------

    @Test
    void prefersExactlyTheRequestedEquipment() {
        PlanGenerator.Resolved request = PlanGenerator.resolve(new PlanGenerator.Request("Push", List.of(), List.of("barbell", "dumbbell"), 3, ""));
        List<String> ids = ids(PlanGenerator.select(LIBRARY, request, false, 40));
        assertThat(ids).doesNotContain("dips", "cable-fly").contains("bench", "db-press");
    }

    @Test
    void fillsInBodyweightWhenTheRequestedEquipmentIsTooScarce() {
        PlanGenerator.Resolved request = PlanGenerator.resolve(new PlanGenerator.Request("Brust", List.of(), List.of("cable"), 3, ""));
        assertThat(ids(PlanGenerator.select(LIBRARY, request, false, 40))).contains("cable-fly", "dips");
    }

    @Test
    void narrowsToTargetMusclesAndLeavesOutStretchesAndCardio() {
        List<PlanGenerator.Candidate> extended = new ArrayList<>(LIBRARY);
        extended.add(exFull("stretch", "bodyweight", "mobility", "beginner", "mobility", "chest"));
        extended.add(exFull("burpee", "bodyweight", "jump", "beginner", "conditioning", "chest"));
        extended.add(exFull("snatch", "barbell", "olympic_lift", "expert", "olympic", "front_delts"));
        List<String> push = ids(PlanGenerator.select(extended, resolve("Push-Tag"), false, 40));
        assertThat(push).doesNotContain("squat", "curl", "stretch", "burpee", "snatch");
        assertThat(ids(PlanGenerator.select(extended, resolve("Mobilität und Dehnen für die Brust"), false, 40))).contains("stretch");
    }

    @Test
    void ignoresAFilterThatWouldLeaveTooFewExercises() {
        PlanGenerator.Resolved request = PlanGenerator.resolve(new PlanGenerator.Request("x", List.of(), List.of("machine"), 3, ""));
        assertThat(ids(PlanGenerator.select(LIBRARY, request, false, 40))).as("keine Maschinen in der Bibliothek").contains("bench", "db-press", "dips");
    }

    @Test
    void limitsTheCandidatesBalancedOverTheTargetMuscles() {
        List<PlanGenerator.Candidate> many = new ArrayList<>();
        for (int i = 0; i < 60; i++) {
            many.add(ex("chest-" + i, "dumbbell", "horizontal_press", "chest"));
        }
        many.add(ex("lateral", "dumbbell", "shoulder_raise", "side_delts"));
        many.add(ex("kickback", "dumbbell", "elbow_extension", "triceps"));
        List<String> ids = ids(PlanGenerator.select(many, resolve("Push-Tag"), false, 10));
        assertThat(ids).hasSize(10).contains("lateral", "kickback");
    }

    // --- Positionen --------------------------------------------------------------------------------------------------

    @Test
    void assignsTargetMusclesRoundRobinCompoundsFirstWithPrimaryMuscleCandidates() {
        PlanGenerator.Resolved request = resolve("Push-Tag mit Kurzhanteln");
        List<PlanGenerator.Candidate> catalog = PlanGenerator.select(LIBRARY, request, false, 40);
        List<PlanGenerator.Slot> slots = PlanGenerator.slots(catalog, request, request.focus());
        assertThat(slots).hasSize(5);
        assertThat(slots).extracting(PlanGenerator.Slot::key).containsExactly("1_chest", "2_shoulders", "3_triceps", "4_chest", "5_shoulders");
        assertThat(slots).extracting(PlanGenerator.Slot::compound).containsExactly(true, true, false, false, false);
        assertThat(slots.get(0).ids()).containsExactly("db-press");
        assertThat(slots.get(1).ids()).containsExactly("db-shoulder-press");
        assertThat(slots.get(3).ids()).containsExactly("db-fly");
        assertThat(slots.get(4).ids()).containsExactly("lateral");
        assertThat(slots.get(2).ids()).containsExactlyInAnyOrder("kickback", "skull");
        // Bereiche je Art im Fokus Muskelaufbau
        assertThat(slots.get(0).reps()).isEqualTo(new PlanGenerator.Range(6, 9));
        assertThat(slots.get(3).reps()).isEqualTo(new PlanGenerator.Range(10, 12));
        assertThat(slots.get(0).rest()).isEqualTo(new PlanGenerator.Range(90, 120));
        assertThat(slots.get(3).rest()).isEqualTo(new PlanGenerator.Range(60, 75));
    }

    @Test
    void repeatedMusclesGetDisjointCandidates() {
        PlanGenerator.Resolved request = PlanGenerator.resolve(new PlanGenerator.Request("Trizeps", List.of(TargetMuscle.TRICEPS), List.of("dumbbell"), 3, ""));
        List<PlanGenerator.Slot> slots = PlanGenerator.slots(LIBRARY.stream().filter(c -> c.muscles().getFirst().equals("triceps")).toList(), request, request.focus());
        List<String> all = new ArrayList<>();
        slots.forEach(slot -> all.addAll(slot.ids()));
        assertThat(all).doesNotHaveDuplicates();
        assertThat(slots).allSatisfy(slot -> assertThat(slot.candidates()).isNotEmpty());
    }

    @Test
    void theSchemaRestrictsEachPositionToItsIdsAndRanges() {
        PlanGenerator.Resolved request = resolve("Push-Tag mit Kurzhanteln");
        List<PlanGenerator.Slot> slots = PlanGenerator.slots(PlanGenerator.select(LIBRARY, request, false, 40), request, request.focus());
        JsonNode schema = JSON.readTree(PlanGenerator.schema(slots, JSON));
        JsonNode exercises = schema.at("/properties/exercises");
        assertThat(exercises.get("required").size()).isEqualTo(5);
        assertThat(exercises.at("/properties/1_chest/properties/exerciseId/enum").get(0).asString()).isEqualTo("db-press");
        assertThat(exercises.at("/properties/1_chest/properties/reps/maximum").asInt()).isEqualTo(9);
        assertThat(exercises.at("/properties/4_chest/properties/reps/minimum").asInt()).isEqualTo(10);
        assertThat(exercises.at("/properties/1_chest/additionalProperties").asBoolean(true)).isFalse();
        String prompt = PlanGenerator.prompt(request, slots, "de", List.of());
        assertThat(prompt).contains("Ziel des Nutzers: Push-Tag mit Kurzhanteln", "Genau 5 Übungen", "db-press: db-press (dumbbell; chest, front_delts)", "1_chest = Brust, Grundübung");
        assertThat(PlanGenerator.prompt(request, slots, "en", List.of("position 1_chest is missing"))).contains("Goal of the user", "previous answer was invalid: position 1_chest is missing");
    }

    // --- Nachprüfung -------------------------------------------------------------------------------------------------

    private static List<PlanGenerator.Slot> pushSlots() {
        PlanGenerator.Resolved request = resolve("Push-Tag mit Kurzhanteln");
        return PlanGenerator.slots(PlanGenerator.select(LIBRARY, request, false, 40), request, request.focus());
    }

    @Test
    void acceptsAValidSlotKeyedAnswerAfterText() {
        String answer = "Hier: ```json\n{\"name\":\" Push A \",\"description\":\"Brust & Schultern\",\"exercises\":{" +
            "\"1_chest\":{\"exerciseId\":\"db-press\",\"sets\":4,\"reps\":8,\"restSeconds\":120}," +
            "\"2_shoulders\":{\"exerciseId\":\"db-shoulder-press\",\"sets\":3,\"reps\":8,\"restSeconds\":90}," +
            "\"3_triceps\":{\"exerciseId\":\"skull\",\"sets\":3,\"reps\":12,\"restSeconds\":60}," +
            "\"4_chest\":{\"exerciseId\":\"db-fly\",\"sets\":3,\"reps\":12,\"restSeconds\":60}," +
            "\"5_shoulders\":{\"exerciseId\":\"lateral\",\"sets\":3,\"reps\":\"10\",\"restSeconds\":75}}}\n```";
        PlanGenerator.Check check = PlanGenerator.check(answer, pushSlots(), JSON);
        assertThat(check.problems()).isEmpty();
        PlanGenerator.Plan plan = check.plan().orElseThrow();
        assertThat(plan.name()).isEqualTo("Push A");
        assertThat(plan.exercises()).extracting(p -> p.exercise().id()).containsExactly("db-press", "db-shoulder-press", "skull", "db-fly", "lateral");
        assertThat(plan.exercises().get(4).reps()).isEqualTo(10);
    }

    @Test
    void acceptsAListInAnyOrderFromTheToleratedFallback() {
        String answer = "{\"name\":\"Push\",\"description\":\"\",\"exercises\":[" +
            "{\"exerciseId\":\"lateral\",\"sets\":3,\"reps\":12,\"restSeconds\":60}," +
            "{\"exerciseId\":\"db-press\",\"sets\":4,\"reps\":8,\"restSeconds\":120}," +
            "{\"exerciseId\":\"db-shoulder-press\",\"sets\":3,\"reps\":8,\"restSeconds\":90}," +
            "{\"exerciseId\":\"kickback\",\"sets\":3,\"reps\":12,\"restSeconds\":60}," +
            "{\"exerciseId\":\"db-fly\",\"sets\":3,\"reps\":12,\"restSeconds\":60}]}";
        PlanGenerator.Check check = PlanGenerator.check(answer, pushSlots(), JSON);
        assertThat(check.problems()).isEmpty();
        assertThat(check.plan().orElseThrow().exercises()).extracting(p -> p.exercise().id()).containsExactly("db-press", "db-shoulder-press", "kickback", "db-fly", "lateral");
        assertThat(check.plan().orElseThrow().description()).isNull();
    }

    @Test
    void reportsUnknownIdsDuplicatesRangesAndMissingPositions() {
        String answer = "{\"name\":\"Push\",\"exercises\":{" +
            "\"1_chest\":{\"exerciseId\":\"made-up\",\"sets\":3,\"reps\":8,\"restSeconds\":120}," +
            "\"2_shoulders\":{\"exerciseId\":\"db-shoulder-press\",\"sets\":9,\"reps\":15,\"restSeconds\":30}," +
            "\"3_triceps\":{\"exerciseId\":\"skull\",\"sets\":3,\"reps\":12,\"restSeconds\":60}}}";
        PlanGenerator.Check check = PlanGenerator.check(answer, pushSlots(), JSON);
        assertThat(check.plan()).isEmpty();
        assertThat(check.name()).isEqualTo("Push");
        assertThat(check.problems()).anySatisfy(p -> assertThat(p).contains("expected exactly 5"));
        assertThat(check.problems()).anySatisfy(p -> assertThat(p).contains("1_chest: exerciseId not allowed"));
        assertThat(check.problems()).anySatisfy(p -> assertThat(p).contains("2_shoulders: sets"));
        assertThat(check.problems()).anySatisfy(p -> assertThat(p).contains("2_shoulders: reps must be 6-9"));
        assertThat(check.problems()).anySatisfy(p -> assertThat(p).contains("4_chest is missing"));
        assertThat(PlanGenerator.check("keine Ahnung", pushSlots(), JSON).problems()).containsExactly("no JSON object");
    }

    @Test
    void theFallbackIsDeterministicAndValid() {
        List<PlanGenerator.Slot> slots = pushSlots();
        PlanGenerator.Plan plan = PlanGenerator.fallback(slots, resolve("Push-Tag mit Kurzhanteln"), "de", null, null);
        assertThat(plan.name()).isEqualTo("KI-Plan: Brust, Schultern, Trizeps");
        assertThat(plan.exercises()).hasSize(5);
        assertThat(plan.exercises()).extracting(p -> p.exercise().id()).doesNotHaveDuplicates();
        assertThat(plan.exercises()).allSatisfy(p -> {
            assertThat(p.slot().ids()).contains(p.exercise().id());
            assertThat(p.slot().reps().contains(p.reps())).isTrue();
            assertThat(p.slot().rest().contains(p.restSeconds())).isTrue();
            assertThat(p.restSeconds() % 15).isZero();
        });
        assertThat(PlanGenerator.fallback(slots, resolve("Push"), "en", "Mine", "Text").name()).isEqualTo("Mine");
    }

    private static List<String> ids(List<PlanGenerator.Candidate> candidates) {
        return candidates.stream().map(PlanGenerator.Candidate::id).toList();
    }
}
