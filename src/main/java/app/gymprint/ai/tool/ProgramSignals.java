package app.gymprint.ai.tool;

import app.gymprint.workout.service.WorkoutHistoryService;
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.node.ObjectNode;

/**
 * Signale der nächtlichen Auswertung (#109, FR-31, docs/02 §3.7.9 „Leistungsdaten“), deterministisch aus Programm und
 * Einheiten seit Beginn der aktiven Version. Ohne Signal kein Modellaufruf; mit Signal ein kurzer Aufruf
 * ({@link #prompt}, {@link #schema}) mit strukturierter Antwort ({@link #parse}). Die niedrige Akzeptanz
 * ({@link #LOW_ACCEPTANCE}) ist nur Begleitumstand: Sie allein löst keinen Aufruf aus (sonst brächte häufiges Ablehnen
 * mehr Vorschläge), geht aber als Fakt in die Entscheidung ein (FR-18, FA-PROG-14).
 */
public final class ProgramSignals {

    public static final String STAGNATION = "stagnation";
    public static final String EXCEEDED_TARGETS = "exceeded_targets";
    public static final String LOW_FULFILMENT = "low_fulfilment";
    public static final String OFTEN_SKIPPED = "often_skipped";
    public static final String OFTEN_REPLACED = "often_replaced";
    public static final String LOW_ADHERENCE = "low_adherence";
    public static final String FREQUENT_MOVES = "frequent_moves";
    public static final String LONG_UNCHANGED = "long_unchanged";
    public static final String LOW_RATING = "low_rating";
    public static final String LOW_ACCEPTANCE = "low_acceptance";

    private ProgramSignals() {}

    /**
     * Schwellen (siehe {@code ProgramRules.Thresholds}, gepflegt in der Administration, #110); {@code minAcceptance}
     * Schwelle der Akzeptanzquote (0 bis 1), {@code disabled} ausgeschaltete Signale.
     */
    public record Thresholds(
        int stagnatingExercises,
        int exceedingExercises,
        int exceedSessions,
        int exceedReps,
        double minAdherence,
        int adherenceWeeks,
        double minFulfilment,
        int replacedTimes,
        int moves,
        int unchangedWeeks,
        double maxRating,
        double minAcceptance,
        java.util.Set<String> disabled
    ) {
        public static final Thresholds DEFAULTS = new Thresholds(2, 2, 2, 3, 0.6, 2, 0.7, 3, 3, 8, 2.0);

        public Thresholds {
            disabled = disabled == null ? java.util.Set.of() : java.util.Set.copyOf(disabled);
        }

        public Thresholds(
            int stagnatingExercises,
            int exceedingExercises,
            int exceedSessions,
            int exceedReps,
            double minAdherence,
            int adherenceWeeks,
            double minFulfilment,
            int replacedTimes,
            int moves,
            int unchangedWeeks,
            double maxRating
        ) {
            this(stagnatingExercises, exceedingExercises, exceedSessions, exceedReps, minAdherence, adherenceWeeks, minFulfilment, replacedTimes, moves, unchangedWeeks, maxRating, 0.5, java.util.Set.of());
        }

        /** Aus den Regeln der Administration (#110). */
        public static Thresholds of(app.gymprint.program.service.ProgramRules rules) {
            app.gymprint.program.service.ProgramRules.Thresholds t = rules.thresholds();
            java.util.Set<String> off = new java.util.HashSet<>();
            rules.signals().forEach((key, on) -> {
                if (!on) {
                    off.add(key);
                }
            });
            return new Thresholds(
                t.stagnatingExercises(),
                t.exceedingExercises(),
                t.exceedSessions(),
                t.exceedReps(),
                t.minAdherencePercent() / 100.0,
                t.adherenceWeeks(),
                t.minFulfilmentPercent() / 100.0,
                t.replacedTimes(),
                t.moves(),
                t.unchangedWeeks(),
                t.maxRating(),
                rules.acceptancePercent() / 100.0,
                off
            );
        }
    }

