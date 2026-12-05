package app.gymprint.gym.repository;

import app.gymprint.gym.domain.EquipmentStatusReport;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

/** Statusmeldungen zu Geräten (#83); Wirksamkeit für alle folgt in #87. */
public interface EquipmentStatusReportRepository extends Repository<EquipmentStatusReport, UUID> {
    EquipmentStatusReport saveAndFlush(EquipmentStatusReport report);

    /** Offene Meldung einer Person zu einem Gerät (höchstens eine). */
    @Query(
        "select r from EquipmentStatusReport r where r.gymEquipmentId = :equipmentId and r.reportedBy = :reporter and r.closedAt is null and r.effectiveAt is null"
    )
    Optional<EquipmentStatusReport> findOpen(@Param("equipmentId") UUID equipmentId, @Param("reporter") UUID reporter);

    /** Alle offenen Meldungen eines Geräts. */
    @Query("select r from EquipmentStatusReport r where r.gymEquipmentId = :equipmentId and r.closedAt is null order by r.reportedAt, r.id")
    List<EquipmentStatusReport> findAllOpen(@Param("equipmentId") UUID equipmentId);
}
