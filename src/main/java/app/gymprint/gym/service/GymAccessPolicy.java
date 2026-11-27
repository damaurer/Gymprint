package app.gymprint.gym.service;

import app.gymprint.gym.domain.Gym;
import app.gymprint.gym.domain.GymKind;
import app.gymprint.gym.repository.GymStore;
import java.util.UUID;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.stereotype.Component;

/**
 * Die eine Leseregel der Gyms (#80, docs/02 §3.2 „Gym-Daten“, ADR 0053): öffentliche Gyms für alle Angemeldeten,
 * Homegyms nur für ihren Eigentümer und Mitnutzende. Jede Abfrage auf Gyms nutzt sie, als SQL ({@link #visibleTo}) oder
 * für ein geladenes Gym ({@link #canRead}); ein nicht lesbares Gym ist für die Person „nicht gefunden“ (404).
 *
 * <p>Bis #89 gibt es keine Homegyms (Anlegen nur öffentlich) und keinen Eigentümer: Ein Homegym liest dann nur, wer es
 * angelegt hat. #89 ersetzt das durch Eigentümer und Mitglieder, an dieser Stelle und nur hier.
 */
@Component
public class GymAccessPolicy {

    private static final String CONDITION = "(g.kind = 'public' or g.created_by = :gymViewer)";

    /** Regel als SQL über dem Alias {@code g}. */
    public GymStore.Visibility visibleTo(UUID viewer) {
        return new GymStore.Visibility(CONDITION, new MapSqlParameterSource("gymViewer", viewer));
    }

    public boolean canRead(UUID viewer, Gym gym) {
        return gym.getKind() == GymKind.PUBLIC || (viewer != null && viewer.equals(gym.getCreatedBy()));
    }
}