    /** Eingaben aus dem Modul {@code program}: Ziele je Übung, Tage pro Woche, Versionsbeginn, Verschiebungen, Akzeptanz. */
    public record Input(
        Map<UUID, Integer> targetReps,
        int plannedPerWeek,
        Instant versionStartedAt,
        int moves,
        Optional<Double> acceptance,
        List<String> rejectionReasons,
        List<WorkoutHistoryService.ProgramHistorySession> sessions
    ) {}

    /** Ein Signal mit Schlüssel und Zahlen für den Fakt (ohne Übungsnamen, ohne Inhalte). */
    public record Signal(String key, Map<String, Object> values) {
        public boolean triggers() {
            return !LOW_ACCEPTANCE.equals(key);
        }
    }

    /** Antwort des Modells: Vorschlag ja/nein, Art und Begründung (Sprache der Person). */
    public record Decision(boolean propose, String kind, String reason) {}

    public static List<Signal> compute(Input input, Instant now, Thresholds t) {
        List<Signal> signals = new ArrayList<>();
        Map<UUID, List<ProgramDesign.Occurrence>> occurrences = new LinkedHashMap<>();
        Map<UUID, List<Integer>> reps = new HashMap<>();
        int replacedMax = 0;
        Map<UUID, Integer> replaced = new HashMap<>();
        int planned = 0;
        int done = 0;
        int programSessions = 0;
        for (WorkoutHistoryService.ProgramHistorySession session : input.sessions()) {
            if (session.programDayId() != null) {
                programSessions++;
            }
            for (WorkoutHistoryService.HistoryExercise exercise : session.exercises()) {
                if (exercise.exerciseId() == null) {
                    continue;
                }
                String status = exercise.status();
                if ("replaced".equals(status)) {
                    replaced.merge(exercise.exerciseId(), 1, Integer::sum);
                }
                if (!input.targetReps().containsKey(exercise.exerciseId())) {
                    continue;
                }
                if (session.programDayId() != null && !"added".equals(status)) {
                    planned++;
                    if (!"skipped".equals(status) && !"replaced".equals(status)) {
                        done++;
                    }
                }
                occurrences.computeIfAbsent(exercise.exerciseId(), id -> new ArrayList<>()).add(new ProgramDesign.Occurrence(session.endedAt(), exercise.bestWeightKg(), exercise.bestReps(), status));
                if (!"skipped".equals(status) && exercise.bestReps() != null) {
                    reps.computeIfAbsent(exercise.exerciseId(), id -> new ArrayList<>()).add(exercise.bestReps());
                }
            }
        }
        for (int count : replaced.values()) {
            replacedMax = Math.max(replacedMax, count);
        }

        int stagnating = 0;
        int skipped = 0;
        for (Map.Entry<UUID, List<ProgramDesign.Occurrence>> entry : occurrences.entrySet()) {
            ProgramDesign.ExerciseStats stats = ProgramDesign.stats(entry.getKey(), entry.getValue());
            if (stats.stagnated()) {
                stagnating++;
            }
            if (stats.oftenSkipped()) {
                skipped++;
            }
        }
        if (stagnating >= t.stagnatingExercises()) {
            signals.add(new Signal(STAGNATION, Map.of("exercises", stagnating)));
        }

        int exceeding = 0;
        for (Map.Entry<UUID, List<Integer>> entry : reps.entrySet()) {
            Integer target = input.targetReps().get(entry.getKey());
            List<Integer> list = entry.getValue();
            if (target == null || target <= 0 || list.size() < t.exceedSessions()) {
                continue;
            }
            boolean all = list.subList(list.size() - t.exceedSessions(), list.size()).stream().allMatch(r -> r >= target + t.exceedReps());
            if (all) {
                exceeding++;
            }
        }
        if (exceeding >= t.exceedingExercises()) {
            signals.add(new Signal(EXCEEDED_TARGETS, Map.of("exercises", exceeding, "sessions", t.exceedSessions())));
        }

        if (planned > 0 && programSessions >= 3) {
            double fulfilment = (double) done / planned;
            if (fulfilment < t.minFulfilment()) {
                signals.add(new Signal(LOW_FULFILMENT, Map.of("percent", Math.round(fulfilment * 100))));
            }
        }
        if (skipped >= 1) {
            signals.add(new Signal(OFTEN_SKIPPED, Map.of("exercises", skipped)));
        }
        if (replacedMax >= t.replacedTimes()) {
            signals.add(new Signal(OFTEN_REPLACED, Map.of("times", replacedMax)));
        }

        if (input.versionStartedAt() != null && input.plannedPerWeek() > 0) {
            long weeks = Duration.between(input.versionStartedAt(), now).toDays() / 7;
            if (weeks >= t.adherenceWeeks()) {
                long expected = weeks * input.plannedPerWeek();
                double adherence = (double) programSessions / expected;
                if (adherence < t.minAdherence()) {
                    signals.add(new Signal(LOW_ADHERENCE, Map.of("sessions", programSessions, "planned", expected)));
                }
            }
            if (weeks >= t.unchangedWeeks()) {
                signals.add(new Signal(LONG_UNCHANGED, Map.of("weeks", weeks)));
            }
        }
        if (input.moves() >= t.moves()) {
            signals.add(new Signal(FREQUENT_MOVES, Map.of("moves", input.moves(), "days", 28)));
        }

        List<Integer> ratings = input.sessions().stream().map(WorkoutHistoryService.ProgramHistorySession::rating).filter(r -> r != null && r >= 1 && r <= 5).toList();
        if (ratings.size() >= 3) {
            double average = ratings.subList(ratings.size() - 3, ratings.size()).stream().mapToInt(Integer::intValue).average().orElse(5);
            if (average <= t.maxRating()) {
                signals.add(new Signal(LOW_RATING, Map.of("average", BigDecimal.valueOf(average).setScale(1, java.math.RoundingMode.HALF_UP))));
            }
        }
        if (input.acceptance().map(a -> a < t.minAcceptance()).orElse(false)) {
            signals.add(new Signal(LOW_ACCEPTANCE, Map.of("percent", Math.round(input.acceptance().get() * 100))));
        }
        // ausgeschaltete Signale (Administration, #110) zählen nicht
        return signals.stream().filter(signal -> !t.disabled().contains(signal.key())).toList();
    }

