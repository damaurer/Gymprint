package app.gymprint.gym.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.gym.service.GymManufacturerService;
import app.gymprint.gym.service.GymManufacturerService.GymManufacturersDto;
import app.gymprint.gym.service.GymManufacturerService.ManufacturerModelsDto;
import app.gymprint.web.ratelimit.RateLimitKey;
import app.gymprint.web.ratelimit.RateLimited;
import java.util.List;
import java.util.UUID;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

/**
 * Gym bestücken über Hersteller (#135, FA-GYM-30, docs/02 §3.7.11, ADR 0107): Hersteller eines Gyms mit Vorschlägen
 * (Anbieter zuerst, dann häufige), Zuweisung ändern und die wählbaren Modelle eines Herstellers für die Abhakliste.
 */
@RestController
public class GymManufacturerResource {

    private final GymManufacturerService service;
    private final CurrentUserService currentUser;

    public GymManufacturerResource(GymManufacturerService service, CurrentUserService currentUser) {
        this.service = service;
        this.currentUser = currentUser;
    }

    @GetMapping("/api/gyms/{gymId}/manufacturers")
    public GymManufacturersDto get(@PathVariable UUID gymId) {
        return service.get(currentUser.ownerId(), gymId);
    }

    /** {@code {"manufacturerIds": [...]}} in der gewünschten Reihenfolge, höchstens 30. */
    @PutMapping("/api/gyms/{gymId}/manufacturers")
    public GymManufacturersDto replace(@PathVariable UUID gymId, @RequestBody ReplaceRequest request) {
        return service.replace(currentUser.ownerId(), gymId, request.manufacturerIds());
    }

    /** Wählbare Modelle eines Herstellers (der Client hält sie je Hersteller im Offline-Speicher). */
    @RateLimited(name = "manufacturer-models", key = RateLimitKey.USER)
    @GetMapping("/api/manufacturers/{manufacturerId}/models")
    public ManufacturerModelsDto models(@PathVariable UUID manufacturerId) {
        return service.models(manufacturerId);
    }

    public record ReplaceRequest(List<UUID> manufacturerIds) {}
}
