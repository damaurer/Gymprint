package app.gymprint.workout.service;

import app.gymprint.exercise.domain.TrackingType;
import app.gymprint.plan.domain.SetSide;
import app.gymprint.workout.domain.SetType;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

/**
 * Rechenregeln für Kennzahlen und Bestleistungen einer Einheit (#67, docs/02 §3.7.15). Der Client rechnet mit
 * denselben Regeln ({@code frontend/src/app/core/workout/metrics.ts}); beide Seiten prüfen die gemeinsamen Fälle in
 * {@code docs/formate/kennzahlen-fixtures.json}. Ändert sich eine Regel, ändern sich beide Seiten und die Fälle
 * gemeinsam.
 *
 * <p>Gerechnet wird in ganzen Zehnteln (Gewicht in 0,1 kg, Distanz in 0,1 m), damit Java und TypeScript ohne
 * Gleitkomma-Abweichungen auf dieselben Werte kommen; gerundet wird kaufmännisch.
 *
 * <ul>
 *   <li>Aktive Zeit je Satz (FR-28): Start bis Abschluss, sonst die Dauer (Intervall: Dauer je Runde mal Runden),
 *       sonst {@link #SECONDS_PER_SET}; insgesamt höchstens die Gesamtdauer. Pause = Dauer minus aktive Zeit.
 *   <li>Volumen nur bei Wiederholungen mit Gewicht, ohne Aufwärmsätze (FR-25, FA-LOG-05). Arbeitszeit bei Halten,
 *       Intervall, Ausdauer, Gewicht und Strecke; Distanz aller Sätze.
 *   <li>Planerfüllung (FR-29): Normale Sätze in Reihenfolge gegen die Zielsätze; erfüllt mit mindestens 90 % der
 *       Zielwiederholungen bzw. Zielzeit (und Zieldistanz), beim Intervall je Runde. Ersetzte Übungen zählen als
 *       erfüllt, übersprungene nicht; Übungen ohne Zielsätze zählen nicht. Ohne geplante Sätze {@code null}.
 *   <li>Sätze (FR-25): Einseitig zählt ein Paar aus linker und rechter Seite als ein Satz (FA-TYPE-07).
 *   <li>Bestes Set (FR-05) je Erfassungsart: höchstes Gewicht (Körpergewicht: Zusatzgewicht, fehlend 0), bei
 *       Unterstützung das geringste Unterstützungsgewicht (FA-TYPE-09); bei Gleichstand mehr Wiederholungen, sonst der
 *       frühere Satz.
 *   <li>Geschätztes Maximum (FR-30, E-38): Epley, nur 1 bis 12 Wiederholungen, bei einer Wiederholung das Gewicht.
 *   <li>Bestleistungen (FA-RES-04) ohne Aufwärmsätze, je Übung und Art höchstens eine: Der beste Wert der Einheit
 *       übertrifft den besten Wert früherer Einheiten; ohne früheren Wert gibt es keine. Schwerstes Gewicht gilt je
 *       Wiederholungszahl: schwerer als alles, was früher mit mindestens so vielen Wiederholungen bewegt wurde (auch
 *       das Zusatzgewicht bei Körpergewicht). Geringste Unterstützung gilt ebenso je Wiederholungszahl: weniger als
 *       alles, was früher mit mindestens so vielen Wiederholungen nötig war. Schnellstes Tempo gilt je Distanz in ganzen
 *       Metern: schneller als alles, was früher über mindestens diese Distanz gelaufen wurde (#69); beim Tempo
 *       (Sekunden je Kilometer) ist weniger besser. Der Zusatz (Wiederholungen bzw. Meter) steht in {@code reps}.
 *   <li>Übersicht je Übung (#68, #69): Sätze, Aufwärmsätze, Wiederholungen gesamt, Volumen, Arbeitszeit, Distanz,
 *       bestes Set und bei einseitigen Sätzen der Seitenvergleich (Wiederholungen und Zeit je Seite), ohne
 *       Aufwärmsätze; dazu je Zeitart die längste Haltezeit, die Runden, das Tempo über alle Sätze mit Dauer und
 *       Distanz sowie die Gesamtstrecke mit Last.
 * </ul>
 */
