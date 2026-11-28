package app.gymprint.workout.service;

import app.gymprint.exercise.domain.TrackingType;
import app.gymprint.workout.domain.SessionTotals;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.TreeMap;

/**
 * Rechenregeln der Statistik (#77, docs/02 §3.7.15, ADR 0050).
 *
 * <p><b>Wochenwerte</b> (nur Server, {@link #week}): Eine Einheit zählt in der Woche, in der sie in der Zeitzone der
 * Person endet (wie das Dashboard, ADR 0049); die Woche beginnt am Wochenbeginn aus den Einstellungen. Die Trainingszeit
 * einer Einheit wird nach der aktiven Zeit ihrer Sätze auf Kraft, Intervall und Ausdauer verteilt (Pausen anteilig,
 * Rest zur Kraft). Sätze und Volumen je Muskelgruppe zählen bei der Hauptmuskelgruppe der Übung, ohne Aufwärmsätze.
 *
 * <p><b>Zeiträume und Kennzahlen</b> ({@link #range} bis {@link #muscles}): gleich im Client
 * ({@code core/statistics/statistics.ts}), beide gegen {@code docs/formate/statistik-fixtures.json}. Neue Regel zuerst
 * als Fall dort. Ändert sich eine Regel der Wochenwerte, steigt {@link #RULES_VERSION}; der Neuaufbau rechnet dann alle
 * Wochen neu.
 */
public final class StatisticsRules {

    /** Version der Regeln für die Wochenwerte; eine höhere Version baut gespeicherte Wochen neu auf. */
    public static final int RULES_VERSION = 1;

    /** Vernachlässigt ist eine Muskelgruppe mit weniger als einem Viertel der durchschnittlichen Sätze. */
    public static final int NEGLECTED_DIVISOR = 4;

    private StatisticsRules() {}

    /** Zeiträume (FA-STAT-01) in ganzen Wochen bis einschließlich der laufenden. */
    public enum Period {
        WEEKS_4("4w", 4),
        MONTHS_3("3m", 13),
        MONTHS_6("6m", 26),
        YEAR_1("1y", 52),
        ALL("all", 0);

        private final String wire;
        private final int weeks;

        Period(String wire, int weeks) {
            this.wire = wire;
            this.weeks = weeks;
        }

        public String wire() {
            return wire;
        }

        public static Optional<Period> parse(String value) {
            return Arrays.stream(values()).filter(period -> period.wire.equals(value)).findFirst();
        }
    }

    /** Art der Trainingszeit (FA-STAT-04). */
    enum TimeKind {
        STRENGTH,
        INTERVAL,
        ENDURANCE;

        static TimeKind of(TrackingType type) {
            return switch (type) {
                case INTERVAL -> INTERVAL;
                case ENDURANCE -> ENDURANCE;
                default -> STRENGTH;
            };
        }
    }

    /** Sätze ohne Aufwärmsätze und Volumen einer Hauptmuskelgruppe ({@code group} im Wire-Format). */
    public record MuscleGroupValues(String group, int sets, BigDecimal volumeKg) {}

    /**
     * Wochenwerte, wie sie gespeichert und in den Client gespiegelt werden.
     *
     * @param plannedCount geplante Einheiten aus dem Programm (#106), {@code null} ohne Programm
     * @param planFulfillmentSum Summe der Planerfüllungen (Prozent) der Einheiten mit geplanten Sätzen
     * @param planFulfillmentCount Anzahl dieser Einheiten
     */
    public record Week(
        LocalDate weekStart,
        int sessionCount,
        Integer plannedCount,
        int durationSeconds,
        int strengthSeconds,
        int intervalSeconds,
        int enduranceSeconds,
        int activeSeconds,
        int setCount,
        BigDecimal volumeKg,
        BigDecimal distanceMeters,
        int personalRecordCount,
        int planFulfillmentSum,
        int planFulfillmentCount,
        List<MuscleGroupValues> muscleGroups
    ) {
        public Week {
            muscleGroups = List.copyOf(muscleGroups);
        }

        /** Dieselbe Woche mit den geplanten Einheiten aus dem Programm (#106). */
        public Week withPlannedCount(Integer planned) {
            return new Week(
                weekStart,
                sessionCount,
                planned,
                durationSeconds,
                strengthSeconds,
                intervalSeconds,
                enduranceSeconds,
                activeSeconds,
                setCount,
                volumeKg,
                distanceMeters,
                personalRecordCount,
                planFulfillmentSum,
                planFulfillmentCount,
                muscleGroups
            );
        }
    }

