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
     * Wie {@link #listConnected}, hält die Verbindungen aber bis zum Ende der Transaktion mit {@code for share}: Wer
     * Zustellungen anlegt, wartet so auf ein gleichzeitiges Beenden oder Blockieren (und sieht danach die Verbindung
     * nicht mehr), statt nach dessen Löschen noch eine Zustellung anzulegen (FA-RIVAL-18, Abnahmekriterium 30).
     */
    public List<ConnectionRow> listConnectedShared(UUID person) {
        return jdbc.query(
            "select id, person_a, person_b, status, blocked_by, connected_at from rival_connection where status = 'confirmed' and (person_a = :person or person_b = :person) order by connected_at, id for share",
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

    /** Besteht die bestätigte Verbindung? Hält sie wie {@link #listConnectedShared} bis zum Ende der Transaktion. */
    public boolean connectedShared(UUID person, UUID other) {
        return !jdbc.queryForList("select 1 from rival_connection where person_a = :a and person_b = :b and status = 'confirmed' for share", pair(person, other), Integer.class).isEmpty();
    }

    /**
     * Sperrt die Verbindung beider für Beenden und Blockieren ({@code for update}): gleichzeitige Zustellungen und
     * Reaktionen warten, bis die Verbindung weg ist. {@code true}, wenn sie bestätigt ist.
     */
    public boolean lockConfirmed(UUID person, UUID other) {
        return !jdbc.queryForList("select 1 from rival_connection where person_a = :a and person_b = :b and status = 'confirmed' for update", pair(person, other), Integer.class).isEmpty();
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

    // --- Übersicht (#120)

    /** Eine bestätigte Verbindung aus Sicht einer Person: die andere Seite, Beginn, eigene Stummschaltung, Stand. */
    public record ContactRow(UUID other, Instant connectedAt, boolean muted, Instant updatedAt) {}

    /** Bestätigte Verbindungen der Person aus ihrer Sicht. */
    public List<ContactRow> contacts(UUID person) {
        return jdbc.query(
            "select case when person_a = :person then person_b else person_a end as other, connected_at, " +
                "case when person_a = :person then muted_by_a else muted_by_b end as muted, updated_at " +
                "from rival_connection where status = 'confirmed' and (person_a = :person or person_b = :person) order by connected_at, id",
            Map.of("person", person),
            (rs, i) -> new ContactRow(rs.getObject("other", UUID.class), rs.getTimestamp("connected_at").toInstant(), rs.getBoolean("muted"), rs.getTimestamp("updated_at").toInstant())
        );
    }

    /** Eine bestätigte Verbindung aus Sicht der Person; leer ohne. */
    public Optional<ContactRow> contact(UUID person, UUID other) {
        return contacts(person).stream().filter(row -> row.other().equals(other)).findFirst();
    }

    /**
     * Stummschaltung der Person für die andere Seite (FA-RIVAL-17); die andere Seite erfährt nichts. Liefert den neuen
     * Stand ({@code updated_at}) oder leer ohne bestätigte Verbindung. {@code updated_at} steigt immer, auch bei gleicher Uhr.
     */
    public Optional<Instant> setMuted(UUID person, UUID other, boolean muted, Instant now) {
        UUID[] ordered = order(person, other);
        String column = ordered[0].equals(person) ? "muted_by_a" : "muted_by_b";
        return jdbc
            .queryForList(
                "update rival_connection set " +
                    column +
                    " = :muted, updated_at = greatest(:now, updated_at + interval '1 millisecond') where person_a = :a and person_b = :b and status = 'confirmed' returning updated_at",
                pair(person, other).addValue("muted", muted).addValue("now", Timestamp.from(now)),
                Timestamp.class
            )
            .stream()
            .findFirst()
            .map(Timestamp::toInstant);
    }

    /** Beendet eine bestätigte Verbindung (FA-RIVAL-18); {@code true}, wenn es eine gab. Sperren bleiben. */
    public boolean deleteConfirmed(UUID person, UUID other) {
        return jdbc.update("delete from rival_connection where person_a = :a and person_b = :b and status = 'confirmed'", pair(person, other)) == 1;
    }

    /**
     * Macht aus der bestätigten Verbindung eine Sperre durch {@code person} (ohne Stummschaltung, ohne Verlauf);
     * {@code true}, wenn es eine bestätigte Verbindung gab.
     */
    public boolean block(UUID person, UUID other, Instant now) {
        return (
            jdbc.update(
                "update rival_connection set status = 'blocked', blocked_by = :person, muted_by_a = false, muted_by_b = false, updated_at = :now where person_a = :a and person_b = :b and status = 'confirmed'",
                pair(person, other).addValue("person", person).addValue("now", Timestamp.from(now))
            ) ==
            1
        );
    }

    /** Hebt eine eigene Sperre auf; {@code true}, wenn es sie gab. Fremde Sperren bleiben. */
    public boolean unblock(UUID person, UUID other) {
        return (
            jdbc.update("delete from rival_connection where person_a = :a and person_b = :b and status = 'blocked' and blocked_by = :person", pair(person, other).addValue("person", person)) ==
            1
        );
    }

    /** Eine Sperre durch die Person: die gesperrte Person und seit wann. */
    public record BlockRow(UUID other, Instant blockedAt) {}

    /** Von der Person gesperrte, neueste zuerst. */
    public List<BlockRow> listBlockedBy(UUID person) {
        return jdbc.query(
            "select case when person_a = :person then person_b else person_a end as other, updated_at from rival_connection where status = 'blocked' and blocked_by = :person order by updated_at desc, id",
            Map.of("person", person),
            (rs, i) -> new BlockRow(rs.getObject("other", UUID.class), rs.getTimestamp("updated_at").toInstant())
        );
    }
}
