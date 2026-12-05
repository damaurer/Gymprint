package app.gymprint.workout.service;

import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.workout.domain.SessionTotals;
import app.gymprint.workout.domain.WorkoutSession;
import app.gymprint.workout.repository.WorkoutSessionRepository;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Einmalige Neuberechnung nach Änderungen ohne Domänenereignis (Entscheidung vom 26.11.2026, ADR 0040): Import und
 * Zusammenführen von Übungen melden nichts, damit Kontrahenten und Programm sie nicht als Training sehen. Damit
 * Bestleistungen und Wochenwerte (#77) trotzdem stimmen, rechnet dieser Dienst die
 * Einheiten der Person in zeitlicher Reihenfolge und ihre Bestwerte neu. Geänderte Einheiten bekommen eine neue
 * Version und eine Meldung an die Änderungsfolge; Ereignisse entstehen keine.
 */
@Service
public class WorkoutRecalculation {

    private final WorkoutSessionRepository sessions;
    private final SessionCalculator calculator;
    private final WorkoutSessionSyncHandler sessionHandler;
    private final PersonalRecordService personalRecords;
    private final WeeklyStatsService weeklyStats;

    WorkoutRecalculation(
        WorkoutSessionRepository sessions,
        SessionCalculator calculator,
        WorkoutSessionSyncHandler sessionHandler,
        PersonalRecordService personalRecords,
        WeeklyStatsService weeklyStats
    ) {
        this.weeklyStats = weeklyStats;
        this.sessions = sessions;
        this.calculator = calculator;
        this.sessionHandler = sessionHandler;
        this.personalRecords = personalRecords;
    }

    @Transactional
    public void recalculate(UUID ownerId) {
        for (WorkoutSession session : sessions.findAllByOwnerIdOrderByStartedAtAscIdAsc(ownerId)) {
            String records = session.getPersonalRecords();
            SessionTotals totals = session.getTotals();
            calculator.calculate(session);
            if (!records.equals(session.getPersonalRecords()) || !sameTotals(totals, session.getTotals())) {
                sessionHandler.persist(session, SyncChangeKind.UPDATED);
            }
        }
        personalRecords.rebuild(ownerId);
        weeklyStats.rebuild(ownerId);
    }

    private static boolean sameTotals(SessionTotals a, SessionTotals b) {
        return (
            a.durationSeconds() == b.durationSeconds() &&
            a.activeSeconds() == b.activeSeconds() &&
            a.pauseSeconds() == b.pauseSeconds() &&
            a.setCount() == b.setCount() &&
            a.volumeKg().compareTo(b.volumeKg()) == 0 &&
            a.workSeconds() == b.workSeconds() &&
            a.distanceMeters().compareTo(b.distanceMeters()) == 0 &&
            java.util.Objects.equals(a.planFulfillmentPercent(), b.planFulfillmentPercent()) &&
            a.personalRecordCount() == b.personalRecordCount()
        );
    }
}
