package app.gymprint.ai.anonymization;

import app.gymprint.account.domain.UserProfile;
import app.gymprint.account.service.UserProfileService;
import app.gymprint.web.rest.errors.NotFoundException;
import java.time.ZoneId;
import java.util.UUID;
import org.springframework.stereotype.Component;

/** Anzeigename, E-Mail, Sprache und Zeitzone aus dem Konto (#97). */
@Component
class AccountSubjectSource implements AiSubjectSource {

    private final UserProfileService profiles;

    AccountSubjectSource(UserProfileService profiles) {
        this.profiles = profiles;
    }

    @Override
    public void contribute(UUID ownerId, AiSubject.Builder subject) {
        UserProfile profile;
        try {
            profile = profiles.get(ownerId);
        } catch (NotFoundException e) {
            return;
        }
        subject.name(profile.getDisplayName()).email(profile.getEmail()).language(profile.getLanguage());
        ZoneId zone = profiles.timeZone(ownerId);
        subject.zone(zone);
    }
}
