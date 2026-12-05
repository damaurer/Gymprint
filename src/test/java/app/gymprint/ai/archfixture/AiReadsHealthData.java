package app.gymprint.ai.archfixture;

import app.gymprint.profile.domain.BodyMeasurement;

/** Verstoß für {@code HEALTH_DATA_STAYS_IN_PROFILE}: liest Gesundheitsangaben am Profil-Service vorbei. */
public class AiReadsHealthData {

    public Object weight(BodyMeasurement measurement) {
        return measurement.getWeightKg();
    }
}
