package app.gymprint.gym.service;

import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import java.net.URI;
import org.springframework.http.HttpStatus;

/** Fachliche Fehler der Geräte (#83); Schlüssel unter {@code error.equipment.*} und {@code error.gym.notActive}. */
public final class EquipmentErrors {

    public static final URI EXERCISE_UNAVAILABLE = ProblemTypes.type("equipment-exercise-unavailable");
    public static final URI EXERCISE_REJECTED = ProblemTypes.type("equipment-exercise-rejected");
    public static final URI GYM_NOT_ACTIVE = ProblemTypes.type("gym-not-active");
    public static final URI GYM_NOT_EMPTY = ProblemTypes.type("gym-equipment-exists");

    private EquipmentErrors() {}

    /** Eine Übung gibt es nicht oder die Person darf nicht auf sie verweisen (400). */
    static GymprintException exerciseUnavailable() {
        return new GymprintException(HttpStatus.BAD_REQUEST, EXERCISE_UNAVAILABLE, "error.equipment.exerciseUnavailable");
    }

    /** Eine eigene Übung, deren Vorschlag die Administration abgelehnt hat, kann kein gemeinsames Gerät bekommen (409). */
    static GymprintException exerciseRejected() {
        return new GymprintException(HttpStatus.CONFLICT, EXERCISE_REJECTED, "error.equipment.exerciseRejected");
    }

    /** Gesperrte oder zusammengeführte Gyms bekommen keine Geräteänderungen (409). */
    static GymprintException gymNotActive() {
        return new GymprintException(HttpStatus.CONFLICT, GYM_NOT_ACTIVE, "error.gym.notActive");
    }

    /** Eine Kopie geht nur in ein Gym ohne Geräte (409). */
    static GymprintException gymNotEmpty() {
        return new GymprintException(HttpStatus.CONFLICT, GYM_NOT_EMPTY, "error.equipment.gymNotEmpty");
    }
}