public final class WorkoutMetrics {

    /** Ausführungszeit eines Satzes ohne Zeitangaben (FR-28, wie {@code PlanDuration.SECONDS_PER_SET}). */
    public static final int SECONDS_PER_SET = 45;

    /** Höchste Wiederholungszahl für das geschätzte Maximum (FR-30). */
    public static final int MAX_REPS_ESTIMATE = 12;

    /** Status einer Übung im Ergebnis (Daten ab #72). */
    public static final String REPLACED = "replaced";
    public static final String SKIPPED = "skipped";

    /** Arten der Bestleistung in der Reihenfolge der Anzeige. */
    public enum RecordKind {
        HEAVIEST_WEIGHT("kg", true),
        ESTIMATED_MAX("kg", true),
        LEAST_ASSISTANCE("kg", false),
        MOST_REPS("reps", true),
        LONGEST_HOLD("s", true),
        LONGEST_DISTANCE("m", true),
        FASTEST_PACE("s_per_km", false),
        MOST_ROUNDS("rounds", true);

        private final String unit;
        private final boolean higherIsBetter;

        RecordKind(String unit, boolean higherIsBetter) {
            this.unit = unit;
            this.higherIsBetter = higherIsBetter;
        }

        public String wire() {
            return name().toLowerCase(java.util.Locale.ROOT);
        }

        public String unit() {
            return unit;
        }

        boolean better(BigDecimal candidate, BigDecimal than) {
            int compared = candidate.compareTo(than);
            return higherIsBetter ? compared > 0 : compared < 0;
        }
    }

    /** Zielsatz aus dem Plan (nur die Werte, die für die Planerfüllung zählen). */
    public record Target(Integer reps, Integer durationSeconds, BigDecimal distanceMeters, Integer rounds) {}

    /** Protokollierter Satz. */
    public record Set(
        String id,
        SetType setType,
        BigDecimal weightKg,
        Integer reps,
        Integer durationSeconds,
        BigDecimal distanceMeters,
        Integer rounds,
        Instant startedAt,
        Instant completedAt,
        SetSide side
    ) {
        boolean warmup() {
            return setType == SetType.WARMUP;
        }
    }

    /** Übung einer Einheit; {@code key} ist die Übungs-ID, {@code status} {@code null}, ersetzt oder übersprungen. */
    public record Exercise(String key, TrackingType trackingType, String status, List<Target> targets, List<Set> sets) {
        public Exercise {
            targets = targets == null ? List.of() : List.copyOf(targets);
            sets = List.copyOf(sets);
        }
    }

    /** Kennzahlen; {@code planFulfillmentPercent} ist {@code null} ohne geplante Sätze. */
    public record Totals(
        int durationSeconds,
        int activeSeconds,
        int pauseSeconds,
        int setCount,
        BigDecimal volumeKg,
        int workSeconds,
        BigDecimal distanceMeters,
        Integer planFulfillmentPercent
    ) {}

    /** Wiederholungen und Zeit einer Seite im Seitenvergleich. */
    public record SideTotals(int reps, int durationSeconds) {}

    /**
     * Übersicht einer Übung der Einheit (#68) ohne Aufwärmsätze; {@code repsTotal} nur bei Arten mit Wiederholungen,
     * {@code volumeKg} nur bei Wiederholungen mit Gewicht, {@code left}/{@code right} nur bei Sätzen mit Seite. Je
     * Zeitart (#69, sonst {@code null}): {@code longestSeconds} bei Halten, {@code roundsTotal} beim Intervall,
     * {@code paceSecondsPerKm} bei Ausdauer, {@code loadDistanceMeters} bei Gewicht und Strecke.
     */
    public record Summary(
        int setCount,
        int warmupCount,
        Integer repsTotal,
        BigDecimal volumeKg,
        int workSeconds,
        BigDecimal distanceMeters,
        String bestSetId,
        SideTotals left,
        SideTotals right,
        Integer longestSeconds,
        Integer roundsTotal,
        Integer paceSecondsPerKm,
        BigDecimal loadDistanceMeters
    ) {}

