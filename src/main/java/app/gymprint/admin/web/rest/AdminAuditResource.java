package app.gymprint.admin.web.rest;

import app.gymprint.admin.service.AdminAuditService;
import app.gymprint.admin.service.AdminAuditService.AuditEventDto;
import java.util.List;
import java.util.UUID;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/** Protokoll der Administration lesen (#57, FA-ADM-01); nur ROLE_ADMIN. */
@RestController
@RequestMapping("/api/admin/audit")
public class AdminAuditResource {

    private final AdminAuditService audit;

    public AdminAuditResource(AdminAuditService audit) {
        this.audit = audit;
    }

    /** Neueste Einträge zuerst, optional nur zu einem Objekt ({@code targetId}). */
    @GetMapping
    public List<AuditEventDto> list(@RequestParam(required = false) UUID targetId, @RequestParam(defaultValue = "50") int limit) {
        return audit.list(targetId, limit);
    }
}
