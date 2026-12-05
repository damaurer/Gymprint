package app.gymprint.gym.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.gym.service.GymContribution;
import app.gymprint.gym.service.GymContribution.ContributionDto;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

/** Eigene Mitwirkung an den Gyms (#90, FA-GYM-20): nur für die Person selbst, nie für andere. */
@RestController
public class GymContributionResource {

    private final GymContribution contribution;
    private final CurrentUserService currentUser;

    public GymContributionResource(GymContribution contribution, CurrentUserService currentUser) {
        this.contribution = contribution;
        this.currentUser = currentUser;
    }

    @GetMapping("/api/account/gym-contribution")
    public ContributionDto get() {
        return contribution.of(currentUser.ownerId());
    }
}