    // --- Wochenwerte aus Einheiten (Server) ---

    /** Eine abgeschlossene Einheit mit ihren Kennzahlen (ADR 0040) und Übungen für die Rechnung. */
    public record SessionInput(Instant endedAt, SessionTotals totals, List<WorkoutMetrics.Exercise> exercises) {}

    /** Erster Tag der Woche, in der die Einheit in {@code zone} endet. */
    public static LocalDate weekOf(Instant endedAt, ZoneId zone, int weekStartDay) {
        return DashboardRules.weekStart(endedAt.atZone(zone).toLocalDate(), weekStartDay);
    }

    /**
     * Wochenwerte aus den Einheiten der Woche.
     *
     * @param mainGroups Hauptmuskelgruppe je Übungs-ID (Wire-Format); Übungen ohne Eintrag zählen bei keiner Gruppe
     */
    public static Week week(LocalDate weekStart, List<SessionInput> sessions, Map<String, String> mainGroups) {
        int count = 0;
        long duration = 0;
        long strength = 0;
        long interval = 0;
        long endurance = 0;
        long active = 0;
        long sets = 0;
        long volumeTenths = 0;
        long distanceTenths = 0;
        int records = 0;
        int fulfillmentSum = 0;
        int fulfillmentCount = 0;
        Map<String, long[]> groups = new TreeMap<>();
        for (SessionInput session : sessions) {
            SessionTotals totals = session.totals();
            count++;
            duration += totals.durationSeconds();
            active += totals.activeSeconds();
            sets += totals.setCount();
            volumeTenths += WorkoutMetrics.tenths(totals.volumeKg());
            distanceTenths += WorkoutMetrics.tenths(totals.distanceMeters());
            records += totals.personalRecordCount();
            if (totals.planFulfillmentPercent() != null) {
                fulfillmentSum += totals.planFulfillmentPercent();
                fulfillmentCount++;
            }
            int[] split = split(totals.durationSeconds(), session.exercises());
            strength += split[0];
            interval += split[1];
            endurance += split[2];
            for (WorkoutMetrics.Exercise exercise : session.exercises()) {
                String group = mainGroups.get(exercise.key());
                if (group == null) {
                    continue;
                }
                long[] values = groups.computeIfAbsent(group, key -> new long[2]);
                WorkoutMetrics.Set before = null;
                for (WorkoutMetrics.Set set : exercise.sets()) {
                    boolean second = WorkoutMetrics.secondSide(before, set);
                    before = set;
                    if (set.warmup()) {
                        continue;
                    }
                    if (!second) {
                        values[0]++;
                    }
                    if (exercise.trackingType() == TrackingType.REPS_WEIGHT && set.weightKg() != null && set.reps() != null) {
                        values[1] += WorkoutMetrics.tenths(set.weightKg()) * set.reps();
                    }
                }
            }
        }
        List<MuscleGroupValues> muscleGroups = new ArrayList<>();
        groups.forEach((group, values) -> {
            if (values[0] > 0 || values[1] > 0) {
                muscleGroups.add(new MuscleGroupValues(group, (int) values[0], BigDecimal.valueOf(values[1], 1)));
            }
        });
        return new Week(
            weekStart,
            count,
            null,
            clamp(duration),
            clamp(strength),
            clamp(interval),
            clamp(endurance),
            clamp(active),
            clamp(sets),
            BigDecimal.valueOf(volumeTenths, 1),
            BigDecimal.valueOf(distanceTenths, 1),
            records,
            fulfillmentSum,
            fulfillmentCount,
            muscleGroups
        );
    }

    /**
     * Verteilt die Dauer einer Einheit nach der aktiven Zeit ihrer Sätze auf Kraft, Intervall und Ausdauer (abgerundet;
     * der Rest geht zur Kraft). Ohne Sätze zählt alles als Kraft.
     */
    static int[] split(int durationSeconds, List<WorkoutMetrics.Exercise> exercises) {
        long[] active = new long[3];
        for (WorkoutMetrics.Exercise exercise : exercises) {
            TimeKind kind = TimeKind.of(exercise.trackingType());
            for (WorkoutMetrics.Set set : exercise.sets()) {
                active[kind.ordinal()] += WorkoutMetrics.activeSeconds(exercise.trackingType(), set);
            }
        }
        long all = active[0] + active[1] + active[2];
        if (all == 0) {
            return new int[] { durationSeconds, 0, 0 };
        }
        int interval = (int) (durationSeconds * active[1] / all);
        int endurance = (int) (durationSeconds * active[2] / all);
        return new int[] { durationSeconds - interval - endurance, interval, endurance };
    }