    /**
     * Ein Wert, der eine Bestleistung sein kann; {@code reps} beim schwersten Gewicht und der Unterstützung die
     * Wiederholungen, beim Tempo die Distanz in ganzen Metern.
     */
    public record Candidate(RecordKind kind, Integer reps, BigDecimal value) {}

    /** Neue Bestleistung einer Einheit. */
    public record Record(String key, String setId, RecordKind kind, Integer reps, BigDecimal value) {}

    private WorkoutMetrics() {}

    // --- Kennzahlen ---

    public static Totals totals(Instant startedAt, Instant endedAt, List<Exercise> exercises) {
        int duration = (int) Math.min(Integer.MAX_VALUE, Math.max(0, Duration.between(startedAt, endedAt).toSeconds()));
        long active = 0;
        int sets = 0;
        long volumeTenths = 0;
        long work = 0;
        long distanceTenths = 0;
        for (Exercise exercise : exercises) {
            Set before = null;
            for (Set set : exercise.sets()) {
                if (!secondSide(before, set)) {
                    sets++;
                }
                before = set;
                active += activeSeconds(exercise.trackingType(), set);
                if (exercise.trackingType() == TrackingType.REPS_WEIGHT && !set.warmup() && set.weightKg() != null && set.reps() != null) {
                    volumeTenths += tenths(set.weightKg()) * set.reps();
                }
                work += workSeconds(exercise.trackingType(), set);
                if (set.distanceMeters() != null) {
                    distanceTenths += tenths(set.distanceMeters());
                }
            }
        }
        int activeSeconds = (int) Math.min(active, duration);
        return new Totals(
            duration,
            activeSeconds,
            duration - activeSeconds,
            sets,
            BigDecimal.valueOf(volumeTenths, 1),
            (int) Math.min(work, Integer.MAX_VALUE),
            BigDecimal.valueOf(distanceTenths, 1),
            planFulfillment(exercises)
        );
    }

    /** Rechte Seite direkt nach der linken: Beide zusammen sind ein Satz (FA-TYPE-07). */
    static boolean secondSide(Set before, Set set) {
        return set.side() == SetSide.RIGHT && before != null && before.side() == SetSide.LEFT;
    }

    static long activeSeconds(TrackingType type, Set set) {
        if (set.startedAt() != null && set.completedAt() != null) {
            return Math.max(0, Duration.between(set.startedAt(), set.completedAt()).toSeconds());
        }
        long work = workSeconds(type, set);
        return set.durationSeconds() != null ? work : SECONDS_PER_SET;
    }

    static long workSeconds(TrackingType type, Set set) {
        if (set.durationSeconds() == null) {
            return 0;
        }
        return switch (type) {
            case INTERVAL -> (long) set.durationSeconds() * rounds(set.rounds());
            case HOLD_TIME, ENDURANCE, WEIGHT_DISTANCE -> set.durationSeconds();
            default -> 0;
        };
    }

    // --- Planerfüllung (FR-29) ---

    public static Integer planFulfillment(List<Exercise> exercises) {
        long planned = 0;
        long done = 0;
        for (Exercise exercise : exercises) {
            boolean interval = exercise.trackingType() == TrackingType.INTERVAL;
            long exercisePlanned = 0;
            for (Target target : exercise.targets()) {
                exercisePlanned += interval ? rounds(target.rounds()) : 1;
            }
            planned += exercisePlanned;
            if (SKIPPED.equals(exercise.status())) {
                continue;
            }
            if (REPLACED.equals(exercise.status())) {
                done += exercisePlanned;
                continue;
            }
            List<Set> normal = exercise.sets().stream().filter(set -> !set.warmup()).toList();
            for (int i = 0; i < exercise.targets().size() && i < normal.size(); i++) {
                done += fulfilled(exercise.trackingType(), exercise.targets().get(i), normal.get(i));
            }
        }
        if (planned == 0) {
            return null;
        }
        return (int) ((200 * done + planned) / (2 * planned));
    }

