package app.gymprint.workout.service;

import app.gymprint.gym.service.EquipmentConfirmations;
import app.gymprint.gym.service.EquipmentConfirmations.UsedExercise;
import app.gymprint.settings.service.EquipmentSettingLinks;
import app.gymprint.workout.domain.ExerciseStatus;
import app.gymprint.workout.domain.SessionExercise;
import app.gymprint.workout.domain.SetType;
import app.gymprint.workout.domain.WorkoutSession;
import app.gymprint.workout.event.SessionCompleted;
import app.gymprint.workout.repository.WorkoutSessionRepository;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

/**
 * Stille Bestätigung der Geräte nach einem Training (#87, FR-20, ADR 0060): Beim Ereignis {@link SessionCompleted} (aus
 * der Outbox, in deren Transaktion) gibt das Training die erfolgreich protokollierten Übungen der Einheit an das Modul
 * {@code gym}. Erfolgreich heißt: nicht übersprungen und mindestens ein Satz, der kein Aufwärmsatz ist. Ohne Gym an der
 * Einheit geschieht nichts (FA-GYM-28). Importierte Einheiten erzeugen kein Ereignis und bestätigen nichts
 * (Entscheidung 26.11.2026: Import ohne Domänenereignisse; alte Trainings sagen nichts über heutige Geräte).
 */
@Component
class SessionEquipmentConfirmation {

    private final WorkoutSessionRepository sessions;
    private final EquipmentSettingLinks links;
    private final EquipmentConfirmations confirmations;

    SessionEquipmentConfirmation(WorkoutSessionRepository sessions, EquipmentSettingLinks links, EquipmentConfirmations confirmations) {
        this.sessions = sessions;
        this.links = links;
        this.confirmations = confirmations;
    }

    @EventListener
    @Transactional
    public void on(SessionCompleted event) {
        WorkoutSession session = sessions.findByIdAndOwnerId(event.sessionId(), event.ownerId()).orElse(null);
        if (session == null || session.getGymId() == null) {
            return;
        }
        List<UUID> logged = session.getExercises().stream().filter(SessionEquipmentConfirmation::successful).map(SessionExercise::getExerciseId).distinct().toList();
        if (logged.isEmpty()) {
            return;
        }
        Map<UUID, UUID> linked = links.linked(event.ownerId(), session.getGymId(), logged);
        List<UsedExercise> used = logged.stream().map(id -> new UsedExercise(id, linked.get(id))).toList();
        confirmations.confirmFromWorkout(event.ownerId(), session.getGymId(), session.getEndedAt(), used);
    }

    static boolean successful(SessionExercise exercise) {
        return exercise.getStatus() != ExerciseStatus.SKIPPED && exercise.getSets().stream().anyMatch(set -> set.getSetType() != SetType.WARMUP);
    }
}
