package app.gymprint.workout.service;

import app.gymprint.workout.repository.WorkoutSessionRepository;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Abgeschlossene Einheiten für den Wochenplan (#106): nur Ende, Plan und Programmtag, ohne Übungen und Sätze. Das Modul
 * {@code program} fragt hier statt im Repository des Trainings.
 */
@Service
public class ProgramSessions {

    private final WorkoutSessionRepository sessions;

    ProgramSessions(WorkoutSessionRepository sessions) {
        this.sessions = sessions;
    }

    public record CompletedSession(UUID id, UUID planId, UUID programDayId, Instant endedAt) {}

    /** Anzahl abgeschlossener Einheiten je Gym (#107: meistgenutzter Standort eines Anbieters, FR-23). */
    @Transactional(readOnly = true)
    public java.util.Map<UUID, Long> sessionsPerGym(UUID ownerId) {
        java.util.Map<UUID, Long> result = new java.util.HashMap<>();
        for (Object[] row : sessions.countPerGym(ownerId)) {
            result.put((UUID) row[0], ((Number) row[1]).longValue());
        }
        return result;
    }

    /** Einheiten, die in {@code [from, to)} enden, nach Ende. */
    @Transactional(readOnly = true)
    public List<CompletedSession> endedBetween(UUID ownerId, Instant from, Instant to) {
        return sessions.findScheduleEndedBetween(ownerId, from, to).stream().map(row -> new CompletedSession((UUID) row[0], (UUID) row[1], (UUID) row[2], (Instant) row[3])).toList();
    }
}
