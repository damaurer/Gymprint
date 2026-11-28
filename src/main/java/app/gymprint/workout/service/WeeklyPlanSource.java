package app.gymprint.workout.service;

import java.time.LocalDate;
import java.time.ZoneId;
import java.util.Optional;
import java.util.UUID;

/**
 * Wochenplan des aktiven Programms, wie das Training ihn braucht (#106). Liefert das Modul {@code program}; das Training
 * kennt es dadurch nicht (es hängt selbst vom Training ab). Ohne Programm gilt weiter: mindestens eine Einheit je Woche
 * ({@link DashboardRules#DEFAULT_WEEKLY_TARGET}), Schnellstart mit dem vorgeschlagenen Plan.
 */
public interface WeeklyPlanSource {
    /** Geplante Einheiten der Woche ab {@code weekStart} (Trainingstage der dann gültigen Version); leer ohne Programm. */
    Optional<Integer> plannedCount(UUID ownerId, LocalDate weekStart);

    /** Gehört der Programmtag der Person? Fremde und unbekannte IDs sehen gleich aus. */
    boolean ownsDay(UUID ownerId, UUID programDayId);

    /** Nächster fälliger Trainingstag (FR-27) in {@code zone}; leer ohne Programm. */
    Optional<DueDay> dueDay(UUID ownerId, ZoneId zone);

    /**
     * @param programDayId fälliger Tag, {@code null}, wenn die Woche schon vollständig ist
     * @param planId Plan des fälligen Tags
     * @param weekComplete alle Trainingstage der Woche sind erledigt
     */
    record DueDay(UUID programDayId, String label, UUID planId, String planName, LocalDate today, boolean weekComplete, int plannedCount) {}
}