    /** Erfüllte Sätze bzw. Runden eines Satzes gegen seinen Zielsatz. */
    static long fulfilled(TrackingType type, Target target, Set set) {
        if (type == TrackingType.INTERVAL) {
            if (!reaches(set.durationSeconds(), target.durationSeconds())) {
                return 0;
            }
            return Math.min(rounds(set.rounds()), rounds(target.rounds()));
        }
        boolean reached = switch (type) {
            case REPS_WEIGHT, REPS_BODYWEIGHT, REPS_ASSISTED -> reaches(set.reps(), target.reps());
            case HOLD_TIME -> reaches(set.durationSeconds(), target.durationSeconds());
            default -> reaches(set.durationSeconds(), target.durationSeconds()) && reachesTenths(set.distanceMeters(), target.distanceMeters());
        };
        return reached ? 1 : 0;
    }

    /** Mindestens 90 % des Ziels; ohne Ziel erfüllt. */
    private static boolean reaches(Integer value, Integer target) {
        if (target == null || target <= 0) {
            return true;
        }
        return value != null && 10L * value >= 9L * target;
    }

    private static boolean reachesTenths(BigDecimal value, BigDecimal target) {
        if (target == null || target.signum() <= 0) {
            return true;
        }
        return value != null && 10 * tenths(value) >= 9 * tenths(target);
    }

    private static int rounds(Integer rounds) {
        return rounds == null ? 1 : Math.max(rounds, 0);
    }

    // --- Bestes Set, geschätztes Maximum, Tempo ---

    /** Bestes Set (FR-05) bei Wiederholungen mit Gewicht ohne Aufwärmsätze; {@code null} ohne Satz mit Gewicht. */
    public static Set bestSet(List<Set> sets) {
        return bestSet(TrackingType.REPS_WEIGHT, sets);
    }

    /**
     * Bestes Set (FR-05) ohne Aufwärmsätze je Erfassungsart: Körpergewicht nach Zusatzgewicht (fehlend 0),
     * Unterstützung nach geringster Unterstützung (fehlend 0), sonst nach Gewicht (nur Sätze mit Gewicht); bei
     * Gleichstand mehr Wiederholungen. {@code null}, wenn kein Satz zählt.
     */
    public static Set bestSet(TrackingType type, List<Set> sets) {
        Set best = null;
        for (Set set : sets) {
            if (set.warmup()) {
                continue;
            }
            BigDecimal weight = set.weightKg();
            if (type == TrackingType.REPS_BODYWEIGHT || type == TrackingType.REPS_ASSISTED) {
                weight = weight == null ? BigDecimal.ZERO : weight;
            } else if (weight == null) {
                continue;
            }
            if (best == null) {
                best = set;
                continue;
            }
            BigDecimal bestWeight = best.weightKg() == null ? BigDecimal.ZERO : best.weightKg();
            int compared = Long.compare(tenths(weight), tenths(bestWeight));
            if (type == TrackingType.REPS_ASSISTED) {
                compared = -compared;
            }
            if (compared > 0 || (compared == 0 && reps(set) > reps(best))) {
                best = set;
            }
        }
        return best;
    }

