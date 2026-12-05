package app.gymprint.admin.web.rest;

import app.gymprint.admin.service.KpiService;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * Kennzahlenseite der Administration (#103, FA-ADM-05, docs/07 12.6); nur ROLE_ADMIN ({@code /api/admin/**}). Kacheln
 * und Verlauf über 30 Tage, nur Summen je Tag, keine Person.
 */
@RestController
@RequestMapping("/api/admin/kpis")
public class KpiAdminResource {

    private final KpiService kpis;

    public KpiAdminResource(KpiService kpis) {
        this.kpis = kpis;
    }

    @GetMapping
    public KpiService.Overview overview() {
        return kpis.overview();
    }
}
