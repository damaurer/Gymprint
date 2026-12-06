package app.gymprint.workout.service;

import app.gymprint.account.service.UserProfileService;
import app.gymprint.plan.service.PlanReferences;
import app.gymprint.settings.service.UserSettingsService;
import app.gymprint.workout.repository.ActiveWorkoutRepository;
import app.gymprint.workout.repository.WorkoutSessionRepository;
import app.gymprint.workout.repository.WorkoutSessionRepository.SessionSummary;
import java.math.BigDecimal;
import java.time.Clock;
import java.time.DateTimeException;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.Comparator;
import java.util.List;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Dashboard in einem Aufruf (#76, docs/02 §3.4): Werte von heute und der Woche, Tage der Woche, Wochen-Streak, die drei
 * letzten Einheiten und der nächste fällige Trainingstag. Gerechnet nach {@link DashboardRules}, wie im Client; der Client
 * nutzt die Antwort, solange seine lokale Kopie noch nicht vollständig ist, und als Gegenprobe.
 */
@Service
public class DashboardService {

    public static final int RECENT = 3;

    private final WorkoutSessionRepository sessions;
    private final UserSettingsService settings;
    private final UserProfileService profiles;
    private final WeeklyPlanSource program;
    private final PlanReferences plans;
    private final ActiveWorkoutRepository activeWorkouts;
    private final Clock clock;

    public DashboardService(
        WorkoutSessionRepository sessions,
        UserSettingsService settings,
        UserProfileService profiles,
        @org.springframework.context.annotation.Lazy WeeklyPlanSource program,
        PlanReferences plans,
        ActiveWorkoutRepository activeWorkouts,
        Clock clock
    ) {
        this.sessions = sessions;
        this.settings = settings;
        this.profiles = profiles;
        this.program = program;
        this.plans = plans;
        this.activeWorkouts = activeWorkouts;
        this.clock = clock;
    }

    public record RecentSession(
        UUID id,
        String planName,
        Instant startedAt,
        Instant endedAt,
        int durationSeconds,
        int setCount,
        BigDecimal volumeKg,
        int workSeconds,
        BigDecimal distanceMeters
    ) {}

    /**
     * @param zone Zeitzone der Tagesgrenzen
     * @param nextDue nächster fälliger Trainingstag (#106); {@code null} ohne Programm
     * @param empty weder Einheit noch trainierbarer Plan noch laufendes Training: Leerzustand {@code DashboardLeer}
     *     (FA-DASH-08), den der Client so schon vor dem Ende der Erstbefüllung zeigen kann (#280)
     */
    public record DashboardDto(
        String zone,
        int weekStart,
        LocalDate today,
        DashboardRules.Totals todayTotals,
        DashboardRules.Week week,
        List<DashboardRules.Day> days,
        DashboardRules.Streak streak,
        List<RecentSession> recent,
        WeeklyPlanSource.DueDay nextDue,
        boolean empty
    ) {}

    /** @param zone Zeitzone des Geräts; ohne Angabe die aus dem Profil, sonst UTC */
    @Transactional(readOnly = true)
    public DashboardDto dashboard(UUID ownerId, ZoneId zone) {
        ZoneId effective = zone != null ? zone : profileZone(ownerId);
        int weekStart = settings.weekStart(ownerId);
        List<SessionSummary> all = sessions.findSummaries(ownerId);
        java.util.Optional<WeeklyPlanSource.DueDay> due = program.dueDay(ownerId, effective);
        DashboardRules.Summary summary = DashboardRules.summarize(
            all
                .stream()
                .map(s ->
                    new DashboardRules.Session(s.getEndedAt(), s.getDurationSeconds(), s.getSetCount(), s.getVolumeKg(), s.getWorkSeconds(), s.getDistanceMeters())
                )
                .toList(),
            clock.instant(),
            effective,
            weekStart,
            due.map(WeeklyPlanSource.DueDay::plannedCount).orElse(DashboardRules.DEFAULT_WEEKLY_TARGET)
        );
        List<RecentSession> recent = all
            .stream()
            .sorted(Comparator.comparing(SessionSummary::getStartedAt).thenComparing(s -> s.getId().toString()).reversed())
            .limit(RECENT)
            .map(s ->
                new RecentSession(
                    s.getId(),
                    s.getPlanName(),
                    s.getStartedAt(),
                    s.getEndedAt(),
                    s.getDurationSeconds(),
                    s.getSetCount(),
                    s.getVolumeKg(),
                    s.getWorkSeconds(),
                    s.getDistanceMeters()
                )
            )
            .toList();
        return new DashboardDto(
            effective.getId(),
            weekStart,
            summary.today(),
            summary.todayTotals(),
            summary.week(),
            summary.days(),
            summary.streak(),
            recent,
            due.orElse(null),
            all.isEmpty() && plans.trainable(ownerId).isEmpty() && activeWorkouts.findByOwnerId(ownerId).isEmpty()
        );
    }

    private ZoneId profileZone(UUID ownerId) {
        String id = profiles.get(ownerId).getTimeZone();
        if (id == null) {
            return ZoneOffset.UTC;
        }
        try {
            return ZoneId.of(id);
        } catch (DateTimeException e) {
            return ZoneOffset.UTC;
        }
    }
}