    /** Übersicht einer Übung der Einheit (#68). */
    public static Summary summary(TrackingType type, List<Set> sets) {
        int count = 0;
        int warmups = 0;
        long reps = 0;
        boolean anyReps = false;
        long volumeTenths = 0;
        long work = 0;
        long distanceTenths = 0;
        boolean sided = false;
        int longest = 0;
        long rounds = 0;
        long paceSeconds = 0;
        long paceTenths = 0;
        long loadTenths = 0;
        int[] left = new int[2];
        int[] right = new int[2];
        Set before = null;
        for (Set set : sets) {
            if (set.warmup()) {
                warmups++;
                continue;
            }
            if (!secondSide(before, set)) {
                count++;
            }
            before = set;
            if (set.reps() != null) {
                reps += set.reps();
                anyReps = true;
            }
            if (type == TrackingType.REPS_WEIGHT && set.weightKg() != null && set.reps() != null) {
                volumeTenths += tenths(set.weightKg()) * set.reps();
            }
            work += workSeconds(type, set);
            if (set.distanceMeters() != null) {
                distanceTenths += tenths(set.distanceMeters());
            }
            if (set.durationSeconds() != null) {
                longest = Math.max(longest, set.durationSeconds());
            }
            if (set.rounds() != null) {
                rounds += set.rounds();
            }
            if (set.durationSeconds() != null && set.durationSeconds() > 0 && set.distanceMeters() != null && set.distanceMeters().signum() > 0) {
                paceSeconds += set.durationSeconds();
                paceTenths += tenths(set.distanceMeters());
            }
            if (set.weightKg() != null && set.weightKg().signum() > 0 && set.distanceMeters() != null) {
                loadTenths += tenths(set.distanceMeters());
            }
            if (set.side() != null) {
                sided = true;
                int[] side = set.side() == SetSide.LEFT ? left : right;
                side[0] += reps(set);
                side[1] += set.durationSeconds() == null ? 0 : set.durationSeconds();
            }
        }
        boolean withReps = type == TrackingType.REPS_WEIGHT || type == TrackingType.REPS_BODYWEIGHT || type == TrackingType.REPS_ASSISTED;
        Set best = bestSet(type, sets);
        return new Summary(
            count,
            warmups,
            withReps || anyReps ? (int) reps : null,
            type == TrackingType.REPS_WEIGHT ? BigDecimal.valueOf(volumeTenths, 1) : null,
            (int) Math.min(work, Integer.MAX_VALUE),
            BigDecimal.valueOf(distanceTenths, 1),
            best == null ? null : best.id(),
            sided ? new SideTotals(left[0], left[1]) : null,
            sided ? new SideTotals(right[0], right[1]) : null,
            type == TrackingType.HOLD_TIME ? longest : null,
            type == TrackingType.INTERVAL ? (int) Math.min(rounds, Integer.MAX_VALUE) : null,
            type == TrackingType.ENDURANCE ? pace((int) Math.min(paceSeconds, Integer.MAX_VALUE), BigDecimal.valueOf(paceTenths, 1)) : null,
            type == TrackingType.WEIGHT_DISTANCE ? BigDecimal.valueOf(loadTenths, 1) : null
        );
    }

    /** Geschätztes Maximum nach Epley in kg mit einer Nachkommastelle; {@code null} außerhalb 1 bis 12 Wiederholungen. */
    public static BigDecimal estimatedMax(BigDecimal weightKg, Integer reps) {
        if (weightKg == null || reps == null || reps < 1 || reps > MAX_REPS_ESTIMATE || weightKg.signum() <= 0) {
            return null;
        }
        if (reps == 1) {
            return weightKg.setScale(1, RoundingMode.HALF_UP);
        }
        long scaled = tenths(weightKg) * (30 + reps);
        return BigDecimal.valueOf(Math.floorDiv(2 * scaled + 30, 60), 1);
    }

    /** Tempo in ganzen Sekunden je Kilometer; {@code null} ohne Dauer oder Distanz. */
    public static Integer pace(Integer durationSeconds, BigDecimal distanceMeters) {
        if (durationSeconds == null || durationSeconds <= 0 || distanceMeters == null || distanceMeters.signum() <= 0) {
            return null;
        }
        long numerator = 10_000L * durationSeconds;
        long distance = tenths(distanceMeters);
        if (distance <= 0) {
            // Unter 0,05 m ist die Distanz in Zehnteln 0: kein Tempo statt Division durch null
            return null;
        }
        return (int) Math.floorDiv(2 * numerator + distance, 2 * distance);
    }

    // --- Bestleistungen ---

