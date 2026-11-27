package app.gymprint.ai.anonymization;

import app.gymprint.gym.service.GymDtos.GymDto;
import app.gymprint.gym.service.GymMirror;
import app.gymprint.gym.service.GymService;
import java.util.UUID;
import org.springframework.stereotype.Component;

/**
 * Namen, Anbieter, Adressen und Orte der Gyms einer Person (#97): festes Gym, Standorte des Anbieters, Favoriten,
 * zuletzt genutzte und Homegyms, also alles, was die Person über ihre Gyms schreiben könnte. Gyms gehen nur als
 * Gerätebestand ohne Namen und Ort an das Modell.
 */
@Component
class GymSubjectSource implements AiSubjectSource {

    private final GymMirror mirror;
    private final GymService gyms;

    GymSubjectSource(GymMirror mirror, GymService gyms) {
        this.mirror = mirror;
        this.gyms = gyms;
    }

    @Override
    public void contribute(UUID ownerId, AiSubject.Builder subject) {
        for (GymDto gym : gyms.readableAll(ownerId, mirror.gymIds(ownerId))) {
            subject.gym(gym.name()).provider(gym.providerName()).address(gym.address()).place(gym.postalCode()).place(gym.city());
        }
    }
}