    /** Liegt ein Signal vor, das einen Modellaufruf rechtfertigt? */
    public static boolean anyTrigger(List<Signal> signals) {
        return signals.stream().anyMatch(Signal::triggers);
    }

    public static List<String> keys(List<Signal> signals) {
        return signals.stream().map(Signal::key).toList();
    }

    /** Fakt je Signal in der Sprache der Person, nur Zahlen. */
    static String fact(Signal signal, boolean en) {
        Map<String, Object> v = signal.values();
        return switch (signal.key()) {
            case STAGNATION -> en ? v.get("exercises") + " exercises without progress in the best set over 3 sessions (FR-14)" : v.get("exercises") + " Übungen beim besten Satz seit 3 Einheiten ohne Steigerung (FR-14)";
            case EXCEEDED_TARGETS -> en ? v.get("exercises") + " exercises clearly above the target reps in the last " + v.get("sessions") + " sessions" : v.get("exercises") + " Übungen in den letzten " + v.get("sessions") + " Einheiten deutlich über den Zielwiederholungen";
            case LOW_FULFILMENT -> en ? "Only " + v.get("percent") + " % of the planned exercises done" : "Nur " + v.get("percent") + " % der geplanten Übungen erledigt";
            case OFTEN_SKIPPED -> en ? v.get("exercises") + " exercises skipped often" : v.get("exercises") + " Übungen häufig übersprungen";
            case OFTEN_REPLACED -> en ? "An exercise was replaced " + v.get("times") + " times" : "Eine Übung wurde " + v.get("times") + "-mal ersetzt";
            case LOW_ADHERENCE -> en ? v.get("sessions") + " of " + v.get("planned") + " planned sessions done" : v.get("sessions") + " von " + v.get("planned") + " geplanten Einheiten absolviert";
            case FREQUENT_MOVES -> en ? v.get("moves") + " moved training days in " + v.get("days") + " days" : v.get("moves") + " verschobene Trainingstage in " + v.get("days") + " Tagen";
            case LONG_UNCHANGED -> en ? "Program unchanged for " + v.get("weeks") + " weeks" : "Programm seit " + v.get("weeks") + " Wochen unverändert";
            case LOW_RATING -> en ? "Average rating of the last 3 sessions: " + v.get("average") + " of 5" : "Bewertung der letzten 3 Einheiten im Schnitt " + v.get("average") + " von 5";
            case LOW_ACCEPTANCE -> en ? "Acceptance of the last proposals: " + v.get("percent") + " % (low: be reluctant)" : "Akzeptanz der letzten Vorschläge: " + v.get("percent") + " % (niedrig: zurückhaltend entscheiden)";
            default -> signal.key();
        };
    }

