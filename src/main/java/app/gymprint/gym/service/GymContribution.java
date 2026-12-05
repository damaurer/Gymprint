package app.gymprint.gym.service;

import app.gymprint.gym.repository.GymModerationStore;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Eigene Mitwirkung (#90, FA-GYM-20, Benutzerhandbuch 10.1 „Meine Mitwirkung“): Zahl der Geräte, die die Person
 * bestätigt hat (ausdrücklich oder still nach einem Training), und der Geräte, die sie gepflegt hat (angelegt, geändert,
 * entfernt, gemeldet über den Verlauf). Nur für die Person selbst; Änderungen der Moderation zählen nicht.
 */
@Service
public class GymContribution {

    public record ContributionDto(long confirmed, long maintained) {}

    private final GymModerationStore store;

    public GymContribution(GymModerationStore store) {
        this.store = store;
    }

    @Transactional(readOnly = true)
    public ContributionDto of(UUID person) {
        GymModerationStore.Contribution counts = store.contribution(person);
        return new ContributionDto(counts.confirmed(), counts.maintained());
    }
}
