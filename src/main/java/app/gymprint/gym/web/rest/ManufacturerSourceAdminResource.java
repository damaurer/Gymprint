package app.gymprint.gym.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.gym.service.manufacturer.ManufacturerSourceService;
import app.gymprint.gym.service.manufacturer.ManufacturerSourceService.ReviewDto;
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

    public record ApproveRequest(UUID exerciseId) {}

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

    @GetMapping("/reviews")
    public List<ReviewDto> reviews() {
        return sources.reviews();
    }

    @PostMapping("/reviews/{id}/approve")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void approve(@PathVariable UUID id, @RequestBody(required = false) ApproveRequest request) {
        sources.approveReview(currentUser.ownerId(), id, request == null ? null : request.exerciseId());
    }

    @PostMapping("/reviews/{id}/dismiss")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void dismiss(@PathVariable UUID id) {
        sources.dismissReview(currentUser.ownerId(), id);
    }
}
