package app.gymprint.admin.service;

import app.gymprint.admin.domain.AdminAuditEvent;
import app.gymprint.admin.repository.AdminAuditEventRepository;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.springframework.data.domain.Limit;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

/**
 * Protokoll aller Aktionen der Administration (#57, FA-ADM-01, ADR 0032). Fachmodule rufen {@link #record} in der
 * Transaktion ihrer Aktion auf: Scheitert die Aktion, gibt es auch keinen Eintrag. {@code detail} nur mit Verweisen und
 * Zählungen, nie mit Inhalten oder personenbezogenen Trainingsdaten (TNFA-05).
 */
@Service
public class AdminAuditService {

    /** Höchstens so viele Einträge je Abfrage. */
    public static final int MAX_LIST = 200;

    private final AdminAuditEventRepository events;

    public AdminAuditService(AdminAuditEventRepository events) {
        this.events = events;
    }

    /**
     * Hält eine Aktion fest.
     *
     * @param actorId Profil-ID aus dem Sicherheitskontext
     * @param action z. B. {@code exercise.approve}
     * @param targetType z. B. {@code exercise}
     * @param targetId betroffenes Objekt, falls es eines gibt
     * @param detail kurze Angabe ohne Inhalte, z. B. {@code into=<uuid>} oder Zählungen
     */
    @Transactional(propagation = Propagation.MANDATORY)
    public void record(UUID actorId, String action, String targetType, UUID targetId, String detail) {
        events.save(new AdminAuditEvent(UUID.randomUUID(), actorId, action, targetType, targetId, detail));
    }

    /** Neueste Einträge, optional nur zu einem Objekt. */
    @Transactional(readOnly = true)
    public List<AuditEventDto> list(UUID targetId, int limit) {
        Limit max = Limit.of(Math.clamp(limit, 1, MAX_LIST));
        List<AdminAuditEvent> found = targetId == null ? events.findAllByOrderByCreatedAtDesc(max) : events.findAllByTargetIdOrderByCreatedAtDesc(targetId, max);
        return found.stream().map(AuditEventDto::of).toList();
    }

    /** Neueste Einträge zu bestimmten Objektarten, z. B. {@code ai_model_config} und {@code ai_platform} (#96). */
    @Transactional(readOnly = true)
    public List<AuditEventDto> listByTargetTypes(java.util.Collection<String> targetTypes, int limit) {
        return events.findAllByTargetTypeInOrderByCreatedAtDesc(targetTypes, Limit.of(Math.clamp(limit, 1, MAX_LIST))).stream().map(AuditEventDto::of).toList();
    }

    /** Eintrag für die Administration; {@code actorId} ist die Profil-ID der handelnden Person. */
    public record AuditEventDto(UUID id, Instant at, UUID actorId, String action, String targetType, UUID targetId, String detail) {
        static AuditEventDto of(AdminAuditEvent event) {
            return new AuditEventDto(event.getId(), event.getCreatedAt(), event.getActorId(), event.getAction(), event.getTargetType(), event.getTargetId(), event.getDetail());
        }
    }
}
