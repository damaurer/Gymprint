package app.gymprint.gym.repository;

import java.sql.Timestamp;
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

/**
 * Abfragen über Personen hinweg für Homegyms (#89, ADR 0062): Link nach Token-Prüfsumme, Mitglieder eines Homegyms
 * zählen und entfernen. Nur für {@code HomegymSharing}; nichts davon geht mit Personenbezug nach außen.
 */
@Repository
public class HomegymStore {

    private final JdbcTemplate jdbc;

    public HomegymStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /** Ein Link nach seiner Prüfsumme, mit dem Homegym. */
    public record ShareRef(UUID id, UUID ownerId, UUID gymId, String permission, Instant expiresAt, boolean revoked) {
        public boolean usable(Instant now) {
            return !revoked && (expiresAt == null || now.isBefore(expiresAt));
        }
    }

    /** Ein Mitglied eines Homegyms (nur für Änderungsfolge und Aufräumen, nie nach außen). */
    public record MemberRef(UUID id, UUID ownerId, long version) {}

    /** Ein Link eines (nicht gelöschten) Homegyms, dessen Eigentümer ihn angelegt hat. */
    public Optional<ShareRef> findShare(String tokenHash) {
        return jdbc
            .query(
                """
                select s.id, s.owner_id, s.gym_id, s.permission, s.expires_at, s.revoked from gym_share s
                join gym g on g.id = s.gym_id
                where s.token_hash = ? and g.kind = 'home' and g.deleted_at is null and g.home_owner_id = s.owner_id
                """,
                (rs, row) ->
                    new ShareRef(
                        rs.getObject(1, UUID.class),
                        rs.getObject(2, UUID.class),
                        rs.getObject(3, UUID.class),
                        rs.getString(4),
                        rs.getTimestamp(5) == null ? null : rs.getTimestamp(5).toInstant(),
                        rs.getBoolean(6)
                    ),
                tokenHash
            )
            .stream()
            .findFirst();
    }

    public boolean tokenTaken(String tokenHash) {
        Long count = jdbc.queryForObject("select count(*) from gym_share where token_hash = ?", Long.class, tokenHash);
        return count != null && count > 0;
    }

    public long countMembers(UUID gymId) {
        Long count = jdbc.queryForObject("select count(*) from gym_member where gym_id = ?", Long.class, gymId);
        return count == null ? 0 : count;
    }

    /** Mitglieder eines Homegyms, nach ID. */
    public List<MemberRef> members(UUID gymId) {
        return jdbc.query(
            "select id, owner_id, version from gym_member where gym_id = ? order by id",
            (rs, row) -> new MemberRef(rs.getObject(1, UUID.class), rs.getObject(2, UUID.class), rs.getLong(3)),
            gymId
        );
    }

    public void deleteMember(UUID id) {
        jdbc.update("delete from gym_member where id = ?", id);
    }

    /** Offene Links eines Homegyms widerrufen; liefert ID und neue Version je Link. */
    public List<MemberRef> revokeShares(UUID gymId, Instant now) {
        return jdbc.query(
            "update gym_share set revoked = true, version = version + 1, updated_at = ? where gym_id = ? and not revoked returning id, owner_id, version",
            (rs, row) -> new MemberRef(rs.getObject(1, UUID.class), rs.getObject(2, UUID.class), rs.getLong(3)),
            Timestamp.from(now),
            gymId
        );
    }

    /** Alle Links eines Homegyms löschen (Kontolöschung des Eigentümers); liefert sie für die Änderungsfolge. */
    public List<MemberRef> deleteShares(UUID gymId) {
        return jdbc.query(
            "delete from gym_share where gym_id = ? returning id, owner_id, version",
            (rs, row) -> new MemberRef(rs.getObject(1, UUID.class), rs.getObject(2, UUID.class), rs.getLong(3)),
            gymId
        );
    }
}
