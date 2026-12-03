package app.gymprint.gym.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.gym.service.manufacturer.ManufacturerSourceService;
import app.gymprint.gym.service.manufacturer.ManufacturerSourceService.BulkResultDto;
import app.gymprint.gym.service.manufacturer.ManufacturerSourceService.EndImpactDto;
import app.gymprint.gym.service.manufacturer.ManufacturerSourceService.ReviewDto;
import app.gymprint.gym.service.manufacturer.ManufacturerSourceService.RunDetailDto;
import app.gymprint.gym.service.manufacturer.ManufacturerSourceService.RunDto;
import app.gymprint.gym.service.manufacturer.ManufacturerSourceService.SourceDto;
import app.gymprint.gym.service.manufacturer.ManufacturerSourceService.SourceInput;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.time.LocalDate;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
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
 * Herstellerquellen in der Administration (#133, FA-HERST-02 bis FA-HERST-05, ADR 0105): Quellen anlegen und ändern,
 * Datei hochladen (mit Probelauf und Vorschau), aktivieren, pausieren, „Jetzt abfragen“, Läufe mit Zählern und die
 * Prüfpunkte der Abfrage (unsichere Übungen, Dubletten von Mitgliederdatensätzen). Nur {@code ROLE_ADMIN}.
 */
@RestController
@RequestMapping("/api/admin/manufacturer-sources")
public class ManufacturerSourceAdminResource {

    private final ManufacturerSourceService sources;
    private final CurrentUserService currentUser;

    public ManufacturerSourceAdminResource(ManufacturerSourceService sources, CurrentUserService currentUser) {
        this.sources = sources;
        this.currentUser = currentUser;
    }

    public record SourceRequest(
        Long version,
        UUID manufacturerId,
        @Size(max = 16) String kind,
        @Size(max = 500) String address,
        @Size(max = 100) String credentialRef,
        Integer intervalDays,
        @NotNull @Size(max = 300) String licenseRef,
        @Size(max = 500) String attribution,
        @Size(max = 20) Map<String, String> columnMapping
    ) {
        SourceInput input() {
            return new SourceInput(manufacturerId, kind, address, credentialRef, intervalDays, licenseRef, attribution, columnMapping);
        }
    }

    public record ApproveRequest(UUID exerciseId, @Size(max = 60) String deviceTypeId) {}

    public record ApproveAllRequest(@NotNull @Size(min = 1, max = 500) List<UUID> ids) {}

    /** Zahl der Modelle aus der Rückfrage; weicht sie ab, gibt es 409 und eine neue Rückfrage. */
    public record EndRequest(@NotNull Long models) {}

    @GetMapping
    public List<SourceDto> list() {
        return sources.sources();
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public SourceDto create(@Valid @RequestBody SourceRequest request) {
        return sources.create(currentUser.ownerId(), request.input());
    }

    @PutMapping("/{id}")
    public SourceDto update(@PathVariable UUID id, @Valid @RequestBody SourceRequest request) {
        if (request.version() == null) {
            throw new app.gymprint.web.rest.errors.GymprintException(HttpStatus.BAD_REQUEST, app.gymprint.web.rest.errors.ProblemTypes.VALIDATION, "error.validation");
        }
        return sources.update(currentUser.ownerId(), id, request.version(), request.input());
    }

    /** Datei hochladen (CSV oder xlsx, roh im Body) mit ihrem Stand; Ergebnis ist der Probelauf mit Vorschau. */
    @PostMapping(path = "/{id}/files", consumes = MediaType.APPLICATION_OCTET_STREAM_VALUE)
    public RunDto upload(@PathVariable UUID id, @RequestParam("dataAsOf") @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate dataAsOf, @RequestBody byte[] content) {
        return sources.upload(currentUser.ownerId(), id, content, dataAsOf);
    }

    /** Probelauf mit den aktuellen Daten (Feed: Abruf ohne Übernahme). */
    @PostMapping("/{id}/trial")
    public RunDto trial(@PathVariable UUID id) {
        return sources.trial(currentUser.ownerId(), id);
    }

    @PostMapping("/{id}/activate")
    public SourceDto activate(@PathVariable UUID id) {
        return sources.activate(currentUser.ownerId(), id);
    }

    @PostMapping("/{id}/pause")
    public SourceDto pause(@PathVariable UUID id) {
        return sources.pause(currentUser.ownerId(), id);
    }

    @PostMapping("/{id}/resume")
    public SourceDto resume(@PathVariable UUID id) {
        return sources.resume(currentUser.ownerId(), id);
    }

    /** „Jetzt abfragen“. */
    @PostMapping("/{id}/run")
    public RunDto run(@PathVariable UUID id) {
        return sources.runNow(currentUser.ownerId(), id);
    }

    @GetMapping("/{id}/runs")
    public List<RunDto> runs(@PathVariable UUID id) {
        return sources.runs(id);
    }

    /** Eine Abfrage mit neuen, geänderten und eingestellten Modellen, Prüfpunkten und Fehlern (#134). */
    @GetMapping("/{id}/runs/{runId}")
    public RunDetailDto run(@PathVariable UUID id, @PathVariable UUID runId) {
        return sources.run(id, runId);
    }

    /** Wirkung von „Quelle beenden“ für die Rückfrage. */
    @GetMapping("/{id}/end-impact")
    public EndImpactDto endImpact(@PathVariable UUID id) {
        return sources.endImpact(id);
    }

    /** „Quelle beenden“ (Ende einer Vereinbarung, ADR 0103). */
    @PostMapping("/{id}/end")
    public SourceDto end(@PathVariable UUID id, @Valid @RequestBody EndRequest request) {
        return sources.end(currentUser.ownerId(), id, request.models());
    }

    /** Prüfliste der Herstellerabfrage, optional nach Quelle, Abfrage und Art gefiltert. */
    @GetMapping("/reviews")
    public List<ReviewDto> reviews(
        @RequestParam(required = false) UUID sourceId,
        @RequestParam(required = false) UUID runId,
        @RequestParam(required = false) @Size(max = 40) String kind
    ) {
        return sources.reviews(sourceId, runId, kind);
    }

    @PostMapping("/reviews/{id}/approve")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void approve(@PathVariable UUID id, @Valid @RequestBody(required = false) ApproveRequest request) {
        sources.approveReview(currentUser.ownerId(), id, request == null ? null : request.exerciseId(), request == null ? null : request.deviceTypeId());
    }

    /** Sammelfreigabe der Vorschläge mit hoher Sicherheit (nach Rückfrage mit Anzahl im Client). */
    @PostMapping("/reviews/approve-all")
    public BulkResultDto approveAll(@Valid @RequestBody ApproveAllRequest request) {
        return sources.approveAll(currentUser.ownerId(), request.ids());
    }

    @PostMapping("/reviews/{id}/dismiss")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void dismiss(@PathVariable UUID id) {
        sources.dismissReview(currentUser.ownerId(), id);
    }
}
