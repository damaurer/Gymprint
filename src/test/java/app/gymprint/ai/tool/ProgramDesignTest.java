package app.gymprint.ai.tool;

import static org.assertj.core.api.Assertions.assertThat;

import app.gymprint.exercise.service.ExerciseSummaryDto;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.node.ObjectNode;

/** Regeln der Programmerstellung (#107, docs/02 §3.7.9): Split, Umfang, Rahmen, Prüfung, Auswertung, Zielgewichte. */
class ProgramDesignTest {

    private static final JsonMapper JSON = JsonMapper.builder().build();

    private static ProgramDesign.Option ex(String id, String equipment, String pattern, String difficulty, String... muscles) {
        ExerciseSummaryDto dto = new ExerciseSummaryDto(
            UUID.nameUUIDFromBytes(id.getBytes()),
            id,
            id,
            id,
            List.of(),
            "strength",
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
        return new ProgramDesign.Option(id, dto);
    }

    private static final List<ProgramDesign.Option> POOL = List.of(
        ex("db-press", "dumbbell", "horizontal_press", "beginner", "chest", "triceps"),
        ex("push-up", "bodyweight", "horizontal_press", "beginner", "chest", "triceps"),
        ex("db-fly", "dumbbell", "chest_fly", "beginner", "chest"),
        ex("db-row", "dumbbell", "horizontal_pull", "beginner", "lats", "upper_back"),
        ex("pull-up", "pull_up_bar", "vertical_pull", "intermediate", "lats", "biceps"),
        ex("db-shoulder-press", "dumbbell", "vertical_press", "beginner", "front_delts", "triceps"),
        ex("lateral", "dumbbell", "shoulder_raise", "beginner", "side_delts"),
        ex("goblet", "dumbbell", "squat", "beginner", "quads", "glutes"),
        ex("leg-press", "machine", "squat", "beginner", "quads", "glutes"),
        ex("lunge", "dumbbell", "lunge", "beginner", "quads", "glutes"),
        ex("rdl", "dumbbell", "hinge", "intermediate", "hamstrings", "glutes"),
        ex("hip-thrust", "bodyweight", "hip_extension", "beginner", "glutes"),
        ex("curl", "dumbbell", "elbow_flexion", "beginner", "biceps"),
        ex("kickback", "dumbbell", "elbow_extension", "beginner", "triceps"),
        ex("crunch", "bodyweight", "core_flexion", "beginner", "abs"),
        ex("plank", "bodyweight", "anti_extension", "beginner", "abs"),
        ex("snatch", "barbell", "olympic_lift", "expert", "quads", "glutes")
    );

    private static ProgramDesign.Profile profile(Integer days, Integer minutes, String experience, Set<String> patterns) {
        return new ProgramDesign.Profile("muscle_gain", experience, days, minutes, patterns, Set.of(), Set.of(), Set.of(), Set.of());
    }

    private static final List<ProgramDesign.Fact> FACTS = List.of(new ProgramDesign.Fact("F1", "profile", "Ziel: Muskelaufbau"), new ProgramDesign.Fact("F2", "gym", "Kein Gym"));

    @ParameterizedTest
    @CsvSource({ "1,full_body,1", "2,full_body,2", "3,full_body,3", "4,upper_lower,4", "5,push_pull_legs,5", "6,push_pull_legs,6", "9,push_pull_legs,6", "0,full_body,1" })
    void theSplitFollowsTheDays(int days, String split, int count) {
        ProgramDesign.Split result = ProgramDesign.split(days, "de");
        assertThat(result.key()).isEqualTo(split);
        assertThat(result.days()).hasSize(count);
        assertThat(result.days()).extracting(ProgramDesign.DayFrame::key).startsWith("d1");
    }

    @Test
    void labelsNameTheDays() {
        assertThat(ProgramDesign.split(3, "de").days()).extracting(ProgramDesign.DayFrame::label).containsExactly("Ganzkörper A", "Ganzkörper B", "Ganzkörper C");
        assertThat(ProgramDesign.split(4, "en").days()).extracting(ProgramDesign.DayFrame::label).containsExactly("Upper body A", "Lower body A", "Upper body B", "Lower body B");
        assertThat(ProgramDesign.split(6, "de").days()).extracting(ProgramDesign.DayFrame::label).containsExactly("Push A", "Pull A", "Beine A", "Push B", "Pull B", "Beine B");
    }

    @Test
    void theExerciseCountGrowsWithTheMinutes() {
        PlanGenerator.Focus focus = PlanGenerator.focus("");
        int short_ = ProgramDesign.exerciseCount(30, focus);
        int hour = ProgramDesign.exerciseCount(60, focus);
        int long_ = ProgramDesign.exerciseCount(120, focus);
        assertThat(short_).isBetween(PlanGenerator.MIN_EXERCISES, hour);
        assertThat(hour).isBetween(short_, long_);
        assertThat(long_).isLessThanOrEqualTo(PlanGenerator.MAX_EXERCISES);
        assertThat(ProgramDesign.exerciseCount(10, focus)).isEqualTo(PlanGenerator.MIN_EXERCISES);
    }

    @Test
    void limitationsAndDifficultyFilterExercises() {
        Set<String> patterns = ProgramDesign.avoidedPatterns(List.of("lower_back", "knee_left"), List.of("overhead"));
        assertThat(patterns).contains("hinge", "lunge", "vertical_press", "olympic_lift").doesNotContain("squat");
        ProgramDesign.Profile limited = profile(3, 60, "intermediate", patterns);
        assertThat(ProgramDesign.allowed(byId("rdl").exercise(), limited)).isFalse();
        assertThat(ProgramDesign.allowed(byId("db-shoulder-press").exercise(), limited)).isFalse();
        assertThat(ProgramDesign.allowed(byId("goblet").exercise(), limited)).isTrue();
        // Anfänger ohne fortgeschrittene, Fortgeschrittene ohne Experten-Übungen
        assertThat(ProgramDesign.allowed(byId("snatch").exercise(), profile(3, 60, "beginner", Set.of()))).isFalse();
        assertThat(ProgramDesign.allowed(byId("snatch").exercise(), profile(3, 60, "intermediate", Set.of()))).isFalse();
        assertThat(ProgramDesign.allowed(byId("snatch").exercise(), profile(3, 60, "advanced", Set.of()))).isTrue();
        ProgramDesign.Profile excluded = new ProgramDesign.Profile(null, null, null, null, Set.of(), Set.of(), Set.of(byId("curl").exercise().id()), Set.of(), Set.of());
        assertThat(ProgramDesign.allowed(byId("curl").exercise(), excluded)).isFalse();
    }

    @Test
    void aNewFrameHasPositionsFromAllowedCandidatesPerDay() {
        ProgramDesign.Frame frame = ProgramDesign.newFrame("new", POOL, profile(3, 60, "intermediate", Set.of()), "de", false, 40);
        assertThat(frame.days()).hasSize(3);
        assertThat(frame.update()).isFalse();
        for (ProgramDesign.DayPlan day : frame.days()) {
            assertThat(day.positions()).hasSizeGreaterThanOrEqualTo(PlanGenerator.MIN_EXERCISES);
            day.positions().forEach(p -> assertThat(p.candidates()).isNotEmpty().allMatch(c -> POOL.contains(c)));
        }
        String schema = ProgramDesign.schema(frame, FACTS, JSON);
        JsonNode node = JSON.readTree(schema);
        assertThat(node.at("/properties/days/required")).hasSize(3);
        assertThat(node.at("/properties/changes/items/properties/reason/enum").toString()).contains("stagnation", "new_program");
        assertThat(node.at("/properties/changes/items/properties/facts/items/enum").toString()).contains("F1", "F2");
    }

    @Test
    void theCheckAcceptsAValidNewProgramAndRejectsMissingFacts() {
        ProgramDesign.Frame frame = ProgramDesign.newFrame("new", POOL, profile(2, 45, "intermediate", Set.of()), "de", false, 40);
        ObjectNode answer = pick(frame);
        for (ProgramDesign.DayPlan day : frame.days()) {
            ObjectNode change = answer.withArray("changes").addObject();
            change.put("day", day.frame().key());
            change.put("position", "");
            change.put("reason", "new_program");
            change.put("explanation", "Ganzkörper zweimal pro Woche.");
            change.putArray("facts").add("F1");
        }
        ProgramDesign.Check ok = ProgramDesign.check(answer.toString(), frame, FACTS, JSON);
        assertThat(ok.problems()).isEmpty();
        assertThat(ok.result()).isPresent();

        answer.withArray("changes").forEach(c -> ((ObjectNode) c).putArray("facts").add("F9"));
        ProgramDesign.Check unknown = ProgramDesign.check(answer.toString(), frame, FACTS, JSON);
        assertThat(unknown.result()).isEmpty();
        assertThat(unknown.problems()).anyMatch(p -> p.contains("facts must name existing fact ids"));

        answer.remove("changes");
        answer.putArray("changes");
        assertThat(ProgramDesign.check(answer.toString(), frame, FACTS, JSON).problems()).anyMatch(p -> p.contains("change for d1 is missing"));
    }

    @Test
    void theCheckRejectsForeignExercisesAndValuesOutsideTheRange() {
        ProgramDesign.Frame frame = ProgramDesign.newFrame("new", POOL, profile(1, 45, "intermediate", Set.of()), "de", false, 40);
        ObjectNode answer = pick(frame);
        ObjectNode first = (ObjectNode) answer.at("/days/d1/exercises").properties().iterator().next().getValue();
        first.put("exerciseId", "snatch");
        first.put("reps", 99);
        ProgramDesign.Check check = ProgramDesign.check(answer.toString(), frame, FACTS, JSON);
        assertThat(check.result()).isEmpty();
        assertThat(check.problems()).anyMatch(p -> p.contains("exerciseId not allowed"));
        assertThat(ProgramDesign.check("kein JSON", frame, FACTS, JSON).problems()).containsExactly("no JSON object");
    }

    @Test
    void anUpdateLimitsExchangesAndReplacesUnavailableExercises() {
        ProgramDesign.Profile profile = profile(1, 60, "intermediate", Set.of());
        List<ProgramDesign.CurrentExercise> exercises = new ArrayList<>();
        for (String id : List.of("db-press", "db-row", "goblet", "lateral", "curl", "crunch")) {
            ProgramDesign.Option option = byId(id);
            exercises.add(new ProgramDesign.CurrentExercise(option.exercise().id(), option, 3, 10, 90, !"goblet".equals(id), "crunch".equals(id)));
        }
        ProgramDesign.Frame frame = ProgramDesign.updateFrame(
            "rebuild",
            List.of(new ProgramDesign.CurrentDay(UUID.randomUUID(), "Tag A", exercises)),
            POOL,
            profile,
            "de",
            true,
            Map.of(byId("db-press").exercise().id(), Set.of(byId("push-up").exercise().id()))
        );
        assertThat(frame.update()).isTrue();
        // FR-13: ein Drittel von 6 plus die nicht mehr ausführbare
        assertThat(frame.maxExchanges()).isEqualTo(3);
        List<ProgramDesign.Position> positions = frame.days().getFirst().positions();
        ProgramDesign.Position goblet = positions.stream().filter(p -> p.current().id().equals("goblet")).findFirst().orElseThrow();
        assertThat(goblet.mustReplace()).isTrue();
        // FR-16: gleiches Bewegungsmuster zuerst
        assertThat(goblet.candidates()).extracting(ProgramDesign.Option::id).first().isEqualTo("leg-press");
        assertThat(goblet.ids()).doesNotContain("goblet");
        ProgramDesign.Position crunch = positions.stream().filter(p -> p.current().id().equals("crunch")).findFirst().orElseThrow();
        assertThat(crunch.fixed()).isTrue();
        assertThat(crunch.ids()).containsExactly("crunch");
        // abgelehnter Austausch kommt nicht wieder
        ProgramDesign.Position press = positions.stream().filter(p -> p.current().id().equals("db-press")).findFirst().orElseThrow();
        assertThat(press.ids()).contains("db-press").doesNotContain("push-up");

        ObjectNode answer = pick(frame);
        // nicht ersetzte Pflichtposition
        ((ObjectNode) answer.at("/days/d1/exercises/" + goblet.key())).put("exerciseId", "leg-press");
        answer.putArray("changes");
        ProgramDesign.Check missing = ProgramDesign.check(answer.toString(), frame, FACTS, JSON);
        assertThat(missing.problems()).anyMatch(p -> p.contains("change for d1." + goblet.key() + " is missing"));
        ObjectNode change = answer.withArray("changes").addObject();
        change.put("day", "d1");
        change.put("position", goblet.key());
        change.put("reason", "equipment_unavailable");
        change.put("explanation", "Die Kurzhantel fehlt.");
        change.putArray("facts").add("F2");
        assertThat(ProgramDesign.check(answer.toString(), frame, FACTS, JSON).problems()).isEmpty();
    }

    /** Akzeptanz unter 50 % (FR-18, #109): halb so viele freiwillige Austausche, Pflichtersatz bleibt. */
    @Test
    void lowAcceptanceHalvesTheVoluntaryExchanges() {
        List<ProgramDesign.CurrentExercise> exercises = new ArrayList<>();
        for (String id : List.of("db-press", "db-row", "goblet", "lateral", "curl", "crunch")) {
            ProgramDesign.Option option = byId(id);
            exercises.add(new ProgramDesign.CurrentExercise(option.exercise().id(), option, 3, 10, 90, !"goblet".equals(id), false));
        }
        List<ProgramDesign.CurrentDay> days = List.of(new ProgramDesign.CurrentDay(UUID.randomUUID(), "Tag A", exercises));
        ProgramDesign.Profile profile = profile(1, 60, "intermediate", Set.of());
        assertThat(ProgramDesign.updateFrame("rebuild", days, POOL, profile, "de", true, Map.of(), false).maxExchanges()).isEqualTo(3);
        // 6 / 3 = 2 freiwillige, halbiert 1, dazu die nicht mehr ausführbare
        assertThat(ProgramDesign.updateFrame("rebuild", days, POOL, profile, "de", true, Map.of(), true).maxExchanges()).isEqualTo(2);
    }

    @Test
    void anIntensityUpdateKeepsAllExercises() {
        List<ProgramDesign.CurrentExercise> exercises = new ArrayList<>();
        for (String id : List.of("db-press", "db-row", "goblet")) {
            ProgramDesign.Option option = byId(id);
            exercises.add(new ProgramDesign.CurrentExercise(option.exercise().id(), option, 3, 8, 90, true, false));
        }
        ProgramDesign.Frame frame = ProgramDesign.updateFrame("intensity", List.of(new ProgramDesign.CurrentDay(UUID.randomUUID(), "A", exercises)), POOL, profile(1, 60, null, Set.of()), "de", false, Map.of());
        assertThat(frame.maxExchanges()).isZero();
        assertThat(frame.days().getFirst().positions()).allMatch(p -> p.candidates().size() == 1);
    }

    @Test
    void exercisesRemovedByTheUserDoNotComeBackAsReplacement() {
        List<ProgramDesign.CurrentExercise> exercises = new ArrayList<>();
        for (String id : List.of("goblet", "db-row", "curl")) {
            ProgramDesign.Option option = byId(id);
            exercises.add(new ProgramDesign.CurrentExercise(option.exercise().id(), option, 3, 10, 90, true, false));
        }
        UUID dayId = UUID.randomUUID();
        ProgramDesign.Frame open = ProgramDesign.updateFrame("rebuild", List.of(new ProgramDesign.CurrentDay(dayId, "A", exercises)), POOL, profile(1, 60, null, Set.of()), "de", true, Map.of());
        assertThat(open.days().getFirst().positions().getFirst().ids()).contains("leg-press");
        ProgramDesign.Frame frame = ProgramDesign.updateFrame(
            "rebuild",
            List.of(new ProgramDesign.CurrentDay(dayId, "A", exercises, Set.of(byId("leg-press").exercise().id()))),
            POOL,
            profile(1, 60, null, Set.of()),
            "de",
            true,
            Map.of()
        );
        assertThat(frame.days().getFirst().positions().getFirst().ids()).contains("goblet").doesNotContain("leg-press");
    }

    @Test
    void aChangedRestNeedsAReason() {
        List<ProgramDesign.CurrentExercise> exercises = new ArrayList<>();
        for (String id : List.of("db-press", "db-row", "goblet")) {
            ProgramDesign.Option option = byId(id);
            exercises.add(new ProgramDesign.CurrentExercise(option.exercise().id(), option, 3, 8, 90, true, false));
        }
        ProgramDesign.Frame frame = ProgramDesign.updateFrame("intensity", List.of(new ProgramDesign.CurrentDay(UUID.randomUUID(), "A", exercises)), POOL, profile(1, 60, null, Set.of()), "de", false, Map.of());
        ObjectNode answer = pick(frame);
        assertThat(ProgramDesign.check(answer.toString(), frame, FACTS, JSON).problems()).isEmpty();
        ProgramDesign.Position first = frame.days().getFirst().positions().getFirst();
        int other = first.rest().min() != 90 ? first.rest().min() : first.rest().max();
        ((ObjectNode) answer.at("/days/d1/exercises/" + first.key())).put("restSeconds", other);
        assertThat(ProgramDesign.check(answer.toString(), frame, FACTS, JSON).problems()).anyMatch(p -> p.contains("change for d1." + first.key() + " is missing"));
    }

    @Test
    void theHealthCheckIgnoresExerciseNamesWithBodyParts() {
        assertThat(ProgramProposalJob.HEALTH_TERMS.matcher("Kniebeugen und Schulterdrücken trainieren Beine und Schultern.").find()).isFalse();
        assertThat(ProgramProposalJob.HEALTH_TERMS.matcher("Squats and a shoulder press, three days in Spain.").find()).isFalse();
        assertThat(ProgramProposalJob.HEALTH_TERMS.matcher("Wegen deiner Schmerzen im Knie meiden wir Ausfallschritte.").find()).isTrue();
        assertThat(ProgramProposalJob.HEALTH_TERMS.matcher("Because of your knee pain we avoid lunges.").find()).isTrue();
        assertThat(ProgramProposalJob.HEALTH_TERMS.matcher("Deine Einschränkung am Rücken ist berücksichtigt.").find()).isTrue();
    }

    @Test
    void stagnationNeedsThreeSessionsWithoutProgress() {
        UUID id = UUID.randomUUID();
        Instant t = Instant.parse("2026-10-01T10:00:00Z");
        List<ProgramDesign.Occurrence> flat = List.of(
            new ProgramDesign.Occurrence(t, new BigDecimal("60"), 8, null),
            new ProgramDesign.Occurrence(t.plusSeconds(86_400 * 3), new BigDecimal("60"), 8, null),
            new ProgramDesign.Occurrence(t.plusSeconds(86_400 * 6), new BigDecimal("60"), 7, null),
            new ProgramDesign.Occurrence(t.plusSeconds(86_400 * 9), new BigDecimal("57.5"), 8, null)
        );
        assertThat(ProgramDesign.stats(id, flat).stagnated()).isTrue();
        List<ProgramDesign.Occurrence> rising = new ArrayList<>(flat);
        rising.add(new ProgramDesign.Occurrence(t.plusSeconds(86_400 * 12), new BigDecimal("62.5"), 8, null));
        assertThat(ProgramDesign.stats(id, rising).stagnated()).isFalse();
        assertThat(ProgramDesign.stats(id, flat.subList(0, 2)).stagnated()).isFalse();
    }

    @Test
    void oftenSkippedAndUpdateKind() {
        UUID id = UUID.randomUUID();
        Instant t = Instant.parse("2026-10-01T10:00:00Z");
        List<ProgramDesign.Occurrence> skipped = List.of(
            new ProgramDesign.Occurrence(t, null, null, "skipped"),
            new ProgramDesign.Occurrence(t.plusSeconds(10), null, null, "skipped"),
            new ProgramDesign.Occurrence(t.plusSeconds(20), null, null, "skipped"),
            new ProgramDesign.Occurrence(t.plusSeconds(30), new BigDecimal("20"), 10, null)
        );
        ProgramDesign.ExerciseStats stats = ProgramDesign.stats(id, skipped);
        assertThat(stats.oftenSkipped()).isTrue();
        assertThat(ProgramDesign.updateKind(false, List.of(stats), false)).isEqualTo("rebuild");
        assertThat(ProgramDesign.updateKind(false, List.of(), false)).isEqualTo("intensity");
        assertThat(ProgramDesign.updateKind(false, List.of(), true)).isEqualTo("rebuild");
        assertThat(ProgramDesign.updateKind(true, List.of(), false)).isEqualTo("rebuild");
    }

    @Test
    void targetWeightsComeFromHistoryAndFitTheDevice() {
        UUID id = UUID.randomUUID();
        ProgramDesign.ExerciseStats stats = new ProgramDesign.ExerciseStats(id, 3, 0, 0, new BigDecimal("50"), 10, new BigDecimal("60"), 8, false);
        // 60 × (1 + 8/30) / (1 + 10/30) = 57 → auf 2,5 gerundet
        assertThat(ProgramDesign.targetWeight(stats, 10, ProgramDesign.DeviceRange.NONE)).isEqualByComparingTo("57.5");
        // Kurzhanteln bis 30 kg in 2-kg-Schritten
        ProgramDesign.ExerciseStats heavy = new ProgramDesign.ExerciseStats(id, 3, 0, 0, null, null, new BigDecimal("40"), 8, false);
        assertThat(ProgramDesign.targetWeight(heavy, 8, new ProgramDesign.DeviceRange(new BigDecimal("2"), new BigDecimal("2"), new BigDecimal("30")))).isEqualByComparingTo("30");
        assertThat(ProgramDesign.targetWeight(null, 8, ProgramDesign.DeviceRange.NONE)).isNull();
        assertThat(ProgramDesign.targetWeight(new ProgramDesign.ExerciseStats(id, 1, 0, 0, null, 12, null, 12, false), 8, ProgramDesign.DeviceRange.NONE)).isNull();
    }

    @Test
    void replacementsKeepPatternOrMuscle() {
        assertThat(ProgramDesign.similar(byId("goblet"), byId("leg-press"))).isTrue();
        assertThat(ProgramDesign.similar(byId("goblet"), byId("lunge"))).isTrue();
        assertThat(ProgramDesign.similar(byId("goblet"), byId("curl"))).isFalse();
    }

    private static ProgramDesign.Option byId(String id) {
        return POOL.stream().filter(o -> o.id().equals(id)).findFirst().orElseThrow();
    }

    /** Antwort mit dem ersten erlaubten Kandidaten und den Mitten der Bereiche; bisherige Werte, wenn vorhanden. */
    static ObjectNode pick(ProgramDesign.Frame frame) {
        ObjectNode root = JSON.createObjectNode();
        root.put("name", "Test");
        ObjectNode days = root.putObject("days");
        for (ProgramDesign.DayPlan day : frame.days()) {
            ObjectNode exercises = days.putObject(day.frame().key()).putObject("exercises");
            Set<String> used = new java.util.HashSet<>();
            for (ProgramDesign.Position p : day.positions()) {
                String id = p.candidates().stream().map(ProgramDesign.Option::id).filter(used::add).findFirst().orElseThrow();
                ObjectNode item = exercises.putObject(p.key());
                item.put("exerciseId", id);
                item.put("sets", p.currentSets() == null ? 3 : p.currentSets());
                item.put("reps", p.currentReps() != null && p.reps().contains(p.currentReps()) ? p.currentReps() : p.reps().middle(1));
                item.put("restSeconds", p.currentRest() != null && p.rest().contains(p.currentRest()) ? p.currentRest() : p.rest().middle(15));
            }
        }
        root.putArray("changes");
        return root;
    }
}
