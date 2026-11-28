package app.gymprint.ai.anonymization;

import app.gymprint.profile.service.ProfileService;
import java.util.UUID;
import org.springframework.stereotype.Component;

/**
 * Einwilligung in Gesundheitsangaben für den Lauf (#105, FA-FIT-09): Ohne sie liefert {@link AiRun#health} nichts, und
 * {@code get_fitness_profile} lässt Körperdaten und Einschränkungen weg. Ein Widerruf wirkt ab dem nächsten Lauf.
 */
@Component
class ProfileSubjectSource implements AiSubjectSource {

    private final ProfileService profiles;

    ProfileSubjectSource(ProfileService profiles) {
        this.profiles = profiles;
    }

    @Override
    public void contribute(UUID ownerId, AiSubject.Builder subject) {
        subject.healthConsent(profiles.healthConsent(ownerId));
    }
}
