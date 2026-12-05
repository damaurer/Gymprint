package app.gymprint.workout.service;

import java.math.BigDecimal;
import java.time.DayOfWeek;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.temporal.TemporalAdjusters;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * Rechenregeln des Dashboards (#76, docs/02 §3.4, ADR 0049): Werte von heute und der Woche, Tage der Woche und
 * Wochen-Streak. Muss {@code dashboard.ts} im Client entsprechen; beide prüfen {@code docs/formate/dashboard-fixtures.json}.
 *
 * <ul>
 *   <li>Eine Einheit zählt am Kalendertag ihres Endes in der Zeitzone der Person (FR-03).
 *   <li>Die Woche beginnt am Wochenbeginn aus den Einstellungen (1 = Montag bis 7 = Sonntag, E-39).
 *   <li>Wochen-Streak (Klärung #23 Punkt 10): Eine Woche zählt, wenn mindestens {@code weeklyTarget} Einheiten in ihr
 *       enden (ohne Programm eine). Gezählt werden zusammenhängende Wochen bis zur Vorwoche; die laufende Woche zählt
 *       mit, sobald sie erfüllt ist, und unterbricht nichts, solange sie es noch nicht ist.
 *   <li>Volumen in ganzen Zehnteln (wie die Einheiten); Ausdauerwerte (Arbeitszeit, Strecke) getrennt (FR-25).
 * </ul>
 */
public final class DashboardRules {

    public static final int DEFAULT_WEEKLY_TARGET = 1;

    private DashboardRules() {}

    /** Kennzahlen einer abgeschlossenen Einheit, soweit das Dashboard sie braucht. */
    public record Session(Instant endedAt, int durationSeconds, int setCount, BigDecimal volumeKg, int workSeconds, BigDecimal distanceMeters) {}

    public record Totals(int sessionCount, int durationSeconds, int setCount, BigDecimal volumeKg, int workSeconds, BigDecimal distanceMeters) {
        static final Totals EMPTY = new Totals(0, 0, 0, BigDecimal.ZERO.setScale(1), 0, BigDecimal.ZERO.setScale(1));

        Totals plus(Session session) {
            return new Totals(
                sessionCount + 1,
                durationSeconds + session.durationSeconds(),
                setCount + session.setCount(),
                volumeKg.add(tenths(session.volumeKg())),
                workSeconds + session.workSeconds(),
                distanceMeters.add(tenths(session.distanceMeters()))
            );
        }
    }

    public record Week(LocalDate from, LocalDate to, Totals totals) {}

    public record Day(LocalDate date, int sessionCount, int durationSeconds, BigDecimal volumeKg) {}

    /**
     * @param weeks zusammenhängend erfüllte Wochen
     * @param currentWeekCounted die laufende Woche ist schon erfüllt und mitgezählt
     * @param weeklyTarget Einheiten je Woche, die eine Woche erfüllen
     */
    public record Streak(int weeks, boolean currentWeekCounted, int weeklyTarget) {}

    public record Summary(LocalDate today, Totals todayTotals, Week week, List<Day> days, Streak streak) {}

    public static Summary summarize(List<Session> sessions, Instant now, ZoneId zone, int weekStart, int weeklyTarget) {
        int target = Math.max(1, weeklyTarget);
        LocalDate today = now.atZone(zone).toLocalDate();
        LocalDate from = weekStart(today, weekStart);
        LocalDate to = from.plusDays(6);
        Totals todayTotals = Totals.EMPTY;
        Totals weekTotals = Totals.EMPTY;
        Map<LocalDate, Totals> perDay = new HashMap<>();
        Map<LocalDate, Integer> perWeek = new HashMap<>();
        for (Session session : sessions) {
            LocalDate day = session.endedAt().atZone(zone).toLocalDate();
            perWeek.merge(weekStart(day, weekStart), 1, Integer::sum);
            if (day.isBefore(from) || day.isAfter(to)) {
                continue;
            }
            weekTotals = weekTotals.plus(session);
            perDay.put(day, perDay.getOrDefault(day, Totals.EMPTY).plus(session));
            if (day.equals(today)) {
                todayTotals = todayTotals.plus(session);
            }
        }
        List<Day> days = new ArrayList<>(7);
        for (int i = 0; i < 7; i++) {
            LocalDate date = from.plusDays(i);
            Totals totals = perDay.getOrDefault(date, Totals.EMPTY);
            days.add(new Day(date, totals.sessionCount(), totals.durationSeconds(), totals.volumeKg()));
        }
        boolean current = perWeek.getOrDefault(from, 0) >= target;
        int weeks = current ? 1 : 0;
        for (LocalDate week = from.minusWeeks(1); perWeek.getOrDefault(week, 0) >= target; week = week.minusWeeks(1)) {
            weeks++;
        }
        return new Summary(today, todayTotals, new Week(from, to, weekTotals), days, new Streak(weeks, current, target));
    }

    /** Erster Tag der Woche, in der {@code day} liegt. */
    public static LocalDate weekStart(LocalDate day, int weekStart) {
        return day.with(TemporalAdjusters.previousOrSame(DayOfWeek.of(weekStart)));
    }

    private static BigDecimal tenths(BigDecimal value) {
        return value == null ? BigDecimal.ZERO.setScale(1) : value.setScale(1, java.math.RoundingMode.HALF_UP);
    }
}