    private static int clamp(long value) {
        return (int) Math.min(Integer.MAX_VALUE, value);
    }

    // --- Zeiträume und Kennzahlen (Server und Client) ---

    /** Zeitraum aus ganzen Wochen: {@code from} ist der erste Tag der ersten Woche, {@code to} der letzte der letzten. */
    public record Range(LocalDate from, LocalDate to, int weeks) {}

    /**
     * Zeitraum bis einschließlich der laufenden Woche. „Gesamt“ beginnt mit der ersten Woche mit Daten.
     *
     * @param firstWeek erste gespeicherte Woche, {@code null} ohne Daten
     */
    public static Range range(Period period, LocalDate today, int weekStartDay, LocalDate firstWeek) {
        LocalDate current = DashboardRules.weekStart(today, weekStartDay);
        LocalDate from;
        if (period == Period.ALL) {
            from = firstWeek == null || firstWeek.isAfter(current) ? current : firstWeek;
        } else {
            from = current.minusWeeks(period.weeks - 1L);
        }
        return new Range(from, current.plusDays(6), (int) ChronoUnit.WEEKS.between(from, current) + 1);
    }

    /** Gleich langer Zeitraum direkt davor; {@code null} für „gesamt“. */
    public static Range previous(Period period, Range range) {
        if (period == Period.ALL) {
            return null;
        }
        return new Range(range.from().minusWeeks(range.weeks()), range.from().minusDays(1), range.weeks());
    }

    /**
     * Eine Woche der Reihen (FA-STAT-03 bis FA-STAT-05, FA-STAT-09), auch ohne Einheiten.
     *
     * @param target geplante Einheiten (aus dem Programm, sonst {@code defaultTarget})
     * @param fulfilled mindestens {@code target} Einheiten (Wochen-Streak, Klärung #23 Punkt 10)
     * @param planFulfillmentPercent Durchschnitt der Planerfüllung, {@code null} ohne geplante Sätze
     * @param planFulfillmentSum Summe der Planerfüllungen der Einheiten mit geplanten Sätzen (für exakte Durchschnitte)
     * @param planFulfillmentCount Anzahl dieser Einheiten
     */
    public record SeriesWeek(
        LocalDate weekStart,
        int sessionCount,
        int target,
        boolean fulfilled,
        int durationSeconds,
        int strengthSeconds,
        int intervalSeconds,
        int enduranceSeconds,
        int activeSeconds,
        int setCount,
        BigDecimal volumeKg,
        BigDecimal distanceMeters,
        int personalRecordCount,
        Integer planFulfillmentPercent,
        int planFulfillmentSum,
        int planFulfillmentCount,
        List<MuscleGroupValues> muscleGroups
    ) {}

    /** Alle Wochen des Zeitraums der Reihe nach; Wochen ohne gespeicherte Werte mit Nullen. */
    public static List<SeriesWeek> series(List<Week> weeks, Range range, int defaultTarget) {
        Map<LocalDate, Week> byStart = new HashMap<>();
        weeks.forEach(week -> byStart.put(week.weekStart(), week));
        List<SeriesWeek> result = new ArrayList<>(range.weeks());
        for (int i = 0; i < range.weeks(); i++) {
            LocalDate start = range.from().plusWeeks(i);
            Week week = byStart.get(start);
            int target = target(week, defaultTarget);
            if (week == null) {
                BigDecimal zero = BigDecimal.ZERO.setScale(1);
                result.add(new SeriesWeek(start, 0, target, false, 0, 0, 0, 0, 0, 0, zero, zero, 0, null, 0, 0, List.of()));
                continue;
            }
            result.add(
                new SeriesWeek(
                    start,
                    week.sessionCount(),
                    target,
                    week.sessionCount() >= target,
                    week.durationSeconds(),
                    week.strengthSeconds(),
                    week.intervalSeconds(),
                    week.enduranceSeconds(),
                    week.activeSeconds(),
                    week.setCount(),
                    week.volumeKg().setScale(1, RoundingMode.HALF_UP),
                    week.distanceMeters().setScale(1, RoundingMode.HALF_UP),
                    week.personalRecordCount(),
                    week.planFulfillmentCount() == 0 ? null : roundHalfUp(week.planFulfillmentSum(), week.planFulfillmentCount()),
                    week.planFulfillmentSum(),
                    week.planFulfillmentCount(),
                    week.muscleGroups()
                )
            );
        }
        return result;
    }

