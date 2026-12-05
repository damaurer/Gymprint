package app.gymprint.admin.repository;

import app.gymprint.admin.domain.AdminAuditEvent;
import java.util.List;
import java.util.UUID;
import org.springframework.data.domain.Limit;
import org.springframework.data.repository.Repository;

/** Protokoll der Administration (#57); global, ohne Eigentümer, nur anhängen und lesen. */
public interface AdminAuditEventRepository extends Repository<AdminAuditEvent, UUID> {
    AdminAuditEvent save(AdminAuditEvent event);

    /** Neueste zuerst. */
    List<AdminAuditEvent> findAllByOrderByCreatedAtDesc(Limit limit);

    List<AdminAuditEvent> findAllByTargetIdOrderByCreatedAtDesc(UUID targetId, Limit limit);

    /** Änderungsprotokoll eines Bereichs, z. B. der KI-Konfiguration (#96). */
    List<AdminAuditEvent> findAllByTargetTypeInOrderByCreatedAtDesc(java.util.Collection<String> targetTypes, Limit limit);
}
