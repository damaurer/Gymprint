package app.gymprint.rival.repository;

import java.sql.Timestamp;
import java.time.Instant;
import java.util.Collection;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Repository;

/**
 * Verbindungen zwischen zwei Personen (#116, docs/02 §3.3 RivalConnection). Gemeinsame Daten, daher JDBC statt einer
 * {@code OwnedEntity}; jede Abfrage nennt die Person, für die sie gilt. {@code person_a} ist immer die kleinere UUID in
 * der Ordnung von PostgreSQL ({@link #order}), der eindeutige Index auf das Paar verhindert Doppelte.
 */
@Repository
public class RivalConnectionStore {

    public static final String CONFIRMED = "confirmed";
    public static final String BLOCKED = "blocked";

    private final NamedParameterJdbcTemplate jdbc;

    public RivalConnectionStore(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /** Verbindung oder Sperre zwischen zwei Personen; {@code blockedBy} nur bei {@link #BLOCKED}. */
    public record ConnectionRow(UUID id, UUID personA, UUID personB, String status, UUID blockedBy, Instant connectedAt) {
        public UUID other(UUID person) {
            return person.equals(personA) ? personB : personA;
        }
    }

    /**
     * Die beiden IDs in der Ordnung von PostgreSQL ({@code uuid}-Vergleich byteweise ohne Vorzeichen); entspricht dem
     * Vergleich der kleingeschriebenen Textform, nicht {@link UUID#compareTo}.
     */
    public static UUID[] order(UUID first, UUID second) {
        return first.toString().compareTo(second.toString()) < 0 ? new UUID[] { first, second } : new UUID[] { second, first };
    }

    private static MapSqlParameterSource pair(UUID first, UUID second) {
        UUID[] ordered = order(first, second);
        return new MapSqlParameterSource("a", ordered[0]).addValue("b", ordered[1]);
    }

    public Optional<ConnectionRow> find(UUID person, UUID other) {
        return jdbc
            .query(
                "select id, person_a, person_b, status, blocked_by, connected_at from rival_connection where person_a = :a and person_b = :b",
                pair(person, other),
                (rs, i) ->
                    new ConnectionRow(
                        rs.getObject("id", UUID.class),
                        rs.getObject("person_a", UUID.class),
                        rs.getObject("person_b", UUID.class),
                        rs.getString("status"),
                        rs.getObject("blocked_by", UUID.class),
                        rs.getTimestamp("connected_at").toInstant()
                    )
            )
            .stream()
            .findFirst();
    }

    /** Bestätigte Verbindung zwischen beiden? */
    public boolean connected(UUID person, UUID other) {
        return find(person, other).filter(row -> CONFIRMED.equals(row.status())).isPresent();
    }

    /** Hat {@code person} die Mitteilungen von {@code other} stummgeschaltet (FA-RIVAL-17, umschalten mit #120)? */
    public boolean muted(UUID person, UUID other) {
        UUID[] ordered = order(person, other);
        String column = ordered[0].equals(person) ? "muted_by_a" : "muted_by_b";
        return jdbc
            .queryForList("select " + column + " from rival_connection where person_a = :a and person_b = :b", pair(person, other), Boolean.class)
            .stream()
            .anyMatch(Boolean.TRUE::equals);
    }

    /** Zahl der bestätigten Verbindungen der Person. */
    public long countConnected(UUID person) {
        Long count = jdbc.queryForObject(
            "select count(*) from rival_connection where status = 'confirmed' and (person_a = :person or person_b = :person)",
            Map.of("person", person),
            Long.class
        );
        return count == null ? 0 : count;
    }

    /** Zahl der von der Person blockierten (#120). */
    public long countBlockedBy(UUID person) {
        Long count = jdbc.queryForObject("select count(*) from rival_connection where status = 'blocked' and blocked_by = :person", Map.of("person", person), Long.class);
        return count == null ? 0 : count;
    }

    /** Die andere Seite und der Beginn jeder bestätigten Verbindung, ältere zuerst (Export). */
    public List<ConnectionRow> listConnected(UUID person) {
        return jdbc.query(
            "select id, person_a, person_b, status, blocked_by, connected_at from rival_connection where status = 'confirmed' and (person_a = :person or person_b = :person) order by connected_at, id",
            Map.of("person", person),
            (rs, i) ->
                new ConnectionRow(
                    rs.getObject("id", UUID.class),
                    rs.getObject("person_a", UUID.class),
                    rs.getObject("person_b", UUID.class),
                    rs.getString("status"),
                    rs.getObject("blocked_by", UUID.class),
                    rs.getTimestamp("connected_at").toInstant()
                )
        );
    }

    /**
     * Legt die bestätigte Verbindung an; besteht für das Paar schon ein Eintrag (zweite Instanz, gleichzeitiger zweiter
     * Vorgang), bleibt er unverändert. {@code true}, wenn neu angelegt.
     */
    public boolean insertConfirmed(UUID id, UUID first, UUID second, Instant now) {
        MapSqlParameterSource params = pair(first, second).addValue("id", id).addValue("now", Timestamp.from(now));
        return (
            jdbc.update(
                "insert into rival_connection (id, person_a, person_b, status, connected_at, created_at, updated_at) values (:id, :a, :b, 'confirmed', :now, :now, :now) on conflict (person_a, person_b) do nothing",
                params
            ) ==
            1
        );
    }

    /**
     * Sperrt die Kontrahentenprofile beider Personen in fester Reihenfolge bis zum Ende der Transaktion, damit die
     * erneute Prüfung der Höchstzahl nicht mit einem zweiten Vorgang derselben Person überlappt.
     */
    public void lockProfiles(Collection<UUID> persons) {
        jdbc.query("select id from rival_profile where id in (:ids) order by id for update", Map.of("ids", persons), (rs, i) -> rs.getObject(1, UUID.class));
    }

    /** Widerruf: bestätigte Verbindungen der Person enden, Sperren bleiben. */
    public int deleteConnected(UUID person) {
        return jdbc.update("delete from rival_connection where status = 'confirmed' and (person_a = :person or person_b = :person)", Map.of("person", person));
    }

    /** Kontolöschung: alle Einträge mit der Person, auch Sperren von ihr und gegen sie. */
    public int deleteAll(UUID person) {
        return jdbc.update("delete from rival_connection where person_a = :person or person_b = :person or blocked_by = :person", Map.of("person", person));
    }
}
