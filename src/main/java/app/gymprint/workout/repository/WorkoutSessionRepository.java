package app.gymprint.workout.repository;

import app.gymprint.repository.OwnedRepository;
import app.gymprint.workout.domain.WorkoutSession;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Collection;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

/** Abgeschlossene Einheiten einer Person (#64); nur eigentümergebundene Methoden (ADR 0018). */
public interface WorkoutSessionRepository extends OwnedRepository<WorkoutSession> {
    List<WorkoutSession> findAllByOwnerIdOrderByStartedAtAscIdAsc(UUID ownerId);

    /**
     * Mehrere Einheiten mit ihren Übungen in einer Abfrage, für eine Seite der Änderungsfolge (#257). Die Sätze lädt
     * {@link #fetchSetsOf} danach in einer zweiten Abfrage (zwei Listen auf einmal lassen sich nicht holen).
     */
    @Query(
        "select distinct s from WorkoutSession s left join fetch s.exercises e where s.ownerId = :ownerId and s.id in :ids order by s.id, e.position"
    )
    List<WorkoutSession> findAllWithExercises(@Param("ownerId") UUID ownerId, @Param("ids") Collection<UUID> ids);

    /**
     * Initialisiert die Sätze der Übungen dieser Einheiten im Persistenzkontext (#257); das Ergebnis selbst wird nicht
     * gebraucht. Nur zusammen mit {@link #findAllWithExercises} in derselben Transaktion.
     */
    @Query(
        "select distinct e from SessionExercise e left join fetch e.sets st where e.session.ownerId = :ownerId and e.session.id in :ids order by e.id, st.position"
    )
    List<app.gymprint.workout.domain.SessionExercise> fetchSetsOf(@Param("ownerId") UUID ownerId, @Param("ids") Collection<UUID> ids);

    /** IDs der Einheiten in zeitlicher Reihenfolge, ohne sie zu laden (Neuberechnung großer Verläufe, #94). */
    @Query("select s.id from WorkoutSession s where s.ownerId = :ownerId order by s.startedAt asc, s.id asc")
    List<UUID> findIdsByOwnerId(@Param("ownerId") UUID ownerId);

    /** Einheiten, die nicht vor {@code from} beginnen: ihre Bestleistungen hängen von früheren Sätzen ab. */
    List<WorkoutSession> findAllByOwnerIdAndStartedAtGreaterThanEqualOrderByStartedAtAscIdAsc(UUID ownerId, Instant from);

    /** Die letzten abgeschlossenen Einheiten, neueste zuerst (#99, Trainingsverlauf für den KI-Trainer). */
    List<WorkoutSession> findByOwnerIdAndEndedAtIsNotNullOrderByEndedAtDescIdDesc(UUID ownerId, org.springframework.data.domain.Pageable page);

    /** Einheiten, die in {@code [from, to)} enden: eine Woche der Statistik (#77). */
    List<WorkoutSession> findAllByOwnerIdAndEndedAtGreaterThanEqualAndEndedAtLessThanOrderByEndedAtAscIdAsc(UUID ownerId, Instant from, Instant to);

    /** Kennzahlen aller Einheiten ohne Übungen und Sätze, für das Dashboard (#76). */
    @Query(
        "select s.id as id, s.planName as planName, s.startedAt as startedAt, s.endedAt as endedAt, s.durationSeconds as durationSeconds,"
            + " s.setCount as setCount, s.volumeKg as volumeKg, s.workSeconds as workSeconds, s.distanceMeters as distanceMeters"
            + " from WorkoutSession s where s.ownerId = :ownerId"
    )
    List<SessionSummary> findSummaries(@Param("ownerId") UUID ownerId);

    /** Kennzahlen der Einheiten, die in {@code [from, to)} enden, für den Aktivitätskalender (#77). */
    @Query(
        "select s.id as id, s.planName as planName, s.startedAt as startedAt, s.endedAt as endedAt, s.durationSeconds as durationSeconds,"
            + " s.setCount as setCount, s.volumeKg as volumeKg, s.workSeconds as workSeconds, s.distanceMeters as distanceMeters"
            + " from WorkoutSession s where s.ownerId = :ownerId and s.endedAt >= :from and s.endedAt < :to order by s.endedAt, s.id"
    )
    List<SessionSummary> findSummariesEndedBetween(@Param("ownerId") UUID ownerId, @Param("from") Instant from, @Param("to") Instant to);

    /** Einheiten, die in {@code [from, to)} enden, als Zeilen aus ID, Plan, Programmtag und Ende (#106). */
    @Query(
        "select s.id, s.planId, s.programDayId, s.endedAt from WorkoutSession s where s.ownerId = :ownerId and s.endedAt >= :from and s.endedAt < :to order by s.endedAt, s.id"
    )
    List<Object[]> findScheduleEndedBetween(@Param("ownerId") UUID ownerId, @Param("from") Instant from, @Param("to") Instant to);

    /** Wie oft die Person in welchem Gym trainiert hat (#107, Standort des Anbieters, FR-23); Zeilen aus Gym und Anzahl. */
    @Query("select s.gymId, count(s) from WorkoutSession s where s.ownerId = :ownerId and s.endedAt is not null and s.gymId is not null group by s.gymId")
    List<Object[]> countPerGym(@Param("ownerId") UUID ownerId);

    /** Abgeschlossene Einheiten ab {@code from}, neueste zuerst (#107, Auswertung seit Versionsbeginn). */
    List<WorkoutSession> findByOwnerIdAndEndedAtGreaterThanEqualOrderByEndedAtDescIdDesc(UUID ownerId, Instant from, Pageable page);

    /** Letzter Beginn je Plan, für den vorgeschlagenen Plan (#92); Zeilen aus Plan-ID und Zeitpunkt. */
    @Query("select s.planId, max(s.startedAt) from WorkoutSession s where s.ownerId = :ownerId and s.planId is not null group by s.planId")
    List<Object[]> findLastStartPerPlan(@Param("ownerId") UUID ownerId);

    /** Kennzahlen einer Einheit (Projektion für {@link #findSummaries}). */
    interface SessionSummary {
        UUID getId();

        String getPlanName();

        Instant getStartedAt();

        Instant getEndedAt();

        int getDurationSeconds();

        int getSetCount();

        BigDecimal getVolumeKg();

        int getWorkSeconds();

        BigDecimal getDistanceMeters();
    }

    /** Einheit, zu der eine Übung der Einheit gehört. */
    @Query("select s from WorkoutSession s join s.exercises e where e.id = :exerciseId and s.ownerId = :ownerId")
    Optional<WorkoutSession> findByExercise(@Param("exerciseId") UUID exerciseId, @Param("ownerId") UUID ownerId);
}