    /** Werte eines Satzes, die eine Bestleistung sein können (ohne Aufwärmsätze). */
    public static List<Candidate> candidates(TrackingType type, Set set) {
        List<Candidate> result = new ArrayList<>();
        if (set.warmup()) {
            return result;
        }
        switch (type) {
            case REPS_WEIGHT -> {
                if (set.weightKg() != null && set.weightKg().signum() > 0 && set.reps() != null && set.reps() > 0) {
                    result.add(new Candidate(RecordKind.HEAVIEST_WEIGHT, set.reps(), set.weightKg().setScale(1, RoundingMode.HALF_UP)));
                    BigDecimal estimate = estimatedMax(set.weightKg(), set.reps());
                    if (estimate != null) {
                        result.add(new Candidate(RecordKind.ESTIMATED_MAX, null, estimate));
                    }
                }
            }
            case REPS_BODYWEIGHT -> {
                if (set.reps() != null && set.reps() > 0) {
                    if (set.weightKg() != null && set.weightKg().signum() > 0) {
                        result.add(new Candidate(RecordKind.HEAVIEST_WEIGHT, set.reps(), set.weightKg().setScale(1, RoundingMode.HALF_UP)));
                    }
                    result.add(new Candidate(RecordKind.MOST_REPS, null, BigDecimal.valueOf(set.reps())));
                }
            }
            case REPS_ASSISTED -> {
                // Fortschritt heißt weniger Unterstützung (FA-TYPE-09), je Wiederholungszahl; ohne Gewicht keine
                if (set.reps() != null && set.reps() > 0) {
                    BigDecimal assist = set.weightKg() == null ? BigDecimal.ZERO : set.weightKg();
                    result.add(new Candidate(RecordKind.LEAST_ASSISTANCE, set.reps(), assist.setScale(1, RoundingMode.HALF_UP)));
                }
            }
            case HOLD_TIME -> {
                if (set.durationSeconds() != null && set.durationSeconds() > 0) {
                    result.add(new Candidate(RecordKind.LONGEST_HOLD, null, BigDecimal.valueOf(set.durationSeconds())));
                }
            }
            case INTERVAL -> {
                if (set.rounds() != null && set.rounds() > 0) {
                    result.add(new Candidate(RecordKind.MOST_ROUNDS, null, BigDecimal.valueOf(set.rounds())));
                }
            }
            case ENDURANCE, WEIGHT_DISTANCE -> {
                if (set.distanceMeters() != null && set.distanceMeters().signum() > 0) {
                    result.add(new Candidate(RecordKind.LONGEST_DISTANCE, null, set.distanceMeters().setScale(1, RoundingMode.HALF_UP)));
                }
                Integer pace = type == TrackingType.ENDURANCE ? pace(set.durationSeconds(), set.distanceMeters()) : null;
                if (pace != null) {
                    // Tempo je Distanz (#69): ein Sprint über 400 m schlägt nicht das Tempo eines 10-km-Laufs
                    int meters = (int) Math.floorDiv(tenths(set.distanceMeters()), 10);
                    result.add(new Candidate(RecordKind.FASTEST_PACE, meters, BigDecimal.valueOf(pace)));
                }
            }
            default -> {
                // Keine weiteren Arten
            }
        }
        return result;
    }

    /**
     * Bisher beste Werte aus früheren Sätzen einer Übung und Erfassungsart: je Art ein Wert; schwerstes Gewicht und
     * geringste Unterstützung je Wiederholungszahl, schnellstes Tempo je Distanz ({@link #qualified}).
     */
    public static final class Bests {

        private final Map<RecordKind, BigDecimal> values = new EnumMap<>(RecordKind.class);
        private final Map<RecordKind, Map<Integer, BigDecimal>> byQualifier = new EnumMap<>(RecordKind.class);

        public void add(Candidate candidate) {
            if (qualified(candidate.kind())) {
                Map<Integer, BigDecimal> entries = byQualifier.computeIfAbsent(candidate.kind(), kind -> new LinkedHashMap<>());
                entries.merge(qualifier(candidate), candidate.value(), (a, b) -> candidate.kind().better(b, a) ? b : a);
                return;
            }
            BigDecimal current = values.get(candidate.kind());
            if (current == null || candidate.kind().better(candidate.value(), current)) {
                values.put(candidate.kind(), candidate.value());
            }
        }

        /** Bester früherer Wert der Art mit mindestens {@code qualifier} Wiederholungen bzw. Metern. */
        BigDecimal atLeast(RecordKind kind, int qualifier) {
            BigDecimal best = null;
            for (Map.Entry<Integer, BigDecimal> entry : byQualifier.getOrDefault(kind, Map.of()).entrySet()) {
                if (entry.getKey() >= qualifier && (best == null || kind.better(entry.getValue(), best))) {
                    best = entry.getValue();
                }
            }
            return best;
        }

