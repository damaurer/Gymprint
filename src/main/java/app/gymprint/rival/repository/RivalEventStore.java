package app.gymprint.rival.repository;

import java.math.BigDecimal;
import java.sql.ResultSet;
import java.sql.SQLException;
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
 * Mitteilungen, ihre Bestleistungen und Zustellungen (#118, docs/02 §3.3 RivalEvent, RivalDelivery, ADR 0091) über
 * JDBC: Zustellungen gehören dem Empfänger, Mitteilungen dem Absender, beide werden gemeinsam gelesen. Eindeutige
 * Indizes verhindern doppelte Starts, doppelte Bestleistungen und doppelte Zustellungen, auch bei zwei Instanzen.
 * Inhalte gelangen nie in Logs.
 */
@Repository
public class RivalEventStore {

    public static final String STARTED = "started";
    public static final String RECORD = "record";
    public static final String COLLECTING = "collecting";
    public static final String PUBLISHED = "published";

    /** Zustand einer Zustellung (docs/02 §3.3 RivalDelivery). */
    public enum DeliveryStatus {
        /** Push steht aus. */
        PENDING,
        /** Ein Lauf sendet gerade (gegen Doppelversand bei zwei Instanzen). */
        SENDING,
        /** Mindestens ein Gerät hat die Nachricht. */
        SENT,
        /** Ruhezeit des Empfängers: nur Verlauf. */
        QUIET,
        /** Der Empfänger hat den Absender stummgeschaltet: nur Verlauf. */
        MUTED,
        /** Nur Verlauf: nachgemeldet, mehr als drei Bestleistungen oder kein Gerät. */
        OVERVIEW,
        /** Kein Gerät hat die Nachricht angenommen. */
        FAILED,
        /** Zustellprotokoll nach der Frist verworfen (#122); steht nur noch im Verlauf. */
        ARCHIVED;

        public String wire() {
            return name().toLowerCase(java.util.Locale.ROOT);
        }

        static DeliveryStatus parse(String value) {
            return valueOf(value.toUpperCase(java.util.Locale.ROOT));
        }
    }

    private final NamedParameterJdbcTemplate jdbc;

    public RivalEventStore(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /** Eine Mitteilung; {@code data} nur beim Start (Bezeichnung, Übungszahl). */
    public record EventRow(
        UUID id,
        UUID ownerId,
        String kind,
        UUID workoutId,
        Instant occurredAt,
        String data,
        boolean late,
        String status,
        Instant createdAt,
        Instant publishedAt
    ) {}

    /** Eine Bestleistung einer Mitteilung; {@code value} leer, wenn der Absender Werte nicht teilt. */
    public record RecordRow(
        UUID setId,
        String kind,
        UUID exerciseId,
        String exerciseName,
        Integer reps,
        BigDecimal value,
        String unit,
        Instant achievedAt
    ) {}

    /** Eine Zustellung, wie der Versand sie braucht. */
    public record DeliveryRow(UUID id, UUID eventId, UUID recipientId, DeliveryStatus status) {}

    private static final String EVENT_COLUMNS = "e.id, e.owner_id, e.kind, e.workout_id, e.occurred_at, e.data, e.late, e.status, e.created_at, e.published_at";

    private static EventRow event(ResultSet rs) throws SQLException {
        Timestamp published = rs.getTimestamp("published_at");
        return new EventRow(
            rs.getObject("id", UUID.class),
            rs.getObject("owner_id", UUID.class),
            rs.getString("kind"),
            rs.getObject("workout_id", UUID.class),
            rs.getTimestamp("occurred_at").toInstant(),
            rs.getString("data"),
            rs.getBoolean("late"),
            rs.getString("status"),
            rs.getTimestamp("created_at").toInstant(),
            published == null ? null : published.toInstant()
        );
    }

    private static Timestamp ts(Instant instant) {
        return instant == null ? null : Timestamp.from(instant);
    }

    /** Startmitteilung, sofort veröffentlicht; {@code false}, wenn es für das Training schon eine gibt (FR-34). */
    public boolean insertStarted(UUID id, UUID ownerId, UUID workoutId, Instant occurredAt, String data, boolean late, Instant now) {
        return (
            jdbc.update(
                "insert into rival_event (id, owner_id, kind, workout_id, occurred_at, data, late, status, published_at, created_at) values (:id, :owner, 'started', :workout, :occurred, :data, :late, 'published', :now, :now) on conflict (owner_id, workout_id) where kind = 'started' do nothing",
                new MapSqlParameterSource("id", id)
                    .addValue("owner", ownerId)
                    .addValue("workout", workoutId)
                    .addValue("occurred", ts(occurredAt))
                    .addValue("data", data)
                    .addValue("late", late)
                    .addValue("now", ts(now))
            ) ==
            1
        );
    }

    /** Sammelnde Bestleistungsmitteilung des Trainings, gesperrt bis zum Ende der Transaktion. */
    public Optional<UUID> lockCollecting(UUID ownerId, UUID workoutId) {
        return jdbc
            .queryForList(
                "select id from rival_event where owner_id = :owner and workout_id = :workout and status = 'collecting' for update",
                new MapSqlParameterSource("owner", ownerId).addValue("workout", workoutId),
                UUID.class
            )
            .stream()
            .findFirst();
    }

    /** Legt eine sammelnde Mitteilung an; gibt es schon eine (zweite Instanz), deren ID. */
    public UUID insertCollecting(UUID id, UUID ownerId, UUID workoutId, Instant dueAt, Instant now) {
        int inserted = jdbc.update(
            "insert into rival_event (id, owner_id, kind, workout_id, occurred_at, status, due_at, created_at) values (:id, :owner, 'record', :workout, :now, 'collecting', :due, :now) on conflict (owner_id, workout_id) where status = 'collecting' do nothing",
            new MapSqlParameterSource("id", id).addValue("owner", ownerId).addValue("workout", workoutId).addValue("due", ts(dueAt)).addValue("now", ts(now))
        );
        if (inserted == 1) {
            return id;
        }
        return lockCollecting(ownerId, workoutId).orElseThrow();
    }

    /** Schiebt das Ende des Sammelfensters einer sammelnden Mitteilung hinaus. */
    public void extendDue(UUID id, Instant dueAt) {
        jdbc.update("update rival_event set due_at = :due where id = :id and status = 'collecting'", new MapSqlParameterSource("id", id).addValue("due", ts(dueAt)));
    }

    public void deleteEvent(UUID id) {
        jdbc.update("delete from rival_event where id = :id", Map.of("id", id));
    }

    /** Bestleistungen dieser Sätze in irgendeiner Mitteilung des Absenders: Mitteilung je Satz und Art. */
    public Map<String, UUID> recordEvents(UUID ownerId, Collection<UUID> setIds) {
        if (setIds.isEmpty()) {
            return Map.of();
        }
        Map<String, UUID> result = new java.util.HashMap<>();
        jdbc.query(
            "select set_id, kind, event_id from rival_event_record where owner_id = :owner and set_id in (:sets)",
            new MapSqlParameterSource("owner", ownerId).addValue("sets", setIds),
            rs -> {
                result.put(recordKey(rs.getObject(1, UUID.class), rs.getString(2)), rs.getObject(3, UUID.class));
            }
        );
        return result;
    }

    /** Schlüssel einer Bestleistung für {@link #recordEvents}. */
    public static String recordKey(UUID setId, String kind) {
        return setId + "/" + kind;
    }

    public List<RecordRow> records(UUID eventId) {
        return jdbc.query(
            "select set_id, kind, exercise_id, exercise_name, reps, value, unit, achieved_at from rival_event_record where event_id = :event order by position",
            Map.of("event", eventId),
            (rs, i) -> {
                Timestamp achieved = rs.getTimestamp("achieved_at");
                return new RecordRow(
                    rs.getObject("set_id", UUID.class),
                    rs.getString("kind"),
                    rs.getObject("exercise_id", UUID.class),
                    rs.getString("exercise_name"),
                    rs.getObject("reps", Integer.class),
                    rs.getBigDecimal("value"),
                    rs.getString("unit"),
                    achieved == null ? null : achieved.toInstant()
                );
            }
        );
    }

    /** Ersetzt die Bestleistungen einer sammelnden Mitteilung. */
    public void replaceRecords(UUID eventId, UUID ownerId, List<RecordRow> records) {
        jdbc.update("delete from rival_event_record where event_id = :event", Map.of("event", eventId));
        int position = 0;
        for (RecordRow record : records) {
            jdbc.update(
                "insert into rival_event_record (id, event_id, owner_id, set_id, kind, exercise_id, exercise_name, reps, value, unit, achieved_at, position) values (:id, :event, :owner, :set, :kind, :exercise, :name, :reps, :value, :unit, :achieved, :position)",
                new MapSqlParameterSource("id", UUID.randomUUID())
                    .addValue("event", eventId)
                    .addValue("owner", ownerId)
                    .addValue("set", record.setId())
                    .addValue("kind", record.kind())
                    .addValue("exercise", record.exerciseId())
                    .addValue("name", record.exerciseName())
                    .addValue("reps", record.reps())
                    .addValue("value", record.value())
                    .addValue("unit", record.unit())
                    .addValue("achieved", ts(record.achievedAt()))
                    .addValue("position", position++)
            );
        }
    }

    /** Fällige sammelnde Mitteilungen, gesperrt; andere Läufe überspringen sie. */
    public List<UUID> lockDue(Instant now, int limit) {
        return jdbc.queryForList(
            "select id from rival_event where status = 'collecting' and due_at <= :now order by due_at limit :limit for update skip locked",
            new MapSqlParameterSource("now", ts(now)).addValue("limit", limit),
            UUID.class
        );
    }

    /** Veröffentlicht eine gesammelte Mitteilung; ohne Werte, wenn der Absender sie nicht teilt (FA-RIVAL-09). */
    public void publish(UUID id, Instant occurredAt, boolean late, boolean withValues, Instant now) {
        jdbc.update(
            "update rival_event set status = 'published', occurred_at = :occurred, late = :late, published_at = :now, due_at = null where id = :id",
            new MapSqlParameterSource("id", id).addValue("occurred", ts(occurredAt)).addValue("late", late).addValue("now", ts(now))
        );
        if (!withValues) {
            jdbc.update("update rival_event_record set value = null, reps = null where event_id = :id", Map.of("id", id));
        }
    }

    public Optional<EventRow> find(UUID id) {
        return jdbc.query("select " + EVENT_COLUMNS + " from rival_event e where e.id = :id", Map.of("id", id), (rs, i) -> event(rs)).stream().findFirst();
    }

    /** Legt die Zustellung an; {@code false}, wenn es für Mitteilung und Empfänger schon eine gibt. */
    public boolean insertDelivery(UUID eventId, UUID recipientId, DeliveryStatus status, Instant now) {
        return (
            jdbc.update(
                "insert into rival_delivery (id, event_id, recipient_id, status, created_at) values (:id, :event, :recipient, :status, :now) on conflict (event_id, recipient_id) do nothing",
                new MapSqlParameterSource("id", UUID.randomUUID())
                    .addValue("event", eventId)
                    .addValue("recipient", recipientId)
                    .addValue("status", status.wire())
                    .addValue("now", ts(now))
            ) ==
            1
        );
    }

    /** Bestleistungs-Pushes (gesendet oder versucht) an den Empfänger für dieses Training des Absenders. */
    public int recordPushes(UUID senderId, UUID workoutId, UUID recipientId) {
        Integer count = jdbc.queryForObject(
            "select count(*) from rival_delivery d join rival_event e on e.id = d.event_id where e.owner_id = :sender and e.workout_id = :workout and e.kind = 'record' and d.recipient_id = :recipient and d.status in ('pending', 'sending', 'sent', 'failed')",
            new MapSqlParameterSource("sender", senderId).addValue("workout", workoutId).addValue("recipient", recipientId),
            Integer.class
        );
        return count == null ? 0 : count;
    }

    /**
     * Rückstau (#124, docs/03 B6 „Outbox älter als 1 Minute“): seit wann die älteste offene Zustellung wartet bzw. eine
     * fällige Sammlung nicht veröffentlicht ist; leer = nichts offen. Nur ein Zeitpunkt, keine Person.
     */
    public Optional<Instant> oldestBacklog(Instant now) {
        Timestamp oldest = jdbc.getJdbcTemplate().queryForObject(
            "select min(t) from (select min(created_at) as t from rival_delivery where status = 'pending' union all select min(due_at) from rival_event where status = 'collecting' and due_at <= ?) backlog",
            Timestamp.class,
            Timestamp.from(now)
        );
        return Optional.ofNullable(oldest).map(Timestamp::toInstant);
    }

    /**
     * Übernimmt offene Zustellungen zum Senden (Status {@code sending}); jede genau einmal, auch bei zwei Instanzen.
     * Mit {@code eventId} nur die dieser Mitteilung.
     */
    public List<DeliveryRow> claimPending(UUID eventId, int limit, Instant now) {
        MapSqlParameterSource params = new MapSqlParameterSource("limit", limit).addValue("event", eventId).addValue("now", ts(now));
        String filter = eventId == null ? "" : " and event_id = :event";
        return jdbc.query(
            "update rival_delivery set status = 'sending', claimed_at = :now where id in (select id from rival_delivery where status = 'pending'" +
                filter +
                " order by created_at limit :limit for update skip locked) returning id, event_id, recipient_id, status",
            params,
            (rs, i) -> new DeliveryRow(rs.getObject(1, UUID.class), rs.getObject(2, UUID.class), rs.getObject(3, UUID.class), DeliveryStatus.parse(rs.getString(4)))
        );
    }

    /** Ergebnis des Sendens. */
    public void finish(UUID deliveryId, DeliveryStatus status, Instant sentAt) {
        jdbc.update(
            "update rival_delivery set status = :status, sent_at = :sent where id = :id and status = 'sending'",
            new MapSqlParameterSource("id", deliveryId).addValue("status", status.wire()).addValue("sent", ts(sentAt))
        );
        if (status == DeliveryStatus.SENT) {
            jdbc.update("update rival_event set push_sent = true where id = (select event_id from rival_delivery where id = :id)", Map.of("id", deliveryId));
        }
    }

    /** Zustellungen, die zu lange beim Senden hängen (Prozess beendet), gelten als fehlgeschlagen. */
    public int failStuck(Instant before) {
        return jdbc.update("update rival_delivery set status = 'failed' where status = 'sending' and claimed_at < :before", Map.of("before", Timestamp.from(before)));
    }

    /** Zustand der Zustellung an einen Empfänger, z. B. für Tests und den Verlauf. */
    public Optional<DeliveryStatus> deliveryStatus(UUID eventId, UUID recipientId) {
        return jdbc
            .queryForList(
                "select status from rival_delivery where event_id = :event and recipient_id = :recipient",
                new MapSqlParameterSource("event", eventId).addValue("recipient", recipientId),
                String.class
            )
            .stream()
            .findFirst()
            .map(DeliveryStatus::parse);
    }

    /** Eigene veröffentlichte Mitteilungen, ältere zuerst (Export). */
    public List<EventRow> own(UUID ownerId) {
        return jdbc.query(
            "select " + EVENT_COLUMNS + " from rival_event e where e.owner_id = :owner and e.status = 'published' order by e.occurred_at, e.id",
            Map.of("owner", ownerId),
            (rs, i) -> event(rs)
        );
    }

    public long countOwn(UUID ownerId) {
        Long count = jdbc.queryForObject("select count(*) from rival_event where owner_id = :owner and status = 'published'", Map.of("owner", ownerId), Long.class);
        return count == null ? 0 : count;
    }

    /** Widerruf und Kontolöschung: eigene Mitteilungen (auch bei den Kontrahenten) und Zustellungen an die Person. */
    public void deleteAll(UUID person) {
        jdbc.update("delete from rival_delivery where recipient_id = :person", Map.of("person", person));
        jdbc.update("delete from rival_event_record where owner_id = :person", Map.of("person", person));
        jdbc.update("delete from rival_event where owner_id = :person", Map.of("person", person));
    }

    /**
     * Verwirft das Zustellprotokoll (Zustand, Zeitpunkte) von Zustellungen vor {@code before}; die Zeile bleibt als
     * Verlauf des Empfängers bis zur Frist der Mitteilung (#122, ADR 0095). Liefert die Zahl der geänderten Zeilen.
     */
    public int archiveDeliveriesBefore(Instant before, int limit) {
        return jdbc.update(
            "update rival_delivery set status = 'archived', claimed_at = null, sent_at = null where ctid = any(array(select ctid from rival_delivery where status <> 'archived' and created_at < :before limit :limit))",
            Map.of("before", Timestamp.from(before), "limit", limit)
        );
    }

    /** Aufbewahrung (E-69): Mitteilungen samt Bestleistungen und Zustellungen. */
    public int deleteCreatedBefore(Instant before, int limit) {
        return jdbc.update(
            "delete from rival_event where ctid = any(array(select ctid from rival_event where created_at < :before limit :limit))",
            Map.of("before", Timestamp.from(before), "limit", limit)
        );
    }

    // --- Übersicht und Verlauf (#120)

    /** Bestätigte Verbindung zwischen der betrachtenden Person und dem Absender (Vorfilter; maßgeblich bleibt {@code RivalAccessPolicy}). */
    private static final String CONNECTED_SENDER =
        "exists (select 1 from rival_connection c where c.status = 'confirmed' and ((c.person_a = :viewer and c.person_b = e.owner_id) or (c.person_b = :viewer and c.person_a = e.owner_id)))";

    /** Ein Eintrag des Verlaufs: Mitteilung und ob sie von der betrachtenden Person selbst stammt. */
    public record HistoryRow(EventRow event, boolean own) {}

    /**
     * Verlauf der Person, neueste zuerst (FA-RIVAL-16): Mitteilungen verbundener Kontrahenten, die ihr zugestellt wurden,
     * und eigene Mitteilungen. Mit {@code rival} nur die Mitteilungen dieser Person und die eigenen, die ihr zugestellt
     * wurden. Blättern über {@code (occurred_at, id)} vor dem Cursor.
     */
    public List<HistoryRow> history(UUID viewer, UUID rival, Instant since, Instant beforeAt, UUID beforeId, int limit) {
        MapSqlParameterSource params = new MapSqlParameterSource("viewer", viewer).addValue("since", ts(since)).addValue("limit", limit);
        String ownFilter = "";
        String incomingFilter = "";
        if (rival != null) {
            params.addValue("rival", rival);
            ownFilter = " and exists (select 1 from rival_delivery d where d.event_id = e.id and d.recipient_id = :rival)";
            incomingFilter = " and e.owner_id = :rival";
        }
        String cursor = "";
        if (beforeAt != null && beforeId != null) {
            params.addValue("beforeAt", ts(beforeAt)).addValue("beforeId", beforeId);
            cursor = " and (e.occurred_at < :beforeAt or (e.occurred_at = :beforeAt and e.id < :beforeId))";
        }
        return jdbc.query(
            "select " +
                EVENT_COLUMNS +
                " from rival_event e where e.status = 'published' and e.occurred_at >= :since" +
                cursor +
                " and ((e.owner_id = :viewer" +
                ownFilter +
                ") or (e.owner_id <> :viewer" +
                incomingFilter +
                " and exists (select 1 from rival_delivery d where d.event_id = e.id and d.recipient_id = :viewer) and " +
                CONNECTED_SENDER +
                ")) order by e.occurred_at desc, e.id desc limit :limit",
            params,
            (rs, i) -> {
                EventRow event = event(rs);
                return new HistoryRow(event, event.ownerId().equals(viewer));
            }
        );
    }

    /**
     * Letzte Aktivität eines Kontrahenten aus Sicht der betrachtenden Person: jüngste zugestellte Mitteilung und jüngster
     * Start mit seinen Angaben ({@code data}: Bezeichnung und Übungszahl), leer ohne Start.
     */
    public record ActivityRow(UUID sender, Instant lastAt, Instant lastStartedAt, String lastStartedData) {}

    /** Je verbundenem Absender die jüngste zugestellte Mitteilung und der jüngste Start seit {@code since}. */
    public Map<UUID, ActivityRow> activity(UUID viewer, Instant since) {
        Map<UUID, ActivityRow> result = new java.util.HashMap<>();
        jdbc.query(
            "select e.owner_id, max(e.occurred_at) as last_at, max(e.occurred_at) filter (where e.kind = 'started') as started_at, " +
                "(array_agg(e.data order by e.occurred_at desc) filter (where e.kind = 'started'))[1] as started_data " +
                "from rival_event e join rival_delivery d on d.event_id = e.id and d.recipient_id = :viewer " +
                "where e.status = 'published' and e.occurred_at >= :since and " +
                CONNECTED_SENDER +
                " group by e.owner_id",
            new MapSqlParameterSource("viewer", viewer).addValue("since", ts(since)),
            rs -> {
                UUID sender = rs.getObject("owner_id", UUID.class);
                Timestamp started = rs.getTimestamp("started_at");
                result.put(sender, new ActivityRow(sender, rs.getTimestamp("last_at").toInstant(), started == null ? null : started.toInstant(), rs.getString("started_data")));
            }
        );
        return result;
    }

    /** Zeitpunkte der jüngsten Mitteilungen an die Person von verbundenen Kontrahenten (für „ungelesen“). */
    public List<Instant> incomingTimes(UUID viewer, Instant since, int limit) {
        return jdbc
            .queryForList(
                "select e.occurred_at from rival_event e join rival_delivery d on d.event_id = e.id and d.recipient_id = :viewer " +
                    "where e.status = 'published' and e.occurred_at >= :since and " +
                    CONNECTED_SENDER +
                    " order by e.occurred_at desc limit :limit",
                new MapSqlParameterSource("viewer", viewer).addValue("since", ts(since)).addValue("limit", limit),
                Timestamp.class
            )
            .stream()
            .map(Timestamp::toInstant)
            .toList();
    }

    /** Wochenvergleich (FA-RIVAL-25): Starts und Bestleistungen eines Absenders seit {@code since}, die {@code recipient} zugestellt wurden. */
    public record WeekCount(int workouts, int records) {}

    public WeekCount weekCount(UUID sender, UUID recipient, Instant since) {
        return jdbc.queryForObject(
            "select count(*) filter (where e.kind = 'started') as workouts, " +
                "coalesce(sum((select count(*) from rival_event_record r where r.event_id = e.id)) filter (where e.kind = 'record'), 0) as records " +
                "from rival_event e join rival_delivery d on d.event_id = e.id and d.recipient_id = :recipient " +
                "where e.owner_id = :sender and e.status = 'published' and e.occurred_at >= :since",
            new MapSqlParameterSource("sender", sender).addValue("recipient", recipient).addValue("since", ts(since)),
            (rs, i) -> new WeekCount(rs.getInt("workouts"), rs.getInt("records"))
        );
    }

    /**
     * Beenden und Blockieren (FA-RIVAL-18): Zustellungen zwischen beiden in beide Richtungen; die Mitteilungen selbst
     * bleiben für andere Kontrahenten. Danach steht im Verlauf keiner Seite mehr etwas von der anderen.
     */
    public int deleteDeliveriesBetween(UUID first, UUID second) {
        return jdbc.update(
            "delete from rival_delivery d using rival_event e where e.id = d.event_id and ((e.owner_id = :first and d.recipient_id = :second) or (e.owner_id = :second and d.recipient_id = :first))",
            new MapSqlParameterSource("first", first).addValue("second", second)
        );
    }
}
