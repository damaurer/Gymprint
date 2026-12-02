package app.gymprint.rival.repository;

import app.gymprint.rival.repository.RivalEventStore.DeliveryStatus;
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
 * Reaktionsvorlagen und Reaktionen (#119, docs/02 §3.3 RivalReaction, ReactionTemplate, ADR 0092) über JDBC. Eine
 * Reaktion gehört der reagierenden Person ({@code owner_id}) und hängt an einer Mitteilung; der eindeutige Index auf
 * Mitteilung und Person hält „eine je Mitteilung“ auch bei zwei Instanzen. Inhalte gelangen nie in Logs.
 */
@Repository
public class RivalReactionStore {

    private final NamedParameterJdbcTemplate jdbc;

    public RivalReactionStore(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /** Eine Vorlage mit allen sechs Fassungen. */
    public record TemplateRow(
        UUID id,
        String occasion,
        int position,
        String emoji,
        boolean active,
        String deNeutral,
        String deFemale,
        String deMale,
        String enNeutral,
        String enFemale,
        String enMale
    ) {
        /** Text in Sprache ({@code de}, {@code en}) und Fassung ({@code neutral}, {@code female}, {@code male}). */
        public String text(String language, String variant) {
            boolean en = "en".equals(language);
            return switch (variant) {
                case "female" -> en ? enFemale : deFemale;
                case "male" -> en ? enMale : deMale;
                default -> en ? enNeutral : deNeutral;
            };
        }
    }

    /** Eine Reaktion mit der ausgelieferten Fassung und dem Text als Kopie. */
    public record ReactionRow(
        UUID id,
        UUID eventId,
        UUID ownerId,
        UUID templateId,
        String variant,
        String emoji,
        String textDe,
        String textEn,
        long version,
        DeliveryStatus status,
        Instant reactedAt
    ) {
        public String text(String language) {
            return "en".equals(language) ? textEn : textDe;
        }
    }

    private static final String TEMPLATE_COLUMNS = "id, occasion, position, emoji, active, de_neutral, de_female, de_male, en_neutral, en_female, en_male";
    private static final String REACTION_COLUMNS = "id, event_id, owner_id, template_id, variant, emoji, text_de, text_en, version, status, reacted_at";

    private static TemplateRow template(ResultSet rs) throws SQLException {
        return new TemplateRow(
            rs.getObject("id", UUID.class),
            rs.getString("occasion"),
            rs.getInt("position"),
            rs.getString("emoji"),
            rs.getBoolean("active"),
            rs.getString("de_neutral"),
            rs.getString("de_female"),
            rs.getString("de_male"),
            rs.getString("en_neutral"),
            rs.getString("en_female"),
            rs.getString("en_male")
        );
    }

    private static ReactionRow reaction(ResultSet rs) throws SQLException {
        return new ReactionRow(
            rs.getObject("id", UUID.class),
            rs.getObject("event_id", UUID.class),
            rs.getObject("owner_id", UUID.class),
            rs.getObject("template_id", UUID.class),
            rs.getString("variant"),
            rs.getString("emoji"),
            rs.getString("text_de"),
            rs.getString("text_en"),
            rs.getLong("version"),
            DeliveryStatus.parse(rs.getString("status")),
            rs.getTimestamp("reacted_at").toInstant()
        );
    }

    private static Timestamp ts(Instant instant) {
        return instant == null ? null : Timestamp.from(instant);
    }

    /** Aktive Vorlagen eines Anlasses in ihrer Reihenfolge. */
    public List<TemplateRow> activeTemplates(String occasion) {
        return jdbc.query(
            "select " + TEMPLATE_COLUMNS + " from rival_reaction_template where occasion = :occasion and active order by position, id",
            Map.of("occasion", occasion),
            (rs, i) -> template(rs)
        );
    }

    // --- Pflege der Vorlagen (Administration, #121)

    /** Vorlage mit Stand für die Administration. */
    public record AdminTemplateRow(TemplateRow template, long version, boolean used) {}

    /** Alle Vorlagen beider Anlässe in ihrer Reihenfolge, mit Stand und ob schon eine Reaktion sie nutzt. */
    public List<AdminTemplateRow> allTemplates() {
        return jdbc.query(
            "select " + TEMPLATE_COLUMNS + ", t.version, exists (select 1 from rival_reaction r where r.template_id = t.id) as used " +
            "from rival_reaction_template t order by case occasion when 'started' then 0 else 1 end, position, id",
            Map.of(),
            (rs, i) -> new AdminTemplateRow(template(rs), rs.getLong("version"), rs.getBoolean("used"))
        );
    }

    /** Neue Vorlage am Ende ihres Anlasses. */
    public void insertTemplate(TemplateRow t, Instant now) {
        jdbc.update(
            "insert into rival_reaction_template (id, occasion, position, emoji, active, de_neutral, de_female, de_male, en_neutral, en_female, en_male, version, created_at, updated_at) " +
            "values (:id, :occasion, coalesce((select max(position) from rival_reaction_template where occasion = :occasion), 0) + 1, :emoji, :active, " +
            ":deNeutral, :deFemale, :deMale, :enNeutral, :enFemale, :enMale, 0, :now, :now)",
            texts(t).addValue("id", t.id()).addValue("occasion", t.occasion()).addValue("now", ts(now))
        );
    }

    /** Ändert Emoji, Schalter und Texte, nur wenn {@code version} noch gilt; {@code false} sonst. */
    public boolean updateTemplate(TemplateRow t, long version, Instant now) {
        return (
            jdbc.update(
                "update rival_reaction_template set emoji = :emoji, active = :active, de_neutral = :deNeutral, de_female = :deFemale, de_male = :deMale, " +
                "en_neutral = :enNeutral, en_female = :enFemale, en_male = :enMale, version = version + 1, updated_at = :now where id = :id and version = :version",
                texts(t).addValue("id", t.id()).addValue("version", version).addValue("now", ts(now))
            ) ==
            1
        );
    }

    private static MapSqlParameterSource texts(TemplateRow t) {
        return new MapSqlParameterSource("emoji", t.emoji())
            .addValue("active", t.active())
            .addValue("deNeutral", t.deNeutral())
            .addValue("deFemale", t.deFemale())
            .addValue("deMale", t.deMale())
            .addValue("enNeutral", t.enNeutral())
            .addValue("enFemale", t.enFemale())
            .addValue("enMale", t.enMale());
    }

    /** Vorlagen eines Anlasses in der neuen Reihenfolge, gesperrt (gegen gleichzeitiges Sortieren). */
    public List<UUID> lockOccasion(String occasion) {
        return jdbc.queryForList(
            "select id from rival_reaction_template where occasion = :occasion order by position, id for update",
            Map.of("occasion", occasion),
            UUID.class
        );
    }

    public void changePosition(UUID id, int position, Instant now) {
        jdbc.update(
            "update rival_reaction_template set position = :position, updated_at = :now where id = :id",
            new MapSqlParameterSource("id", id).addValue("position", position).addValue("now", ts(now))
        );
    }

    /** Aktive Vorlagen des Anlasses ohne {@code except}. */
    public int countActive(String occasion, UUID except) {
        Integer count = jdbc.queryForObject(
            "select count(*) from rival_reaction_template where occasion = :occasion and active and id <> :except",
            new MapSqlParameterSource("occasion", occasion).addValue("except", except),
            Integer.class
        );
        return count == null ? 0 : count;
    }

    /** Hat schon eine Reaktion diese Vorlage genutzt? Dann bleibt sie (FA-RIVAL-14). */
    public boolean templateUsed(UUID id) {
        Boolean used = jdbc.queryForObject("select exists (select 1 from rival_reaction where template_id = :id)", Map.of("id", id), Boolean.class);
        return Boolean.TRUE.equals(used);
    }

    public void deleteTemplate(UUID id) {
        jdbc.update("delete from rival_reaction_template where id = :id", Map.of("id", id));
    }

    /** Gesendete Reaktionen je Person seit {@code since} ab {@code threshold} (nächtliche Erkennung, #121). */
    public Map<UUID, Integer> heavySenders(Instant since, int threshold) {
        Map<UUID, Integer> result = new java.util.LinkedHashMap<>();
        jdbc.query(
            "select owner_id, count(*) as n from rival_reaction_send where sent_at >= :since group by owner_id having count(*) >= :threshold order by n desc",
            new MapSqlParameterSource("since", ts(since)).addValue("threshold", threshold),
            rs -> {
                result.put(rs.getObject("owner_id", UUID.class), rs.getInt("n"));
            }
        );
        return result;
    }

    /** Eine Vorlage, auch inaktiv. */
    public Optional<TemplateRow> template(UUID id) {
        return jdbc.query("select " + TEMPLATE_COLUMNS + " from rival_reaction_template where id = :id", Map.of("id", id), (rs, i) -> template(rs)).stream().findFirst();
    }

    /** Reaktion der Person auf die Mitteilung, gesperrt bis zum Ende der Transaktion. */
    public Optional<ReactionRow> lock(UUID eventId, UUID ownerId) {
        return jdbc
            .query(
                "select " + REACTION_COLUMNS + " from rival_reaction where event_id = :event and owner_id = :owner for update",
                new MapSqlParameterSource("event", eventId).addValue("owner", ownerId),
                (rs, i) -> reaction(rs)
            )
            .stream()
            .findFirst();
    }

    public Optional<ReactionRow> find(UUID eventId, UUID ownerId) {
        return jdbc
            .query(
                "select " + REACTION_COLUMNS + " from rival_reaction where event_id = :event and owner_id = :owner",
                new MapSqlParameterSource("event", eventId).addValue("owner", ownerId),
                (rs, i) -> reaction(rs)
            )
            .stream()
            .findFirst();
    }

    public Optional<ReactionRow> findById(UUID id) {
        return jdbc.query("select " + REACTION_COLUMNS + " from rival_reaction where id = :id", Map.of("id", id), (rs, i) -> reaction(rs)).stream().findFirst();
    }

    /**
     * Setzt die Reaktion (neu oder ersetzt) mit Zustand {@code status}; liefert die gespeicherte Zeile. Der eindeutige
     * Index macht gleichzeitige Erstreaktionen zu einer Änderung.
     */
    public ReactionRow upsert(UUID eventId, UUID ownerId, TemplateRow template, String variant, DeliveryStatus status, Instant now) {
        return jdbc.queryForObject(
            "insert into rival_reaction (id, event_id, owner_id, template_id, variant, emoji, text_de, text_en, version, status, reacted_at, created_at) " +
                "values (:id, :event, :owner, :template, :variant, :emoji, :de, :en, 1, :status, :now, :now) " +
                "on conflict (event_id, owner_id) do update set template_id = excluded.template_id, variant = excluded.variant, emoji = excluded.emoji, " +
                "text_de = excluded.text_de, text_en = excluded.text_en, version = rival_reaction.version + 1, status = excluded.status, " +
                "reacted_at = excluded.reacted_at, claimed_at = null, sent_at = null returning " +
                REACTION_COLUMNS,
            new MapSqlParameterSource("id", UUID.randomUUID())
                .addValue("event", eventId)
                .addValue("owner", ownerId)
                .addValue("template", template.id())
                .addValue("variant", variant)
                .addValue("emoji", template.emoji())
                .addValue("de", template.text("de", variant))
                .addValue("en", template.text("en", variant))
                .addValue("status", status.wire())
                .addValue("now", ts(now)),
            (rs, i) -> reaction(rs)
        );
    }

    public void delete(UUID id) {
        jdbc.update("delete from rival_reaction where id = :id", Map.of("id", id));
    }

    /** Reaktionen der Person in einer Reihenfolge, die über Seiten stabil bleibt (Erstbefüllung, Export). */
    public List<ReactionRow> own(UUID ownerId) {
        return jdbc.query("select " + REACTION_COLUMNS + " from rival_reaction where owner_id = :owner order by reacted_at, id", Map.of("owner", ownerId), (rs, i) -> reaction(rs));
    }

    public long countOwn(UUID ownerId) {
        Long count = jdbc.queryForObject("select count(*) from rival_reaction where owner_id = :owner", Map.of("owner", ownerId), Long.class);
        return count == null ? 0 : count;
    }

    /** Reaktionen, die beim Löschen dieser Mitteilungen mit verschwinden: ID der Mitteilung je reagierender Person. */
    public List<ReactionRow> onEventsOf(UUID eventOwnerId) {
        return jdbc.query(
            "select r.id, r.event_id, r.owner_id, r.template_id, r.variant, r.emoji, r.text_de, r.text_en, r.version, r.status, r.reacted_at " +
                "from rival_reaction r join rival_event e on e.id = r.event_id where e.owner_id = :owner",
            Map.of("owner", eventOwnerId),
            (rs, i) -> reaction(rs)
        );
    }

    /** Widerruf und Kontolöschung: eigene Reaktionen (Reaktionen auf eigene Mitteilungen gehen mit diesen). */
    public void deleteAll(UUID ownerId) {
        jdbc.update("delete from rival_reaction where owner_id = :owner", Map.of("owner", ownerId));
        jdbc.update("delete from rival_reaction_send where owner_id = :owner", Map.of("owner", ownerId));
    }

    /** Reaktionen auf diese Mitteilungen, älteste zuerst (Verlauf: wer auf eine eigene Mitteilung reagiert hat). */
    public List<ReactionRow> onEvents(java.util.Collection<UUID> eventIds) {
        if (eventIds.isEmpty()) {
            return List.of();
        }
        return jdbc.query(
            "select " + REACTION_COLUMNS + " from rival_reaction where event_id in (:events) order by reacted_at, id",
            Map.of("events", eventIds),
            (rs, i) -> reaction(rs)
        );
    }

    /** Reaktionen zwischen beiden: der einen Person auf Mitteilungen der anderen, in beide Richtungen (#120). */
    public List<ReactionRow> between(UUID first, UUID second) {
        return jdbc.query(
            "select r.id, r.event_id, r.owner_id, r.template_id, r.variant, r.emoji, r.text_de, r.text_en, r.version, r.status, r.reacted_at " +
                "from rival_reaction r join rival_event e on e.id = r.event_id where (r.owner_id = :first and e.owner_id = :second) or (r.owner_id = :second and e.owner_id = :first)",
            new MapSqlParameterSource("first", first).addValue("second", second),
            (rs, i) -> reaction(rs)
        );
    }

    /** Reaktionen auf Mitteilungen der Person seit {@code since} von verbundenen Kontrahenten (für „ungelesen“). */
    public List<Instant> receivedTimes(UUID eventOwnerId, Instant since, int limit) {
        return jdbc.queryForList(
            "select r.reacted_at from rival_reaction r join rival_event e on e.id = r.event_id where e.owner_id = :owner and r.reacted_at >= :since " +
                "and exists (select 1 from rival_connection c where c.status = 'confirmed' and ((c.person_a = :owner and c.person_b = r.owner_id) or (c.person_b = :owner and c.person_a = r.owner_id))) " +
                "order by r.reacted_at desc limit :limit",
            new MapSqlParameterSource("owner", eventOwnerId).addValue("since", ts(since)).addValue("limit", limit),
            Timestamp.class
        )
            .stream()
            .map(Timestamp::toInstant)
            .toList();
    }

    // --- Versand

    /** Übernimmt offene Reaktionen zum Senden (Status {@code sending}); mit {@code id} nur diese. */
    public List<ReactionRow> claimPending(UUID id, int limit, Instant now) {
        String filter = id == null ? "" : " and id = :id";
        return jdbc.query(
            "update rival_reaction set status = 'sending', claimed_at = :now where id in (select id from rival_reaction where status = 'pending'" +
                filter +
                " order by reacted_at limit :limit for update skip locked) returning " +
                REACTION_COLUMNS,
            new MapSqlParameterSource("limit", limit).addValue("id", id).addValue("now", ts(now)),
            (rs, i) -> reaction(rs)
        );
    }

    /**
     * Ergebnis des Sendens; nur, solange die Reaktion in genau dieser Fassung sendet (eine Änderung dazwischen setzt
     * sie neu auf offen und wird selbst gesendet).
     */
    public void finish(UUID id, long version, DeliveryStatus status, Instant sentAt) {
        jdbc.update(
            "update rival_reaction set status = :status, sent_at = :sent where id = :id and version = :version and status = 'sending'",
            new MapSqlParameterSource("id", id).addValue("version", version).addValue("status", status.wire()).addValue("sent", ts(sentAt))
        );
    }

    public int failStuck(Instant before) {
        return jdbc.update("update rival_reaction set status = 'failed' where status = 'sending' and claimed_at < :before", Map.of("before", Timestamp.from(before)));
    }

    // --- Grenze je Stunde

    /** Gesendete Reaktionen der Person seit {@code since}, älteste zuerst. */
    public List<Instant> sendsSince(UUID ownerId, Instant since) {
        return jdbc.queryForList(
            "select sent_at from rival_reaction_send where owner_id = :owner and sent_at >= :since order by sent_at",
            new MapSqlParameterSource("owner", ownerId).addValue("since", ts(since)),
            Timestamp.class
        )
            .stream()
            .map(Timestamp::toInstant)
            .toList();
    }

    /** Merkt ein Senden und räumt ältere Einträge der Person ab. */
    public void recordSend(UUID ownerId, Instant now, Instant forgetBefore) {
        jdbc.update("delete from rival_reaction_send where owner_id = :owner and sent_at < :before", new MapSqlParameterSource("owner", ownerId).addValue("before", ts(forgetBefore)));
        jdbc.update("insert into rival_reaction_send (id, owner_id, sent_at) values (:id, :owner, :now)", new MapSqlParameterSource("id", UUID.randomUUID()).addValue("owner", ownerId).addValue("now", ts(now)));
    }

    /** Wie {@link RivalEventStore#archiveDeliveriesBefore}: Zustellprotokoll der Reaktionen vor {@code before} verwerfen. */
    public int archiveBefore(Instant before, int limit) {
        return jdbc.update(
            "update rival_reaction set status = 'archived', claimed_at = null, sent_at = null where ctid = any(array(select ctid from rival_reaction where status <> 'archived' and reacted_at < :before limit :limit))",
            Map.of("before", Timestamp.from(before), "limit", limit)
        );
    }

    /** Reaktionen auf Mitteilungen vor {@code before}; sie gehen mit ihren Mitteilungen (Kaskade). */
    public int countOnEventsBefore(Instant before) {
        Integer count = jdbc.queryForObject(
            "select count(*) from rival_reaction r join rival_event e on e.id = r.event_id where e.created_at < :before",
            Map.of("before", Timestamp.from(before)),
            Integer.class
        );
        return count == null ? 0 : count;
    }

    /** Nächtliche Bereinigung der Zeitpunkte. */
    public int deleteSendsBefore(Instant before, int limit) {
        return jdbc.update(
            "delete from rival_reaction_send where ctid = any(array(select ctid from rival_reaction_send where sent_at < :before limit :limit))",
            Map.of("before", Timestamp.from(before), "limit", limit)
        );
    }
}
