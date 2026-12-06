package app.gymprint.ai.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.ai.domain.AiModelConfig;
import app.gymprint.ai.service.AiAdminService;
import app.gymprint.ai.service.AiModelConfigDto;
import app.gymprint.web.ratelimit.RateLimited;
import jakarta.validation.Valid;
import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import java.math.BigDecimal;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

/**
 * KI-Konfiguration (#96, FA-ADM-02, docs/03 A13): Konfigurationen je Zweck, „Verbindung testen“, Aktivieren, globaler
 * Schalter und Änderungsprotokoll. Nur ROLE_ADMIN ({@code /api/admin/**}); der Schlüssel selbst geht nie hin oder her.
 */
@RestController
@RequestMapping("/api/admin/ai")
public class AiAdminResource {

    private final AiAdminService admin;
    private final CurrentUserService currentUser;
    private final app.gymprint.ai.service.AgentRunAdminService runs;
    private final app.gymprint.ai.service.AiCostService costs;

    public AiAdminResource(
        AiAdminService admin,
        CurrentUserService currentUser,
        app.gymprint.ai.service.AgentRunAdminService runs,
        app.gymprint.ai.service.AiCostService costs
    ) {
        this.costs = costs;
        this.admin = admin;
        this.currentUser = currentUser;
        this.runs = runs;
    }

    @GetMapping
    public AiAdminService.Overview overview() {
        return admin.overview();
    }

    /** Die letzten Läufe aller Personen, nur technische Angaben (#103); keine Inhalte, keine Person. */
    @GetMapping("/runs")
    public java.util.List<app.gymprint.ai.service.AgentRunAdminService.RunSummary> runs() {
        return runs.recent();
    }

    /** KI-Kosten je Person in einem Monat ({@code YYYY-MM}, leer = laufender), #254; nur Konto-Angaben und Zahlen. */
    @GetMapping("/usage")
    public app.gymprint.ai.service.AiCostService.MonthReport usage(@RequestParam(required = false) java.time.YearMonth month) {
        return costs.month(month);
    }

    @PostMapping("/configs")
    @ResponseStatus(HttpStatus.CREATED)
    public AiModelConfigDto create(@Valid @RequestBody CreateRequest request) {
        return admin.create(currentUser.ownerId(), request.purpose(), request.config().settings());
    }

    @PutMapping("/configs/{id}")
    public AiModelConfigDto change(@PathVariable UUID id, @Valid @RequestBody ChangeRequest request) {
        return admin.change(currentUser.ownerId(), id, request.version(), request.config().settings());
    }

    @DeleteMapping("/configs/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void delete(@PathVariable UUID id, @RequestParam long version) {
        admin.delete(currentUser.ownerId(), id, version);
    }

    /** Ruft den Anbieter mehrmals auf (Kosten); begrenzt über {@code gymprint.rate-limits.ai-connection-test}. */
    @PostMapping("/configs/{id}/test")
    @RateLimited(name = "ai-connection-test")
    public AiAdminService.TestResult test(@PathVariable UUID id) {
        return admin.test(currentUser.ownerId(), id);
    }

    @PostMapping("/configs/{id}/activate")
    public AiModelConfigDto activate(@PathVariable UUID id, @Valid @RequestBody VersionRequest request) {
        return admin.activate(currentUser.ownerId(), id, request.version());
    }

    @PostMapping("/configs/{id}/deactivate")
    public AiModelConfigDto deactivate(@PathVariable UUID id, @Valid @RequestBody VersionRequest request) {
        return admin.deactivate(currentUser.ownerId(), id, request.version());
    }

    /** {@code enabled = false} ist „Trainer für alle aus“. */
    @PutMapping("/coach")
    public CoachState coach(@Valid @RequestBody CoachState request) {
        return new CoachState(admin.changeCoachEnabled(currentUser.ownerId(), request.enabled()));
    }

    public record CoachState(@NotNull Boolean enabled) {}

    public record VersionRequest(@NotNull Long version) {}

    /** Zweck prüft der Dienst gegen {@code AiPurpose} ({@code error.ai.purposeUnknown}), damit neue Zwecke ohne Liste hier gehen. */
    public record CreateRequest(@NotBlank @Size(max = 20) String purpose, @NotNull @Valid ConfigFields config) {}

    public record ChangeRequest(@NotNull Long version, @NotNull @Valid ConfigFields config) {}

    /** Pflegbare Felder mit Grenzen; der Schlüssel nur als Referenz {@code GYMPRINT_AI_KEY_…}. */
    public record ConfigFields(
        @NotBlank @Size(max = 40) String provider,
        @NotBlank @Size(max = 100) @Pattern(regexp = "[A-Za-z0-9._:/-]+") String model,
        @Size(max = 80) String apiKeyRef,
        @NotBlank @Size(max = 20) String region,
        @NotNull @Min(1_000) @Max(2_000_000) Integer contextWindow,
        @NotNull @DecimalMin("0.0") @DecimalMax("2.0") BigDecimal temperature,
        @NotNull @Min(1) @Max(50) Integer maxIterations,
        @NotNull @Min(0) @Max(1_000) Integer dailyQuota,
        @NotNull @Min(1) @Max(64) Integer concurrency,
        @NotNull Boolean debugAllowed
    ) {
        AiModelConfig.Settings settings() {
            return new AiModelConfig.Settings(provider, model, apiKeyRef, region, contextWindow, temperature, maxIterations, dailyQuota, concurrency, debugAllowed);
        }
    }
}