    /** Kurzer Prompt der Einzelfallentscheidung: Signale als Fakten, Ablehnungsgründe aus der festen Liste. */
    public static String prompt(List<Signal> signals, List<String> rejectionReasons, String language) {
        boolean en = "en".equals(language);
        StringBuilder text = new StringBuilder();
        text.append(
            en
                ? "You are a strength coach. Decide whether the current weekly training program should be revised now. Only the facts below count; there is no fixed interval. Prefer \"no\" when the facts are weak, and be reluctant when acceptance is low or proposals were rejected for the same reason. Answer as JSON with propose (true/false), kind (\"intensity\" = only sets, reps and rest; \"rebuild\" = also replace exercises) and reason (one or two short sentences in English for the athlete, naming the facts).\n\nFacts:\n"
                : "Du bist Krafttrainer. Entscheide, ob das aktuelle Wochenprogramm jetzt überarbeitet werden soll. Es zählen nur die Fakten unten; einen festen Abstand gibt es nicht. Sind die Fakten schwach, antworte eher mit nein, und sei zurückhaltend, wenn die Akzeptanz niedrig ist oder Vorschläge aus demselben Grund abgelehnt wurden. Antworte als JSON mit propose (true/false), kind (\"intensity\" = nur Sätze, Wiederholungen und Pausen; \"rebuild\" = auch Übungen tauschen) und reason (ein bis zwei kurze Sätze auf Deutsch für die Person, mit den Fakten).\n\nFakten:\n"
        );
        for (Signal signal : signals) {
            text.append("- ").append(fact(signal, en)).append('\n');
        }
        if (!rejectionReasons.isEmpty()) {
            text.append(en ? "- Recent rejections, reasons: " : "- Letzte Ablehnungen, Gründe: ").append(String.join(", ", rejectionReasons)).append('\n');
        }
        return text.toString();
    }

    public static String schema(JsonMapper json) {
        ObjectNode root = json.createObjectNode();
        root.put("type", "object");
        root.put("additionalProperties", false);
        ObjectNode properties = root.putObject("properties");
        properties.putObject("propose").put("type", "boolean");
        ObjectNode kind = properties.putObject("kind");
        kind.put("type", "string");
        kind.putArray("enum").add("intensity").add("rebuild");
        ObjectNode reason = properties.putObject("reason");
        reason.put("type", "string");
        reason.put("maxLength", 300);
        root.putArray("required").add("propose").add("kind").add("reason");
        return root.toString();
    }

    /** Liest die Antwort; leer, wenn sie nicht passt. */
    public static Optional<Decision> parse(String text, JsonMapper json) {
        JsonNode root = PlanGenerator.firstObject(text, json).orElse(null);
        if (root == null || !root.path("propose").isBoolean()) {
            return Optional.empty();
        }
        String kind = root.path("kind").asString("");
        if (!"intensity".equals(kind) && !"rebuild".equals(kind)) {
            kind = "rebuild";
        }
        String reason = root.path("reason").asString("").strip();
        if (reason.isEmpty()) {
            return Optional.empty();
        }
        return Optional.of(new Decision(root.path("propose").asBoolean(), kind, reason.length() > 300 ? reason.substring(0, 300) : reason));
    }
}
