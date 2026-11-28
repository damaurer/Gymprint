package app.gymprint.program.service;

import java.time.DayOfWeek;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.temporal.TemporalAdjusters;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * Wochenplan und nächster fälliger Trainingstag (#106, FR-27, FA-DAY-01 bis -04, docs/02 §3.7.15). Muss
 * {@code core/program/schedule.ts} im Client entsprechen; beide prüfen {@code docs/formate/faelliger-tag-fixtures.json}.
 *
 * <ul>
 *   <li>Tage und Wochen gelten in der Zeitzone der Person; eine Einheit zählt am Tag ihres Endes.
 *   <li>Die Woche beginnt am Wochenbeginn aus den Einstellungen (1 = Montag bis 7 = Sonntag).
 *   <li><b>Fällig</b> ist der erste Trainingstag in der Reihenfolge des Programms, der in dieser Woche noch nicht
 *       erledigt ist bzw. seit dem letzten Abschluss seines Vorgängers nicht mehr. Ausgelassene Tage zählen nicht mit.
 *       Tage der Vorwoche werden nicht nachgeholt (jede Woche beginnt von vorn), außer die Person wählt sie selbst.
 *   <li>Ein Training an einem anderen als dem geplanten Tag zählt als erledigt (FA-DAY-04); der geplante Tag erscheint
 *       dann als verschoben. Die Woche ist erfüllt, wenn mindestens so viele Einheiten enden, wie das Programm Tage hat.
 * </ul>
 */
public final class ScheduleRules {

    private ScheduleRules() {}

    /** Zustand eines Eintrags in der Wochenleiste (FA-DAY-06). */
    public enum State {
        PLANNED,
        DONE,
        MOVED,
        SKIPPED,
        UNPLANNED;

        public String wire() {
            return name().toLowerCase(java.util.Locale.ROOT);
        }
    }

    /** Art einer Änderung nur für eine Woche ({@code ScheduleOverride}). */
    public enum OverrideKind {
        MOVED,
        SWAPPED,
        SKIPPED;

        public String wire() {
            return name().toLowerCase(java.util.Locale.ROOT);
        }

        public static OverrideKind parse(String value) {
            for (OverrideKind kind : values()) {
                if (kind.wire().equals(value)) {
                    return kind;
                }
            }
            throw new IllegalArgumentException(value);
        }
    }

    /** Trainingstag in der Reihenfolge des Programms; {@code weekday} 1 bis 7 oder {@code null} (ohne festen Tag). */
    public record Day(String id, Integer weekday) {}

    /** Änderung nur für die Woche ab {@code weekStart}: verschoben bzw. getauscht auf {@code newDate} oder ausgelassen. */
    public record Override(String programDayId, LocalDate weekStart, OverrideKind kind, LocalDate newDate) {}

    /** Abgeschlossene Einheit; {@code programDayId} leer oder unbekannt = außerhalb des Plans. */
    public record Session(Instant endedAt, String programDayId) {}

    /** Eintrag eines Tages: Trainingstag (leer bei einer Einheit außerhalb des Plans) und Zustand. */
    public record Entry(String dayId, State state) {}

    public record Cell(LocalDate date, List<Entry> entries) {}

    /**
     * @param dueDayId nächster fälliger Trainingstag; {@code null}, wenn die Woche schon vollständig ist
     * @param weekComplete alle nicht ausgelassenen Trainingstage sind in dieser Woche in Reihenfolge erledigt
     * @param plannedCount geplante Einheiten der Woche (Zahl der Trainingstage)
     * @param fulfilled mindestens {@code plannedCount} Einheiten (FA-DAY-04, Wochen-Streak)
     * @param plannedDates geplanter Tag je Trainingstag nach Verschiebungen; ohne Eintrag ohne Tag oder ausgelassen
     */
    public record Week(
        LocalDate today,
        LocalDate weekStart,
        String dueDayId,
        boolean weekComplete,
        int plannedCount,
        int sessionCount,
        boolean fulfilled,
        List<Cell> days,
        Map<String, LocalDate> plannedDates
    ) {}

    /** Woche, in der {@code now} liegt. */
    public static Week current(List<Day> days, List<Override> overrides, List<Session> sessions, Instant now, ZoneId zone, int weekStart) {
        LocalDate today = now.atZone(zone).toLocalDate();
        return week(days, overrides, sessions, today, weekStart(today, weekStart), zone, weekStart);
    }

    /** Woche ab {@code from} (erster Tag der Woche) aus Sicht von {@code today}. */
    public static Week week(List<Day> days, List<Override> overrides, List<Session> sessions, LocalDate today, LocalDate from, ZoneId zone, int weekStart) {
        LocalDate to = from.plusDays(6);
        Map<String, Integer> order = new HashMap<>();
        for (int i = 0; i < days.size(); i++) {
            order.put(days.get(i).id(), i);
        }
        Map<String, Override> weekOverrides = new HashMap<>();
        for (Override override : overrides) {
            if (override.weekStart().equals(from) && order.containsKey(override.programDayId())) {
                weekOverrides.put(override.programDayId(), override);
            }
        }
        List<Session> inWeek = new ArrayList<>();
        for (Session session : sessions) {
            LocalDate date = session.endedAt().atZone(zone).toLocalDate();
            if (!date.isBefore(from) && !date.isAfter(to)) {
                inWeek.add(session);
            }
        }
        inWeek.sort(Comparator.comparing(Session::endedAt));

        Map<LocalDate, List<Entry>> cells = new LinkedHashMap<>();
        for (int i = 0; i < 7; i++) {
            cells.put(from.plusDays(i), new ArrayList<>());
        }
        Map<String, List<LocalDate>> done = new HashMap<>();
        Map<String, Instant> lastDone = new HashMap<>();
        List<LocalDate> unplanned = new ArrayList<>();
        for (Session session : inWeek) {
            LocalDate date = session.endedAt().atZone(zone).toLocalDate();
            if (session.programDayId() != null && order.containsKey(session.programDayId())) {
                done.computeIfAbsent(session.programDayId(), key -> new ArrayList<>()).add(date);
                lastDone.put(session.programDayId(), session.endedAt());
            } else {
                unplanned.add(date);
            }
        }

        Map<String, LocalDate> plannedDates = new LinkedHashMap<>();
        Set<String> skipped = new HashSet<>();
        for (Day day : days) {
            LocalDate original = day.weekday() == null ? null : from.plusDays(Math.floorMod(day.weekday() - weekStart, 7));
            Override override = weekOverrides.get(day.id());
            LocalDate effective = original;
            boolean isSkipped = false;
            if (override != null) {
                if (override.kind() == OverrideKind.SKIPPED) {
                    isSkipped = true;
                    effective = null;
                } else if (override.newDate() != null && !override.newDate().isBefore(from) && !override.newDate().isAfter(to)) {
                    effective = override.newDate();
                }
            }
            if (isSkipped) {
                skipped.add(day.id());
            } else if (effective != null) {
                plannedDates.put(day.id(), effective);
            }
            List<LocalDate> completions = done.getOrDefault(day.id(), List.of());
            if (!completions.isEmpty()) {
                for (LocalDate date : completions) {
                    cells.get(date).add(new Entry(day.id(), State.DONE));
                }
                // Erledigt an einem anderen Tag: Der geplante Tag erscheint ohne eigene Aktion als verschoben
                if (original != null && !completions.contains(original)) {
                    cells.get(original).add(new Entry(day.id(), State.MOVED));
                }
                continue;
            }
            if (isSkipped) {
                if (original != null) {
                    cells.get(original).add(new Entry(day.id(), State.SKIPPED));
                }
                continue;
            }
            if (original != null && effective != null && !original.equals(effective)) {
                cells.get(original).add(new Entry(day.id(), State.MOVED));
            }
            if (effective != null) {
                cells.get(effective).add(new Entry(day.id(), State.PLANNED));
            }
        }
        for (LocalDate date : unplanned) {
            cells.get(date).add(new Entry(null, State.UNPLANNED));
        }

        // FR-27: der erste Tag in Reihenfolge, der seit dem letzten Abschluss seines Vorgängers offen ist
        String due = null;
        Instant previous = null;
        boolean first = true;
        for (Day day : days) {
            if (skipped.contains(day.id())) {
                continue;
            }
            Instant own = lastDone.get(day.id());
            boolean open = first ? own == null : own == null || (previous != null && own.isBefore(previous));
            if (open) {
                due = day.id();
                break;
            }
            previous = own;
            first = false;
        }
        boolean complete = due == null && !days.isEmpty();
        int planned = days.size();
        List<Cell> result = new ArrayList<>(7);
        cells.forEach((date, entries) -> result.add(new Cell(date, List.copyOf(entries))));
        return new Week(today, from, due, complete, planned, inWeek.size(), inWeek.size() >= planned && planned > 0, result, plannedDates);
    }

    /** Erster Tag der Woche, in der {@code day} liegt. */
    public static LocalDate weekStart(LocalDate day, int weekStart) {
        return day.with(TemporalAdjusters.previousOrSame(DayOfWeek.of(weekStart)));
    }
}
