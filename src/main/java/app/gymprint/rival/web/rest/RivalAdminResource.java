package app.gymprint.rival.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.rival.service.RivalAdminService;
import app.gymprint.rival.service.RivalAdminService.ExclusionDto;
import app.gymprint.rival.service.RivalAdminService.ReportDto;
import app.gymprint.rival.service.RivalAdminService.ReportsDto;
import app.gymprint.rival.service.RivalAdminService.TemplateDto;
import app.gymprint.rival.service.RivalAdminService.TemplateTexts;
import app.gymprint.rival.service.RivalAdminService.TemplatesDto;
import app.gymprint.rival.service.RivalSettingsService;
import app.gymprint.rival.service.RivalSettingsService.SettingsDto;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

/**
 * Administration des Kontrahenten-Modus (#121, docs/07 12.4, 12.5, ADR 0094): Reaktionsvorlagen, Meldungen,
 * Ausschlüsse und Höchstzahl. Nur {@code ROLE_ADMIN} ({@code /api/admin/**}). Personen nur als Nummer, nie Name oder
 * Verlauf.
 */
@RestController
@RequestMapping("/api/admin/rivals")
public class RivalAdminResource {

    private final RivalAdminService admin;
    private final RivalSettingsService settings;
    private final CurrentUserService currentUser;

    public RivalAdminResource(RivalAdminService admin, RivalSettingsService settings, CurrentUserService currentUser) {
        this.admin = admin;
        this.settings = settings;
        this.currentUser = currentUser;
    }

    public record CreateTemplateRequest(@NotBlank String occasion, String emoji, @NotNull Boolean active, @NotNull @Valid TemplateTexts texts) {}

    public record UpdateTemplateRequest(@NotNull Long version, String emoji, @NotNull Boolean active, @NotNull @Valid TemplateTexts texts) {}

    public record OrderRequest(@NotBlank String occasion, @NotNull @Size(max = 200) List<@NotNull UUID> ids) {}

    public record CloseRequest(@NotBlank @Size(max = RivalAdminService.MAX_REASON) String result) {}

    public record ExcludeRequest(@NotBlank @Size(max = RivalAdminService.MAX_REASON) String reason, Instant until) {}

    public record ExcludeNumberRequest(@NotNull Integer number, @NotBlank @Size(max = RivalAdminService.MAX_REASON) String reason, Instant until) {}

    public record SettingsRequest(@NotNull Long version, @NotNull Integer maxRivals) {}

    // --- Reaktionsvorlagen

    @GetMapping("/reaction-templates")
    public TemplatesDto templates() {
        return admin.templates();
    }

    @PostMapping("/reaction-templates")
    @ResponseStatus(HttpStatus.CREATED)
    public TemplateDto create(@Valid @RequestBody CreateTemplateRequest request) {
        return admin.createTemplate(currentUser.ownerId(), request.occasion(), request.emoji(), request.active(), request.texts());
    }

    @PutMapping("/reaction-templates/{id}")
    public TemplateDto update(@PathVariable UUID id, @Valid @RequestBody UpdateTemplateRequest request) {
        return admin.updateTemplate(currentUser.ownerId(), id, request.version(), request.emoji(), request.active(), request.texts());
    }

    @PutMapping("/reaction-templates/order")
    public TemplatesDto reorder(@Valid @RequestBody OrderRequest request) {
        return admin.reorder(currentUser.ownerId(), request.occasion(), request.ids());
    }

    @DeleteMapping("/reaction-templates/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void delete(@PathVariable UUID id) {
        admin.deleteTemplate(currentUser.ownerId(), id);
    }

    // --- Meldungen

    @GetMapping("/reports")
    public ReportsDto reports() {
        return admin.reports();
    }

    @GetMapping("/reports/{id}")
    public ReportDto report(@PathVariable UUID id) {
        return admin.report(id);
    }

    @PostMapping("/reports/{id}/close")
    public ReportDto close(@PathVariable UUID id, @Valid @RequestBody CloseRequest request) {
        return admin.close(currentUser.ownerId(), id, request.result());
    }

    /** Gemeldete Person ausschließen und die Meldung damit schließen. */
    @PostMapping("/reports/{id}/exclude")
    public ReportDto exclude(@PathVariable UUID id, @Valid @RequestBody ExcludeRequest request) {
        return admin.excludeReported(currentUser.ownerId(), id, request.reason(), request.until());
    }

    // --- Ausschlüsse

    @GetMapping("/exclusions")
    public List<ExclusionDto> exclusions() {
        return admin.exclusions();
    }

    @PostMapping("/exclusions")
    @ResponseStatus(HttpStatus.CREATED)
    public ExclusionDto excludeNumber(@Valid @RequestBody ExcludeNumberRequest request) {
        return admin.excludeNumber(currentUser.ownerId(), request.number(), request.reason(), request.until());
    }

    @PostMapping("/exclusions/{number}/lift")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void lift(@PathVariable int number) {
        admin.lift(currentUser.ownerId(), number);
    }

    // --- Höchstzahl

    @GetMapping("/settings")
    public SettingsDto settings() {
        return settings.settings();
    }

    @PutMapping("/settings")
    public SettingsDto changeSettings(@Valid @RequestBody SettingsRequest request) {
        return settings.change(currentUser.ownerId(), request.version(), request.maxRivals());
    }
}
