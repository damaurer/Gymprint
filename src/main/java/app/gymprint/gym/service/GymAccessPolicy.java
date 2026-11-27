package app.gymprint.gym.service;

import app.gymprint.gym.domain.Gym;
import app.gymprint.gym.domain.GymKind;
import app.gymprint.gym.domain.GymPermission;
import app.gymprint.gym.repository.GymMemberRepository;
import app.gymprint.gym.repository.GymStore;
import java.util.UUID;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.stereotype.Component;

/**
 * Die eine Lese- und Schreibregel der Gyms (#80, #89, docs/02 §3.2 „Gym-Daten“, ADR 0053, ADR 0062): öffentliche
 * Gyms für alle Angemeldeten, Homegyms nur für ihren Eigentümer und Mitnutzende, gelöschte Homegyms für niemanden.
 * Jede Abfrage auf Gyms nutzt sie, als SQL ({@link #visibleTo}) oder für ein geladenes Gym ({@link #canRead}); ein
 * nicht lesbares Gym ist für die Person „nicht gefunden“ (404).
 *
 * <ul>
 *   <li>Suche, Umkreis, Dubletten, Standorte eines Anbieters und Kopierquellen sehen nur öffentliche Gyms
 *       ({@link #listedFor}); ein Homegym findet man nur über „Mein Gym“ oder einen Link.
 *   <li>Pflegen ({@link #requireMaintain}) dürfen in Homegyms nur der Eigentümer und Mitnutzende mit „Mitpflegen“;
 *       mit „Nur ansehen“ bleibt die Meldung „Defekt“ (FA-GYM-18b). Ausschluss und Tageslimit prüft weiter
 *       {@link GymWriteGuard}.
 * </ul>
 */
@Component
public class GymAccessPolicy {

    /** Lesbar: öffentlich oder ein nicht gelöschtes Homegym, dessen Eigentümer oder Mitglied die Person ist. */
    private static final String CONDITION =
        "(g.kind = 'public' or (g.deleted_at is null and (g.home_owner_id = :gymViewer" +
        " or exists (select 1 from gym_member gm where gm.gym_id = g.id and gm.owner_id = :gymViewer))))";

    /** Gelistet: nur öffentliche Gyms. */
    private static final String LISTED = "(g.kind = 'public')";

    /** Zugriff des Eigentümers in {@code GymRow.access}. */
    public static final String OWNER = "owner";

    private final GymMemberRepository members;

    public GymAccessPolicy(GymMemberRepository members) {
        this.members = members;
    }

    /** Leseregel als SQL über dem Alias {@code g}. */
    public GymStore.Visibility visibleTo(UUID viewer) {
        return new GymStore.Visibility(CONDITION, new MapSqlParameterSource("gymViewer", viewer));
    }

    /** Für Suche, Umkreis, Dubletten und Anbieterlisten: nie Homegyms, auch eigene nicht (FA-GYM-18). */
    public GymStore.Visibility listedFor(UUID viewer) {
        return new GymStore.Visibility(LISTED, new MapSqlParameterSource("gymViewer", viewer));
    }

    public boolean canRead(UUID viewer, Gym gym) {
        if (gym.getKind() == GymKind.PUBLIC) {
            return true;
        }
        if (viewer == null || gym.isDeleted()) {
            return false;
        }
        return viewer.equals(gym.getHomeOwnerId()) || members.findByOwnerIdAndGymId(viewer, gym.getId()).isPresent();
    }

    /** Darf die Person, die die Zeile gelesen hat, das Gym pflegen? Öffentliche immer (Ausschluss prüft der Guard). */
    public static boolean canMaintain(GymStore.GymRow gym) {
        return !GymKind.HOME.wire().equals(gym.kind()) || OWNER.equals(gym.access()) || GymPermission.EDIT.wire().equals(gym.access());
    }

    /** Eigentümer des Homegyms (Teilen, Löschen). */
    public static boolean isOwner(GymStore.GymRow gym) {
        return GymKind.HOME.wire().equals(gym.kind()) && OWNER.equals(gym.access());
    }

    /** Pflegen nur mit Berechtigung; „Nur ansehen“ ergibt 403 {@code gym-read-only}. */
    public static void requireMaintain(GymStore.GymRow gym) {
        if (!canMaintain(gym)) {
            throw GymErrors.readOnly();
        }
    }
}