    private static int target(Week week, int defaultTarget) {
        Integer planned = week == null ? null : week.plannedCount();
        return Math.max(1, planned != null ? planned : defaultTarget);
    }

    /**
     * Kennzahlen eines Zeitraums (FA-STAT-02).
     *
     * @param planFulfillmentPercent Durchschnitt der Planerfüllung aller Einheiten mit geplanten Sätzen im Zeitraum
     * @param adherencePercent Trainingstreue: erreichte gegen geplante Einheiten, je Woche höchstens das Ziel, ab der
     *     ersten Woche mit Daten; die laufende Woche zählt nur mit dem, was schon erreicht ist (nie als verfehlt)
     * @param longestStreakWeeks längste Folge erfüllter Wochen im Zeitraum (die laufende Woche unterbricht nicht)
     */
    public record Kpis(
        int sessionCount,
        int durationSeconds,
        Integer averageDurationSeconds,
        int activeSeconds,
        int setCount,
        BigDecimal volumeKg,
        BigDecimal distanceMeters,
        int personalRecordCount,
        Integer planFulfillmentPercent,
        Integer adherencePercent,
        int longestStreakWeeks
    ) {}

    /** @param firstWeek erste Woche mit Daten überhaupt; davor ist nichts geplant ({@code null} ohne Daten) */
    public static Kpis kpis(List<SeriesWeek> weeks, LocalDate currentWeek, LocalDate firstWeek) {
        long sessions = 0;
        long duration = 0;
        long active = 0;
        long sets = 0;
        long volumeTenths = 0;
        long distanceTenths = 0;
        long records = 0;
        long fulfillmentSum = 0;
        long fulfillmentCount = 0;
        long achieved = 0;
        long planned = 0;
        int run = 0;
        int longest = 0;
        for (SeriesWeek week : weeks) {
            sessions += week.sessionCount();
            duration += week.durationSeconds();
            active += week.activeSeconds();
            sets += week.setCount();
            volumeTenths += WorkoutMetrics.tenths(week.volumeKg());
            distanceTenths += WorkoutMetrics.tenths(week.distanceMeters());
            records += week.personalRecordCount();
            // Durchschnitt über die Einheiten, nicht über die Wochendurchschnitte
            fulfillmentSum += week.planFulfillmentSum();
            fulfillmentCount += week.planFulfillmentCount();
            int reached = Math.min(week.sessionCount(), week.target());
            boolean current = week.weekStart().equals(currentWeek);
            if (firstWeek != null && !week.weekStart().isBefore(firstWeek)) {
                achieved += reached;
                planned += current ? reached : week.target();
            }
            if (week.fulfilled()) {
                run++;
                longest = Math.max(longest, run);
            } else if (!current) {
                run = 0;
            }
        }
        return new Kpis(
            clamp(sessions),
            clamp(duration),
            sessions == 0 ? null : roundHalfUp(duration, sessions),
            clamp(active),
            clamp(sets),
            BigDecimal.valueOf(volumeTenths, 1),
            BigDecimal.valueOf(distanceTenths, 1),
            clamp(records),
            fulfillmentCount == 0 ? null : roundHalfUp(fulfillmentSum, fulfillmentCount),
            planned == 0 ? null : roundHalfUp(achieved * 100, planned),
            longest
        );
    }

    /**
     * Veränderung zum Vorzeitraum in Prozent (kaufmännisch gerundet, {@code null} ohne Vorwert oder bei Vorwert 0);
     * Planerfüllung und Trainingstreue als Differenz in Prozentpunkten.
     */
    public record Change(
        Integer sessionCount,
        Integer durationSeconds,
        Integer averageDurationSeconds,
        Integer activeSeconds,
        Integer setCount,
        Integer volumeKg,
        Integer distanceMeters,
        Integer personalRecordCount,
        Integer planFulfillmentPoints,
        Integer adherencePoints,
        Integer longestStreakWeeks
    ) {}

