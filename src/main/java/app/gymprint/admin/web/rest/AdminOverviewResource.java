package app.gymprint.admin.web.rest;

import app.gymprint.admin.service.AdminOverviewService;
import app.gymprint.admin.service.AdminOverviewService.AreaDto;
import app.gymprint.config.GymprintProperties;
import java.util.List;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/** Einstieg in die Administration (#44); nur ROLE_ADMIN (SecurityConfiguration, {@code /api/admin/**}). */
@RestController
@RequestMapping("/api/admin")
public class AdminOverviewResource {

    private final AdminOverviewService overview;
    private final String keycloakConsoleUrl;

    public AdminOverviewResource(AdminOverviewService overview, GymprintProperties properties) {
        this.overview = overview;
        this.keycloakConsoleUrl = properties.admin() != null ? properties.admin().keycloakConsoleUrl() : null;
    }

    /** Sichtbare Bereiche, offene Punkte gesamt und der Absprung zur Keycloak-Konsole. */
    @GetMapping("/overview")
    public OverviewDto overview() {
        return new OverviewDto(overview.areas(), overview.openItems(), keycloakConsoleUrl);
    }

    public record OverviewDto(List<AreaDto> areas, long openItems, String keycloakConsoleUrl) {}
}
