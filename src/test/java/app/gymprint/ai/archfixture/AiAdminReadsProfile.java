package app.gymprint.ai.archfixture;

import app.gymprint.profile.service.ProfileService;

/** Verstoß für {@code NO_ADMIN_READS_PROFILE}: eine Admin-Klasse liest das Fitnessprofil. */
public class AiAdminReadsProfile {

    public Object read(ProfileService profiles) {
        return profiles.coachProfile(null);
    }
}