    public static Change change(Kpis current, Kpis previous) {
        return new Change(
            percent(current.sessionCount(), previous.sessionCount()),
            percent(current.durationSeconds(), previous.durationSeconds()),
            current.averageDurationSeconds() == null || previous.averageDurationSeconds() == null
                ? null
                : percent(current.averageDurationSeconds(), previous.averageDurationSeconds()),
            percent(current.activeSeconds(), previous.activeSeconds()),
            percent(current.setCount(), previous.setCount()),
            percent(WorkoutMetrics.tenths(current.volumeKg()), WorkoutMetrics.tenths(previous.volumeKg())),
            percent(WorkoutMetrics.tenths(current.distanceMeters()), WorkoutMetrics.tenths(previous.distanceMeters())),
            percent(current.personalRecordCount(), previous.personalRecordCount()),
            points(current.planFulfillmentPercent(), previous.planFulfillmentPercent()),
            points(current.adherencePercent(), previous.adherencePercent()),
            percent(current.longestStreakWeeks(), previous.longestStreakWeeks())
        );
    }

    private static Integer percent(long current, long previous) {
        return previous == 0 ? null : roundHalfUp((current - previous) * 100, previous);
    }

    private static Integer points(Integer current, Integer previous) {
        return current == null || previous == null ? null : current - previous;
    }

    /**
     * Sätze je Hauptmuskelgruppe im Zeitraum (FA-STAT-06), absteigend nach Sätzen, dann Volumen, dann Name. Dabei sind
     * auch Gruppen, die nur im Vorzeitraum trainiert wurden (mit 0 Sätzen). Vernachlässigt ist eine Gruppe mit weniger
     * als einem Viertel des Durchschnitts dieser Gruppen.
     */
    public record MuscleShare(String group, int sets, BigDecimal volumeKg, boolean neglected) {}

    public static List<MuscleShare> muscles(List<SeriesWeek> current, List<SeriesWeek> previous) {
        Map<String, long[]> now = sum(current);
        Set<String> basis = new LinkedHashSet<>(now.keySet());
        if (previous != null) {
            sum(previous).forEach((group, values) -> {
                if (values[0] > 0) {
                    basis.add(group);
                }
            });
        }
        long total = now.values().stream().mapToLong(values -> values[0]).sum();
        List<MuscleShare> result = new ArrayList<>();
        for (String group : basis) {
            long[] values = now.getOrDefault(group, new long[2]);
            boolean neglected = total > 0 && values[0] * NEGLECTED_DIVISOR * basis.size() < total;
            result.add(new MuscleShare(group, clamp(values[0]), BigDecimal.valueOf(values[1], 1), neglected));
        }
        result.sort(
            Comparator.comparingInt(MuscleShare::sets)
                .reversed()
                .thenComparing(MuscleShare::volumeKg, Comparator.reverseOrder())
                .thenComparing(MuscleShare::group)
        );
        return result;
    }

    private static Map<String, long[]> sum(List<SeriesWeek> weeks) {
        Map<String, long[]> result = new TreeMap<>();
        for (SeriesWeek week : weeks) {
            for (MuscleGroupValues values : week.muscleGroups()) {
                long[] sums = result.computeIfAbsent(values.group(), key -> new long[2]);
                sums[0] += values.sets();
                sums[1] += WorkoutMetrics.tenths(values.volumeKg());
            }
        }
        return result;
    }

    /**
     * Wochen-Streak über alle Wochen (Regel wie {@link DashboardRules}, Klärung #23 Punkt 10), mit dem Ziel je Woche:
     * zusammenhängend erfüllte Wochen bis zur Vorwoche, die laufende zählt mit, sobald sie erfüllt ist.
     */
    public record Streak(int weeks, boolean currentWeekCounted) {}

    public static Streak streak(List<Week> weeks, LocalDate currentWeek, int defaultTarget) {
        Map<LocalDate, Week> byStart = new HashMap<>();
        weeks.forEach(week -> byStart.put(week.weekStart(), week));
        boolean current = fulfilled(byStart.get(currentWeek), defaultTarget);
        int count = current ? 1 : 0;
        for (LocalDate week = currentWeek.minusWeeks(1); fulfilled(byStart.get(week), defaultTarget); week = week.minusWeeks(1)) {
            count++;
        }
        return new Streak(count, current);
    }

    private static boolean fulfilled(Week week, int defaultTarget) {
        return week != null && week.sessionCount() >= target(week, defaultTarget);
    }

    /** Ganzzahlig, kaufmännisch gerundet (auch negativ: -2,5 wird -3), wie {@code roundHalfUp} im Client. */
    static int roundHalfUp(long numerator, long denominator) {
        long sign = Long.signum(numerator) * Long.signum(denominator);
        long a = Math.abs(numerator);
        long b = Math.abs(denominator);
        return (int) (sign * ((2 * a + b) / (2 * b)));
    }
}
