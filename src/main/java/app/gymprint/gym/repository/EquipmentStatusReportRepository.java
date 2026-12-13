package app.gymprint.gym.repository;

import app.gymprint.gym.domain.EquipmentEnums.EquipmentStatus;
import app.gymprint.gym.domain.EquipmentStatusReport;
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

/** Statusmeldungen zu Geräten (#83, #87). Offen = weder wirksam noch geschlossen. */
public interface EquipmentStatusReportRepository extends Repository<EquipmentStatusReport, UUID> {
    EquipmentStatusReport saveAndFlush(EquipmentStatusReport report);

    /** Offene Meldung einer Person zu einem Gerät (höchstens eine). */
    @Query(
        "select r from EquipmentStatusReport r where r.gymEquipmentId = :equipmentId and r.reportedBy = :reporter and r.closedAt is null and r.effectiveAt is null"
    )
    Optional<EquipmentStatusReport> findOpen(@Param("equipmentId") UUID equipmentId, @Param("reporter") UUID reporter);

    /** Offene (noch nicht wirksame) Meldungen eines Geräts, älteste zuerst. */
    @Query(
        "select r from EquipmentStatusReport r where r.gymEquipmentId = :equipmentId and r.closedAt is null and r.effectiveAt is null order by r.reportedAt, r.id"
    )
    List<EquipmentStatusReport> findPending(@Param("equipmentId") UUID equipmentId);

    /**
     * Geräte mit offenen Meldungen {@code status}, deren älteste vor {@code before} liegt (Lauf der Wartezeit; nur
     * „defekt“ läuft ab, ADR 0119).
     */
    @Query(
        "select distinct r.gymEquipmentId from EquipmentStatusReport r where r.closedAt is null and r.effectiveAt is null and r.disputed = false and r.reportedStatus = :status and r.reportedAt <= :before"
    )
    List<UUID> findEquipmentDue(@Param("status") EquipmentStatus status, @Param("before") Instant before);

    @Query("select count(r) from EquipmentStatusReport r where r.closedAt is null and r.effectiveAt is null")
    long countPending();

    /** Alle nicht geschlossenen Meldungen eines Geräts (offen und wirksam). */
    @Query("select r from EquipmentStatusReport r where r.gymEquipmentId = :equipmentId and r.closedAt is null order by r.reportedAt, r.id")
    List<EquipmentStatusReport> findAllOpen(@Param("equipmentId") UUID equipmentId);
}
