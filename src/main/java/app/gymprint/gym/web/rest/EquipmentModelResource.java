package app.gymprint.gym.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.gym.service.EquipmentDtos.EquipmentModelDto;
import app.gymprint.gym.service.EquipmentDtos.EquipmentModelPageDto;
import app.gymprint.gym.service.EquipmentDtos.EquipmentTypeDto;
import app.gymprint.gym.service.EquipmentDtos.ModelChangeDto;
import app.gymprint.gym.service.EquipmentModelService;
import app.gymprint.web.ratelimit.RateLimitKey;
import app.gymprint.web.ratelimit.RateLimited;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.Size;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

/**
 * Gerätedatensätze der Mitglieder (#83, docs/02 §3.4 „Gym-Pflege“, ADR 0056): Arten, Gerätesuche, erste Erfassung,
 * Ergänzen und Übungen hinzufügen. Offline laufen Erfassen und Ergänzen als {@code op: community} auf
 * {@code equipment-model} durch die Warteschlange. Bodies sind JSON-Objekte, damit „Feld fehlt“ und „Feld leer“
 * unterscheidbar bleiben; geprüft werden sie im Dienst.
 */
@RestController
public class EquipmentModelResource {

    private final EquipmentModelService models;
    private final CurrentUserService currentUser;

    public EquipmentModelResource(EquipmentModelService models, CurrentUserService currentUser) {
        this.models = models;
        this.currentUser = currentUser;
    }

    /** Die fünf Arten mit den passenden Equipment-Werten der Übungsbibliothek (Vorsortierung, FA-GYM-33). */
    @GetMapping("/api/equipment-types")
    public List<EquipmentTypeDto> types() {
        return models.types();
    }

    /**
     * Gerätesuche (FA-GYM-08) über Bezeichnung, Hersteller- und Modelltext ({@code q}), gefiltert nach Art
     * ({@code type}); mit {@code gymId} zuerst Datensätze aus Gyms desselben Anbieters, dann die verbreitetsten.
     */
    @GetMapping("/api/equipment-models")
    @RateLimited(name = "gym-search", key = RateLimitKey.USER)
    public EquipmentModelPageDto search(
        @RequestParam(required = false) @Size(max = 100) String q,
        @RequestParam(required = false) @Size(max = 40) String type,
        @RequestParam(required = false) UUID gymId,
        @RequestParam(defaultValue = "0") @Min(0) @Max(1_000) int page,
        @RequestParam(defaultValue = "" + EquipmentModelService.DEFAULT_PAGE_SIZE) @Min(1) @Max(EquipmentModelService.MAX_PAGE_SIZE) int size
    ) {
        return models.search(currentUser.ownerId(), q, type, gymId, page, size);
    }

    @GetMapping("/api/equipment-models/{id}")
    public EquipmentModelDto get(@PathVariable UUID id) {
        currentUser.ownerId();
        return models.get(id);
    }

    /**
     * Erste Erfassung (FA-GYM-31): {@code name} und {@code typeId} Pflicht; {@code manufacturerText},
     * {@code modelText}, {@code weightKind}, {@code weightMin}, {@code weightMax}, {@code weightStep},
     * {@code adjustments} ({@code name}, {@code steps}) und {@code exerciseIds} optional.
     */
    @PostMapping("/api/equipment-models")
    @ResponseStatus(HttpStatus.CREATED)
    public ModelChangeDto create(@RequestBody Map<String, Object> body) {
        return models.create(currentUser.ownerId(), null, body);
    }

    /** Ergänzen (FA-GYM-32): angegebene Felder ändern, {@code exerciseIds} kommen hinzu. */
    @PatchMapping("/api/equipment-models/{id}")
    public ModelChangeDto patch(@PathVariable UUID id, @RequestBody Map<String, Object> body) {
        return models.patch(currentUser.ownerId(), id, body);
    }

    /** Übungen hinzufügen: {@code {"exerciseIds": [...]}}. */
    @PostMapping("/api/equipment-models/{id}/exercises")
    public ModelChangeDto addExercises(@PathVariable UUID id, @RequestBody ExercisesRequest request) {
        return models.patch(currentUser.ownerId(), id, Map.of("exerciseIds", request.exerciseIds() == null ? List.of() : request.exerciseIds()));
    }

    public record ExercisesRequest(@Size(max = 50) List<UUID> exerciseIds) {}
}