        BigDecimal get(RecordKind kind) {
            return values.get(kind);
        }
    }

    /** Arten mit Zusatz in {@code reps}: Wiederholungen beim Gewicht und bei der Unterstützung, Meter beim Tempo. */
    static boolean qualified(RecordKind kind) {
        return kind == RecordKind.HEAVIEST_WEIGHT || kind == RecordKind.LEAST_ASSISTANCE || kind == RecordKind.FASTEST_PACE;
    }

    private static int qualifier(Candidate candidate) {
        return candidate.reps() == null ? 0 : candidate.reps();
    }

    /** Schlüssel für frühere Bestwerte: Übung und Erfassungsart. */
    public static String bestsKey(String key, TrackingType type) {
        return key + "/" + type.wire();
    }

    /** Frühere Bestwerte aus früheren Einheiten (Übungen mit Sätzen). */
    public static Map<String, Bests> bests(List<Exercise> previous) {
        Map<String, Bests> result = new LinkedHashMap<>();
        for (Exercise exercise : previous) {
            Bests bests = result.computeIfAbsent(bestsKey(exercise.key(), exercise.trackingType()), key -> new Bests());
            for (Set set : exercise.sets()) {
                candidates(exercise.trackingType(), set).forEach(bests::add);
            }
        }
        return result;
    }

    /**
     * Neue Bestleistungen einer Einheit gegenüber früheren Bestwerten, in der Reihenfolge der Übungen und Arten.
     * Kommt eine Übung mehrfach vor, zählt sie als eine.
     */
    public static List<Record> records(List<Exercise> exercises, Map<String, Bests> previous) {
        Map<String, List<Exercise>> grouped = new LinkedHashMap<>();
        for (Exercise exercise : exercises) {
            grouped.computeIfAbsent(bestsKey(exercise.key(), exercise.trackingType()), key -> new ArrayList<>()).add(exercise);
        }
        List<Record> result = new ArrayList<>();
        for (Map.Entry<String, List<Exercise>> group : grouped.entrySet()) {
            Bests before = previous.get(group.getKey());
            if (before == null) {
                continue;
            }
            Exercise first = group.getValue().getFirst();
            Map<RecordKind, Record> best = new EnumMap<>(RecordKind.class);
            for (Exercise exercise : group.getValue()) {
                for (Set set : exercise.sets()) {
                    for (Candidate candidate : candidates(exercise.trackingType(), set)) {
                        if (!beats(candidate, before)) {
                            continue;
                        }
                        Record current = best.get(candidate.kind());
                        if (current == null || improves(candidate, current)) {
                            best.put(candidate.kind(), new Record(first.key(), set.id(), candidate.kind(), candidate.reps(), candidate.value()));
                        }
                    }
                }
            }
            result.addAll(best.values());
        }
        return result;
    }

    private static boolean beats(Candidate candidate, Bests before) {
        if (qualified(candidate.kind())) {
            BigDecimal value = before.atLeast(candidate.kind(), qualifier(candidate));
            return value != null && candidate.kind().better(candidate.value(), value);
        }
        BigDecimal value = before.get(candidate.kind());
        return value != null && candidate.kind().better(candidate.value(), value);
    }

    /**
     * Besser als die bisher gewählte Bestleistung der Einheit; bei Gewicht und Unterstützung bei Gleichstand mehr
     * Wiederholungen, beim Tempo die längere Distanz.
     */
    private static boolean improves(Candidate candidate, Record current) {
        if (candidate.kind().better(candidate.value(), current.value())) {
            return true;
        }
        return (
            qualified(candidate.kind()) &&
            candidate.value().compareTo(current.value()) == 0 &&
            Objects.requireNonNullElse(candidate.reps(), 0) > Objects.requireNonNullElse(current.reps(), 0)
        );
    }

    private static int reps(Set set) {
        return set.reps() == null ? 0 : set.reps();
    }

    /** Wert in ganzen Zehnteln, kaufmännisch gerundet. */
    static long tenths(BigDecimal value) {
        return value.setScale(1, RoundingMode.HALF_UP).unscaledValue().longValueExact();
    }
}
