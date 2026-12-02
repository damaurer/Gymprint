package app.gymprint.workout.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.workout.service.DevRestoreService;
import java.util.Map;
import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * Nur im Profil {@code dev} (#125): spielt für die angemeldete Person eine Wiederherstellung nach
 * ({@link DevRestoreService}). Das Gerät muss die Einheiten danach erneut senden und neu laden (End-to-End-Test
 * {@code restore.e2e.ts}).
 */
@RestController
@Profile("dev")
@RequestMapping("/api/dev/restore")
public class DevRestoreSimulation {

    private final CurrentUserService currentUser;
    private final DevRestoreService restore;

    public DevRestoreSimulation(CurrentUserService currentUser, DevRestoreService restore) {
        this.currentUser = currentUser;
        this.restore = restore;
    }

    @PostMapping
    public Map<String, Object> simulate() {
        return Map.of("forgottenSessions", restore.simulate(currentUser.ownerId()));
    }
}
