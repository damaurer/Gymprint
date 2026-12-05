package app.gymprint.gym.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.gym.service.catalog.CatalogImportService;
import app.gymprint.gym.service.catalog.CatalogImportService.ImportDto;
import app.gymprint.gym.service.catalog.EquipmentCatalogService;
import app.gymprint.gym.service.catalog.EquipmentCatalogService.AdminTypeDetailDto;
import app.gymprint.gym.service.catalog.EquipmentCatalogService.AdminTypeDto;
import app.gymprint.gym.service.catalog.EquipmentCatalogService.AssignmentResultDto;
import app.gymprint.gym.service.catalog.EquipmentCatalogService.ImpactDto;
import app.gymprint.gym.service.catalog.EquipmentCatalogService.ManufacturerDto;
import app.gymprint.gym.service.catalog.EquipmentCatalogService.SuggestionDto;
import app.gymprint.gym.service.catalog.EquipmentCatalogService.SuggestionRunDto;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.math.BigDecimal;
import java.util.List;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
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
 * Gerätekatalog in der Administration (#132, FA-ADM-07, ADR 0104): Gerätetypen und globale Zuordnung pflegen (mit
 * Wirkung vor dem Aktivieren), Hersteller pflegen, Vorschläge für Typ und Hersteller der Gerätedatensätze entscheiden,
 * Katalogdateien importieren. Nur {@code ROLE_ADMIN}; Änderungen nennen den Stand ({@code version}), veraltet = 409.
 */
@RestController
@RequestMapping("/api/admin/equipment-catalog")
public class EquipmentCatalogAdminResource {

    private final EquipmentCatalogService catalog;
    private final CatalogImportService imports;
    private final CurrentUserService currentUser;

    public EquipmentCatalogAdminResource(EquipmentCatalogService catalog, CatalogImportService imports, CurrentUserService currentUser) {
        this.catalog = catalog;
        this.imports = imports;
        this.currentUser = currentUser;
    }

    public record TypeRequest(
        @NotNull Long version,
        @NotNull @Size(max = 100) String nameDe,
        @NotNull @Size(max = 100) String nameEn,
        @NotNull @Size(max = 30) List<String> libraryEquipment,
        String weightKind,
        BigDecimal weightMin,
        BigDecimal weightMax,
        BigDecimal weightStep,
        @Size(max = 30) List<String> synonyms,
        @NotNull Boolean active
    ) {}

    /** {@code role} {@code required}, {@code optional} oder leer (entfernen). */
    public record AssignmentRequest(@NotNull UUID exerciseId, String role) {}

    public record ManufacturerRequest(Long version, @NotNull @Size(max = 200) String name, @Size(max = 2) String country, @Size(max = 300) String website, Boolean active) {}

    public record ApproveRequest(String deviceTypeId, UUID manufacturerId) {}

    @GetMapping("/device-types")
    public List<AdminTypeDto> types() {
        return catalog.types();
    }

    @GetMapping("/device-types/{id}")
    public AdminTypeDetailDto type(@PathVariable String id) {
        return catalog.type(id);
    }

    @PutMapping("/device-types/{id}")
    public AdminTypeDto changeType(@PathVariable String id, @Valid @RequestBody TypeRequest request) {
        return catalog.updateType(
            currentUser.ownerId(),
            id,
            request.version(),
            request.nameDe(),
            request.nameEn(),
            request.libraryEquipment(),
            request.weightKind(),
            request.weightMin(),
            request.weightMax(),
            request.weightStep(),
            request.synonyms(),
            request.active()
        );
    }

    /** Wirkung vor dem Aktivieren: betroffene Gyms und Sportler (nur Anzahlen). */
    @PostMapping("/device-types/{id}/assignments/impact")
    public ImpactDto impact(@PathVariable String id, @Valid @RequestBody AssignmentRequest request) {
        return catalog.assignmentImpact(id, request.exerciseId(), blank(request.role()));
    }

    @PutMapping("/device-types/{id}/assignments")
    public AssignmentResultDto assign(@PathVariable String id, @Valid @RequestBody AssignmentRequest request) {
        return catalog.setAssignment(currentUser.ownerId(), id, request.exerciseId(), blank(request.role()));
    }

    @DeleteMapping("/device-types/{id}/assignments/{exerciseId}")
    public AssignmentResultDto unassign(@PathVariable String id, @PathVariable UUID exerciseId) {
        return catalog.setAssignment(currentUser.ownerId(), id, exerciseId, null);
    }

    @GetMapping("/manufacturers")
    public List<ManufacturerDto> manufacturers(@RequestParam(defaultValue = "") @Size(max = 100) String q) {
        return catalog.manufacturers(q);
    }

    @PostMapping("/manufacturers")
    @ResponseStatus(HttpStatus.CREATED)
    public ManufacturerDto createManufacturer(@Valid @RequestBody ManufacturerRequest request) {
        return catalog.createManufacturer(currentUser.ownerId(), request.name(), request.country(), request.website());
    }

    @PutMapping("/manufacturers/{id}")
    public ManufacturerDto changeManufacturer(@PathVariable UUID id, @Valid @RequestBody ManufacturerRequest request) {
        if (request.version() == null || request.active() == null) {
            throw new app.gymprint.web.rest.errors.GymprintException(
                HttpStatus.BAD_REQUEST,
                app.gymprint.web.rest.errors.ProblemTypes.VALIDATION,
                "error.validation"
            );
        }
        return catalog.updateManufacturer(currentUser.ownerId(), id, request.version(), request.name(), request.country(), request.website(), request.active());
    }

    @GetMapping("/suggestions")
    public List<SuggestionDto> suggestions() {
        return catalog.suggestions();
    }

    /** Vorschläge sofort erzeugen (sonst nachts). */
    @PostMapping("/suggestions/run")
    public SuggestionRunDto runSuggestions() {
        return catalog.suggestDeviceTypes();
    }

    @PostMapping("/suggestions/{id}/approve")
    public SuggestionDto approve(@PathVariable UUID id, @RequestBody(required = false) ApproveRequest request) {
        return catalog.approveSuggestion(currentUser.ownerId(), id, request == null ? null : request.deviceTypeId(), request == null ? null : request.manufacturerId());
    }

    @PostMapping("/suggestions/{id}/dismiss")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void dismiss(@PathVariable UUID id) {
        catalog.dismissSuggestion(currentUser.ownerId(), id);
    }

    /** Neue Fassung einer Katalogdatei hochladen: Prüfung und Vorschau, noch ohne Änderung. */
    @PostMapping(path = "/imports", consumes = MediaType.APPLICATION_JSON_VALUE)
    @ResponseStatus(HttpStatus.CREATED)
    public ImportDto preview(@RequestBody byte[] content) {
        return imports.preview(currentUser.ownerId(), content);
    }

    @GetMapping("/imports")
    public List<ImportDto> importLog() {
        return imports.recent();
    }

    @PostMapping("/imports/{id}/execute")
    public ImportDto execute(@PathVariable UUID id) {
        return imports.execute(currentUser.ownerId(), id);
    }

    @PostMapping("/imports/{id}/discard")
    public ImportDto discard(@PathVariable UUID id) {
        return imports.discard(currentUser.ownerId(), id);
    }

    private static String blank(String value) {
        return value == null || value.isBlank() ? null : value;
    }
}
