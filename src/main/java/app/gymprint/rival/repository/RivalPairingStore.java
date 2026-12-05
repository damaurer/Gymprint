package app.gymprint.rival.repository;

import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Repository;

/**
 * Anzeigen, Token und Fehlversuche der Kopplung (#116, docs/02 §3.3 RivalPairingToken, §3.8a). Werte stehen nur als
 * Prüfsumme hier; ein eingelöstes Token ist der Vorgang mit Frist und Bestätigungen beider Seiten. Jede Abfrage nennt die
 * Person (zeigend oder scannend), nur das Einlösen sucht über die Prüfsumme.
 */
@Repository
public class RivalPairingStore {

    public static final String QR = "qr";
    public static final String CODE = "code";
    public static final String CONNECTED = "connected";
    public static final String NOT_CONNECTED = "not_connected";

    private final NamedParameterJdbcTemplate jdbc;

    public RivalPairingStore(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public record DisplayRow(UUID id, UUID ownerId, Instant startedAt, Instant endsAt) {}

    /** Token oder, nach dem Einlösen, Vorgang. */
    public record TokenRow(
        UUID id,
        UUID ownerId,
        UUID displayId,
        String kind,
        Instant expiresAt,
        Instant redeemedAt,
        UUID scannerId,
        Instant confirmDeadline,
        Instant ownerConfirmedAt,
        Instant scannerConfirmedAt,
        String outcome
    ) {
        public boolean isParty(UUID person) {
            return person.equals(ownerId) || person.equals(scannerId);
        }

        public UUID other(UUID person) {
            return person.equals(ownerId) ? scannerId : ownerId;
        }

        public boolean confirmedBy(UUID person) {
            return person.equals(ownerId) ? ownerConfirmedAt != null : scannerConfirmedAt != null;
        }
    }

    private static final String TOKEN_COLUMNS =
        "id, owner_id, display_id, kind, expires_at, redeemed_at, scanner_id, confirm_deadline, owner_confirmed_at, scanner_confirmed_at, outcome";

    private static Instant instant(ResultSet rs, String column) throws SQLException {
        Timestamp value = rs.getTimestamp(column);
        return value == null ? null : value.toInstant();
    }

    private static TokenRow token(ResultSet rs, int i) throws SQLException {
        return new TokenRow(
            rs.getObject("id", UUID.class),
            rs.getObject("owner_id", UUID.class),
            rs.getObject("display_id", UUID.class),
            rs.getString("kind"),
            instant(rs, "expires_at"),
            instant(rs, "redeemed_at"),
            rs.getObject("scanner_id", UUID.class),
            instant(rs, "confirm_deadline"),
            instant(rs, "owner_confirmed_at"),
            instant(rs, "scanner_confirmed_at"),
            rs.getString("outcome")
        );
    }

    // --- Anzeigen

    public void insertDisplay(UUID id, UUID ownerId, Instant startedAt, Instant endsAt) {
        jdbc.update(
            "insert into rival_pairing_display (id, owner_id, started_at, ends_at) values (:id, :owner, :started, :ends)",
            new MapSqlParameterSource("id", id).addValue("owner", ownerId).addValue("started", Timestamp.from(startedAt)).addValue("ends", Timestamp.from(endsAt))
        );
    }

    /** Die Anzeige der Person, gesperrt bis zum Ende der Transaktion (Wechsel des Tokens nacheinander). */
    public Optional<DisplayRow> lockDisplay(UUID id, UUID ownerId) {
        return jdbc
            .query(
                "select id, owner_id, started_at, ends_at from rival_pairing_display where id = :id and owner_id = :owner for update",
                Map.of("id", id, "owner", ownerId),
                (rs, i) -> new DisplayRow(rs.getObject("id", UUID.class), rs.getObject("owner_id", UUID.class), instant(rs, "started_at"), instant(rs, "ends_at"))
            )
            .stream()
            .findFirst();
    }

    /** Anzeigen seit {@code since}, ältere zuerst (Ratenbegrenzung). */
    public List<Instant> displayStartsSince(UUID ownerId, Instant since) {
        return jdbc.query(
            "select started_at from rival_pairing_display where owner_id = :owner and started_at > :since order by started_at",
            new MapSqlParameterSource("owner", ownerId).addValue("since", Timestamp.from(since)),
            (rs, i) -> instant(rs, "started_at")
        );
    }

    /** Beendet alle laufenden Anzeigen der Person: Es entstehen keine Token mehr. */
    public void endDisplays(UUID ownerId, Instant now) {
        jdbc.update(
            "update rival_pairing_display set ends_at = :now where owner_id = :owner and ends_at > :now",
            new MapSqlParameterSource("owner", ownerId).addValue("now", Timestamp.from(now))
        );
    }

    // --- Token

    public void insertToken(UUID id, UUID ownerId, UUID displayId, String kind, String valueHash, Instant expiresAt, Instant now) {
        jdbc.update(
            "insert into rival_pairing_token (id, owner_id, display_id, kind, value_hash, expires_at, created_at) values (:id, :owner, :display, :kind, :hash, :expires, :now)",
            new MapSqlParameterSource("id", id)
                .addValue("owner", ownerId)
                .addValue("display", displayId)
                .addValue("kind", kind)
                .addValue("hash", valueHash)
                .addValue("expires", Timestamp.from(expiresAt))
                .addValue("now", Timestamp.from(now))
        );
    }

    /** Offene (nicht eingelöste, gültige) Token einer Art der Person, neueste zuerst. */
    public List<TokenRow> openTokens(UUID ownerId, String kind, Instant now) {
        return jdbc.query(
            "select " + TOKEN_COLUMNS + " from rival_pairing_token where owner_id = :owner and kind = :kind and redeemed_at is null and expires_at > :now order by expires_at desc, id",
            new MapSqlParameterSource("owner", ownerId).addValue("kind", kind).addValue("now", Timestamp.from(now)),
            RivalPairingStore::token
        );
    }

    /** Entfernt nicht eingelöste Token der Person bis auf die genannten. */
    public int deleteOpenTokens(UUID ownerId, String kind, List<UUID> keep) {
        MapSqlParameterSource params = new MapSqlParameterSource("owner", ownerId).addValue("kind", kind);
        if (keep.isEmpty()) {
            return jdbc.update("delete from rival_pairing_token where owner_id = :owner and kind = :kind and redeemed_at is null", params);
        }
        return jdbc.update("delete from rival_pairing_token where owner_id = :owner and kind = :kind and redeemed_at is null and id not in (:keep)", params.addValue("keep", keep));
    }

    /** Alle nicht eingelösten Token der Person (nach dem Einlösen eines davon). */
    public int deleteAllOpenTokens(UUID ownerId) {
        return jdbc.update("delete from rival_pairing_token where owner_id = :owner and redeemed_at is null", Map.of("owner", ownerId));
    }

    /**
     * Gültige, nicht eingelöste Token mit dieser Prüfsumme, ungesperrt. Gesperrt wird danach erst die Anzeige, dann das
     * Token ({@link #lockRedeemable(UUID, Instant)}), in derselben Reihenfolge wie beim Wechsel und Beenden der Anzeige.
     */
    public List<TokenRow> findRedeemable(String kind, String valueHash, Instant now) {
        return jdbc.query(
            "select " + TOKEN_COLUMNS + " from rival_pairing_token where kind = :kind and value_hash = :hash and redeemed_at is null and expires_at > :now order by id",
            new MapSqlParameterSource("kind", kind).addValue("hash", valueHash).addValue("now", Timestamp.from(now)),
            RivalPairingStore::token
        );
    }

    /** Das Token, wenn es noch gültig und nicht eingelöst ist; gesperrt bis zum Ende der Transaktion. */
    public Optional<TokenRow> lockRedeemable(UUID id, Instant now) {
        return jdbc
            .query(
                "select " + TOKEN_COLUMNS + " from rival_pairing_token where id = :id and redeemed_at is null and expires_at > :now for update",
                new MapSqlParameterSource("id", id).addValue("now", Timestamp.from(now)),
                RivalPairingStore::token
            )
            .stream()
            .findFirst();
    }

    public void redeem(UUID id, UUID scannerId, Instant now, Instant deadline) {
        jdbc.update(
            "update rival_pairing_token set redeemed_at = :now, scanner_id = :scanner, confirm_deadline = :deadline where id = :id",
            new MapSqlParameterSource("id", id).addValue("scanner", scannerId).addValue("now", Timestamp.from(now)).addValue("deadline", Timestamp.from(deadline))
        );
    }

    /** Ein Vorgang, an dem die Person beteiligt ist; gesperrt, damit beide Bestätigungen nacheinander laufen. */
    public Optional<TokenRow> lockPairing(UUID id, UUID person) {
        return jdbc
            .query(
                "select " + TOKEN_COLUMNS + " from rival_pairing_token where id = :id and redeemed_at is not null and (owner_id = :person or scanner_id = :person) for update",
                Map.of("id", id, "person", person),
                RivalPairingStore::token
            )
            .stream()
            .findFirst();
    }

    public Optional<TokenRow> findPairing(UUID id, UUID person) {
        return jdbc
            .query(
                "select " + TOKEN_COLUMNS + " from rival_pairing_token where id = :id and redeemed_at is not null and (owner_id = :person or scanner_id = :person)",
                Map.of("id", id, "person", person),
                RivalPairingStore::token
            )
            .stream()
            .findFirst();
    }

    /** Offene Vorgänge (eingelöst, noch ohne Ausgang), an denen die Person beteiligt ist (Widerruf, Kontolöschung). */
    public List<TokenRow> openPairings(UUID person) {
        return jdbc.query(
            "select " + TOKEN_COLUMNS + " from rival_pairing_token where redeemed_at is not null and outcome is null and (owner_id = :person or scanner_id = :person) order by id",
            Map.of("person", person),
            RivalPairingStore::token
        );
    }

    /** Offener Vorgang nach der Frist (Ablauf ohne Bestätigung beider Seiten); gesperrt. */
    public Optional<TokenRow> lockExpired(UUID id, Instant now) {
        return jdbc
            .query(
                "select " + TOKEN_COLUMNS + " from rival_pairing_token where id = :id and redeemed_at is not null and outcome is null and confirm_deadline <= :now for update",
                new MapSqlParameterSource("id", id).addValue("now", Timestamp.from(now)),
                RivalPairingStore::token
            )
            .stream()
            .findFirst();
    }

    public void confirm(UUID id, boolean owner, Instant now) {
        jdbc.update(
            "update rival_pairing_token set " + (owner ? "owner_confirmed_at" : "scanner_confirmed_at") + " = :now where id = :id",
            new MapSqlParameterSource("id", id).addValue("now", Timestamp.from(now))
        );
    }

    public void finish(UUID id, String outcome) {
        jdbc.update("update rival_pairing_token set outcome = :outcome where id = :id and outcome is null", Map.of("id", id, "outcome", outcome));
    }

    // --- Fehlversuche

    public void insertFailure(UUID ownerId, Instant now) {
        jdbc.update(
            "insert into rival_pairing_failure (id, owner_id, failed_at) values (:id, :owner, :now)",
            new MapSqlParameterSource("id", UUID.randomUUID()).addValue("owner", ownerId).addValue("now", Timestamp.from(now))
        );
    }

    /** Fehlversuche seit {@code since}, ältere zuerst. */
    public List<Instant> failuresSince(UUID ownerId, Instant since) {
        return jdbc.query(
            "select failed_at from rival_pairing_failure where owner_id = :owner and failed_at > :since order by failed_at",
            new MapSqlParameterSource("owner", ownerId).addValue("since", Timestamp.from(since)),
            (rs, i) -> instant(rs, "failed_at")
        );
    }

    // --- Aufräumen und Löschen

    /**
     * Stündlich: abgelaufene und verbrauchte Token und Vorgänge nach der Frist, Anzeigen älter als {@code displaysBefore}
     * (samt ihren Token) und Fehlversuche älter als {@code failuresBefore}.
     */
    public int purge(Instant now, Instant displaysBefore, Instant failuresBefore) {
        MapSqlParameterSource params = new MapSqlParameterSource("now", Timestamp.from(now))
            .addValue("displays", Timestamp.from(displaysBefore))
            .addValue("failures", Timestamp.from(failuresBefore));
        int tokens = jdbc.update(
            "delete from rival_pairing_token where (redeemed_at is null and expires_at <= :now) or (redeemed_at is not null and confirm_deadline <= :now)",
            params
        );
        int displays = jdbc.update("delete from rival_pairing_display where started_at <= :displays and ends_at <= :now", params);
        int failures = jdbc.update("delete from rival_pairing_failure where failed_at <= :failures", params);
        return tokens + displays + failures;
    }

    /**
     * Widerruf und Kontolöschung: alle Token und Vorgänge, an denen die Person beteiligt ist. Anzeigen und Fehlversuche
     * zählen für die Ratenbegrenzung und bleiben beim Widerruf bis zum Aufräumen ({@code withLimits = false}).
     */
    public void deleteAll(UUID person, boolean withLimits) {
        Map<String, UUID> params = Map.of("person", person);
        jdbc.update("delete from rival_pairing_token where owner_id = :person or scanner_id = :person", params);
        if (withLimits) {
            jdbc.update("delete from rival_pairing_display where owner_id = :person", params);
            jdbc.update("delete from rival_pairing_failure where owner_id = :person", params);
        }
    }
}
