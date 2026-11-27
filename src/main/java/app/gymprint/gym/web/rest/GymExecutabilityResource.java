package app.gymprint.gym.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.gym.service.GymExecutability;
import app.gymprint.gym.service.GymExecutability.ExecutableListDto;
import app.gymprint.gym.service.GymExecutability.PlanCheckDto;
import app.gymprint.gym.service.GymExerciseOverrideService;
import app.gymprint.gym.service.GymExerciseOverrideService.OverrideDto;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.UUID;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

/**
 * Ausführbarkeit von Übungen je Gym (#85, docs/02 §3.4 „Gyms“, ADR 0058): ausführbare Übungen für die lesende Person,
 * Anpassungen je Gym (ergänzen, ausschließen, aufheben) und die Planprüfung mit Ersatzvorschlägen. Offline laufen die
 * Anpassungen als {@code op: community} auf {@code gym-exercise-override}.
 */
@RestController
public class GymExecutabilityResource {

    private final GymExecutability executability;
    private final GymExerciseOverrideService overrides;
    private final CurrentUserService currentUser;

    public GymExecutabilityResource(GymExecutability executability, GymExerciseOverrideService overrides, CurrentUserService currentUser) {
        this.executability = executability;
        this.overrides = overrides;
        this.currentUser = currentUser;
    }

    /** Ausführbare Übungen mit den Geräten, über die sie gehen; eigene offene Meldungen gelten schon (FR-11). */
    @GetMapping("/api/gyms/{gymId}/executable-exercises")
    public ExecutableListDto executable(@PathVariable UUID gymId) {
        return executability.executable(currentUser.ownerId(), gymId);
    }

    /** Planprüfung: {@code {"exerciseIds": [...]}} (höchstens 100), je Übung ausführbar und bis zu drei Ersatzübungen. */
    @PostMapping("/api/gyms/{gymId}/plan-check")
    public PlanCheckDto planCheck(@PathVariable UUID gymId, @RequestBody PlanCheckRequest request, Locale locale) {
        return executability.planCheck(currentUser.ownerId(), gymId, request.exerciseIds() == null ? List.of() : request.exerciseIds(), locale);
    }

    public record PlanCheckRequest(List<UUID> exerciseIds) {}

    /** Wirksame Anpassungen des Gyms. */
    @GetMapping("/api/gyms/{gymId}/exercise-overrides")
    public List<OverrideDto> overrides(@PathVariable UUID gymId) {
        return overrides.list(currentUser.ownerId(), gymId);
    }

    /**
     * Setzt eine Anpassung ({@code exerciseId}, optional {@code equipmentId}, {@code kind} {@code added} oder
     * {@code excluded}) oder hebt sie auf ({@code kind: null}).
     */
    @PostMapping("/api/gyms/{gymId}/exercise-overrides")
    public OverrideDto setOverride(@PathVariable UUID gymId, @RequestBody Map<String, Object> body) {
        return overrides.apply(currentUser.ownerId(), gymId, null, body);
    }
}
