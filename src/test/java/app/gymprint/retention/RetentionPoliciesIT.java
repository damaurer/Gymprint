package app.gymprint.retention;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestIds;
import app.gymprint.test.TestUser;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Date;
import java.sql.Timestamp;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.Set;
import java.util.TreeSet;
import java.util.UUID;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.JdbcTemplate;

/**
 * Jede Aufbewahrungsregel (#125, docs/03 B8) mit festem Stichtag: eine Zeile knapp davor geht, eine knapp danach
 * bleibt. Der Stichtag liegt weit in der Vergangenheit, damit Daten anderer Tests der gemeinsamen Datenbank unberührt
 * bleiben. Außerdem: Regeln im Code und Tabelle in docs/03 B8 stimmen überein, und jede Regel hat hier einen Fall.
 */
class RetentionPoliciesIT extends AbstractRepositoryIT {

    private static final Instant CUTOFF = Instant.parse("2001-01-01T00:00:00Z");
    private static final Instant JUST_BEFORE = CUTOFF.minusSeconds(1);
    private static final Instant JUST_AFTER = CUTOFF.plusSeconds(1);
    private static final LocalDate CUTOFF_DAY = LocalDate.parse("2001-01-01");

    /** Regeln mit einem Fall in dieser Klasse; neue Regel → neuer Fall und neue Zeile in docs/03 B8. */
    private static final Set<String> TESTED = Set.of(
        "ai-runs",
        "ai-usage-days",
        "ai-usage-costs",
        "billing-webhook-events",
        "billing-records",
        "daily-counters",
        "idempotency-keys",
        "sync-changes",
        "domain-events",
        "reminder-dispatches",
        "rival-events",
        "rival-delivery-protocol",
        "rival-reaction-sends",
        "rival-pairing",
        "invitations"
    );

    @Autowired
    private List<RetentionPolicy> policies;

    @Autowired
    private JdbcTemplate jdbc;

    @Value("${gymprint.rival.pairing.code-failure-window}")
    private Duration codeFailureWindow;

    @Test
    void everyRuleHasACaseHere() {
        assertThat(names()).isEqualTo(new TreeSet<>(TESTED));
    }

    @Test
    void rulesMatchTheTableInTheOperationsManual() throws IOException {
        String manual = Files.readString(Path.of("docs/03-betriebshandbuch.md"));
        String section = manual.substring(manual.indexOf("## B8."), manual.indexOf("## B9."));
        Matcher row = Pattern.compile("^\\s*\\| `([a-z0-9-]+)` \\|", Pattern.MULTILINE).matcher(section);
        Set<String> documented = new TreeSet<>();
        while (row.find()) {
            documented.add(row.group(1));
        }
        assertThat(documented).isEqualTo(names());
    }

    @Test
    void rulesHaveUniqueNamesAndNoNegativePeriods() {
        assertThat(policies).extracting(RetentionPolicy::name).doesNotHaveDuplicates();
        assertThat(policies).allSatisfy(policy -> assertThat(policy.period().isNegative()).isFalse());
    }

    @Test
    void aiRuns() {
        UUID owner = newOwner();
        UUID conversation = TestIds.id();
        jdbc.update(
            "insert into conversation (id, version, created_at, updated_at, owner_id, last_activity_at) values (?, 0, now(), now(), ?, now())",
            conversation,
            owner
        );
        UUID message = TestIds.id();
        jdbc.update(
            "insert into chat_message (id, version, created_at, updated_at, owner_id, conversation_id, role, content, sent_at, status) values (?, 0, now(), now(), ?, ?, 'assistant', '', now(), 'done')",
            message,
            owner,
            conversation
        );
        UUID oldRun = run(owner, conversation, message, JUST_BEFORE);
        UUID recentRun = run(owner, conversation, message, JUST_AFTER);
        UUID oldTool = tool(owner, message, JUST_BEFORE);
        UUID recentTool = tool(owner, message, JUST_AFTER);

        purge("ai-runs");

        assertThat(exists("agent_run", oldRun)).isFalse();
        assertThat(exists("agent_run", recentRun)).isTrue();
        assertThat(exists("tool_invocation", oldTool)).isFalse();
        assertThat(exists("tool_invocation", recentTool)).isTrue();
        assertThat(exists("chat_message", message)).isTrue();
    }

    @Test
    void aiUsageDays() {
        UUID owner = newOwner();
        usageDay(owner, CUTOFF_DAY.minusDays(1));
        usageDay(owner, CUTOFF_DAY);

        purge("ai-usage-days");

        assertThat(jdbc.queryForList("select usage_date from ai_usage_day where owner_id = ?", LocalDate.class, owner)).containsExactly(CUTOFF_DAY);
    }

    @Test
    void aiUsageCosts() {
        UUID owner = newOwner();
        usageCost(owner, CUTOFF_DAY.minusDays(1));
        usageCost(owner, CUTOFF_DAY);

        purge("ai-usage-costs");

        assertThat(jdbc.queryForList("select usage_date from ai_usage_cost where owner_id = ?", LocalDate.class, owner)).containsExactly(CUTOFF_DAY);
    }

    @Test
    void billingWebhookEvents() {
        String old = "evt_" + TestIds.id();
        String recent = "evt_" + TestIds.id();
        jdbc.update("insert into billing_webhook_event (id, type, received_at) values (?, 'invoice.paid', ?)", old, Timestamp.from(JUST_BEFORE));
        jdbc.update("insert into billing_webhook_event (id, type, received_at) values (?, 'invoice.paid', ?)", recent, Timestamp.from(JUST_AFTER));

        purge("billing-webhook-events");

        assertThat(jdbc.queryForList("select id from billing_webhook_event where id in (?, ?)", String.class, old, recent)).containsExactly(recent);
    }

    @Test
    void billingRecords() {
        UUID owner = newOwner();
        for (LocalDate day : List.of(CUTOFF_DAY.minusDays(1), CUTOFF_DAY)) {
            jdbc.update(
                "insert into billing_usage_report (owner_id, usage_date, cost_micros, currency, eur_micros, cents, identifier, status, created_at) values (?, ?, 1, 'USD', 1, 1, ?, 'sent', now())",
                owner,
                Date.valueOf(day),
                TestIds.id()
            );
        }
        // offene Meldung bleibt, auch wenn sie alt ist
        jdbc.update(
            "insert into billing_usage_report (owner_id, usage_date, cost_micros, currency, eur_micros, cents, identifier, status, created_at) values (?, ?, 1, 'USD', 1, 1, ?, 'pending', now())",
            owner,
            Date.valueOf(CUTOFF_DAY.minusDays(2)),
            TestIds.id()
        );
        String oldInvoice = "in_" + TestIds.id();
        String recentInvoice = "in_" + TestIds.id();
        jdbc.update("insert into billing_invoice (id, owner_id, ai_cents, fee_cents, outcome, status, created_at) values (?, ?, 0, 0, 'charged', 'paid', ?)", oldInvoice, owner, Timestamp.from(JUST_BEFORE));
        jdbc.update("insert into billing_invoice (id, owner_id, ai_cents, fee_cents, outcome, status, created_at) values (?, ?, 0, 0, 'charged', 'paid', ?)", recentInvoice, owner, Timestamp.from(JUST_AFTER));

        purge("billing-records");

        assertThat(jdbc.queryForList("select usage_date from billing_usage_report where owner_id = ? order by usage_date", LocalDate.class, owner))
            .containsExactly(CUTOFF_DAY.minusDays(2), CUTOFF_DAY);
        assertThat(jdbc.queryForList("select id from billing_invoice where owner_id = ?", String.class, owner)).containsExactly(recentInvoice);
    }

    @Test
    void dailyCounters() {
        String name = "retention." + TestIds.id();
        jdbc.update("insert into daily_counter (day, name, value) values (?, ?, 1)", Date.valueOf(CUTOFF_DAY.minusDays(1)), name);
        jdbc.update("insert into daily_counter (day, name, value) values (?, ?, 1)", Date.valueOf(CUTOFF_DAY), name);

        purge("daily-counters");

        assertThat(jdbc.queryForList("select day from daily_counter where name = ?", LocalDate.class, name)).containsExactly(CUTOFF_DAY);
    }

    @Test
    void idempotencyKeys() {
        UUID owner = newOwner();
        UUID old = TestIds.id();
        UUID recent = TestIds.id();
        jdbc.update("insert into idempotency_key (owner_id, idempotency_key, created_at) values (?, ?, ?)", owner, old, Timestamp.from(JUST_BEFORE));
        jdbc.update("insert into idempotency_key (owner_id, idempotency_key, created_at) values (?, ?, ?)", owner, recent, Timestamp.from(JUST_AFTER));

        purge("idempotency-keys");

        assertThat(jdbc.queryForList("select idempotency_key from idempotency_key where owner_id = ?", UUID.class, owner)).containsExactly(recent);
    }

    @Test
    void syncChangesRaiseTheFloorOfTheirOwnerAndScope() throws Exception {
        TestUser user = newUser();
        String scope = "retention-" + TestIds.id();
        long old = change(user.ownerId(), null, JUST_BEFORE);
        long oldScoped = change(null, scope, JUST_BEFORE);
        long recent = change(user.ownerId(), null, JUST_AFTER);

        purge("sync-changes");

        assertThat(jdbc.queryForList("select seq from sync_change where owner_id = ?", Long.class, user.ownerId())).containsExactly(recent);
        assertThat(jdbc.queryForObject("select count(*) from sync_change where scope = ?", Integer.class, scope)).isZero();
        assertThat(jdbc.queryForObject("select seq from sync_change_floor where owner_id = ?", Long.class, user.ownerId())).isEqualTo(old);
        assertThat(jdbc.queryForObject("select seq from sync_change_floor where scope = ?", Long.class, scope)).isEqualTo(oldScoped);
        // Ein Gerät, dessen Stand vor der Untergrenze liegt, muss neu laden (410); ab der Untergrenze geht es weiter
        mockMvc
            .perform(get("/api/sync/changes").param("since", Long.toString(old - 1)).with(user.login()))
            .andExpect(status().isGone())
            .andExpect(jsonPath("$.errorKey").value("error.sync.changesExpired"));
        mockMvc
            .perform(get("/api/sync/changes").param("since", Long.toString(old)).with(user.login()))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.epoch").isString());
    }

    @Test
    void domainEvents() {
        UUID old = event(JUST_BEFORE);
        UUID recent = event(JUST_AFTER);
        UUID undelivered = TestIds.id();
        jdbc.update(
            "insert into domain_event (id, event_type, payload, occurred_at, attempts, next_attempt_at) values (?, 'test', '{}', ?, 0, ?)",
            undelivered,
            Timestamp.from(JUST_BEFORE),
            Timestamp.from(Instant.now().plus(Duration.ofDays(365)))
        );

        purge("domain-events");

        assertThat(exists("domain_event", old)).isFalse();
        assertThat(exists("domain_event", recent)).isTrue();
        assertThat(exists("domain_event", undelivered)).isTrue();
        jdbc.update("delete from domain_event where id in (?, ?)", recent, undelivered);
    }

    @Test
    void reminderDispatches() {
        UUID owner = newOwner();
        UUID old = dispatch(owner, JUST_BEFORE);
        UUID recent = dispatch(owner, JUST_AFTER);

        purge("reminder-dispatches");

        assertThat(exists("reminder_dispatch", old)).isFalse();
        assertThat(exists("reminder_dispatch", recent)).isTrue();
    }

    @Test
    void rivalEventsGoWithTheirDeliveriesAndReactions() {
        UUID owner = newOwner();
        UUID recipient = newOwner();
        UUID old = rivalEvent(owner, JUST_BEFORE);
        UUID recent = rivalEvent(owner, JUST_AFTER);
        UUID oldDelivery = delivery(old, recipient, JUST_AFTER);
        UUID oldReaction = reaction(old, recipient, JUST_AFTER);

        purge("rival-events");

        assertThat(exists("rival_event", old)).isFalse();
        assertThat(exists("rival_delivery", oldDelivery)).isFalse();
        assertThat(exists("rival_reaction", oldReaction)).isFalse();
        assertThat(exists("rival_event", recent)).isTrue();
    }

    @Test
    void rivalDeliveryProtocolIsArchived() {
        UUID owner = newOwner();
        UUID recipient = newOwner();
        UUID event = rivalEvent(owner, JUST_AFTER);
        UUID old = delivery(event, recipient, JUST_BEFORE);
        UUID other = rivalEvent(newOwner(), JUST_AFTER);
        UUID recent = delivery(other, recipient, JUST_AFTER);
        UUID oldReaction = reaction(event, recipient, JUST_BEFORE);
        UUID recentReaction = reaction(other, recipient, JUST_AFTER);

        purge("rival-delivery-protocol");

        assertThat(statusOf("rival_delivery", old)).isEqualTo("archived");
        assertThat(statusOf("rival_delivery", recent)).isEqualTo("sent");
        assertThat(statusOf("rival_reaction", oldReaction)).isEqualTo("archived");
        assertThat(statusOf("rival_reaction", recentReaction)).isEqualTo("sent");
        assertThat(jdbc.queryForObject("select sent_at from rival_delivery where id = ?", Timestamp.class, old)).isNull();
    }

    @Test
    void rivalReactionSends() {
        UUID owner = newOwner();
        UUID old = TestIds.id();
        UUID recent = TestIds.id();
        jdbc.update("insert into rival_reaction_send (id, owner_id, sent_at) values (?, ?, ?)", old, owner, Timestamp.from(JUST_BEFORE));
        jdbc.update("insert into rival_reaction_send (id, owner_id, sent_at) values (?, ?, ?)", recent, owner, Timestamp.from(JUST_AFTER));

        purge("rival-reaction-sends");

        assertThat(exists("rival_reaction_send", old)).isFalse();
        assertThat(exists("rival_reaction_send", recent)).isTrue();
    }

    @Test
    void rivalPairingRemovesExpiredTokensDisplaysAndFailures() {
        UUID owner = newOwner();
        Instant displaysBefore = CUTOFF.minus(Duration.ofHours(1));
        UUID oldDisplay = display(owner, displaysBefore.minusSeconds(1), JUST_BEFORE);
        UUID recentDisplay = display(owner, displaysBefore.plusSeconds(1), JUST_BEFORE);
        UUID openDisplay = display(owner, displaysBefore.minusSeconds(1), JUST_AFTER);
        UUID oldToken = token(owner, recentDisplay, JUST_BEFORE);
        UUID recentToken = token(owner, recentDisplay, JUST_AFTER);
        Instant failuresBefore = CUTOFF.minus(codeFailureWindow);
        UUID oldFailure = failure(owner, failuresBefore.minusSeconds(1));
        UUID recentFailure = failure(owner, failuresBefore.plusSeconds(1));

        purge("rival-pairing");

        assertThat(exists("rival_pairing_display", oldDisplay)).isFalse();
        assertThat(exists("rival_pairing_display", recentDisplay)).isTrue();
        assertThat(exists("rival_pairing_display", openDisplay)).isTrue();
        assertThat(exists("rival_pairing_token", oldToken)).isFalse();
        assertThat(exists("rival_pairing_token", recentToken)).isTrue();
        assertThat(exists("rival_pairing_failure", oldFailure)).isFalse();
        assertThat(exists("rival_pairing_failure", recentFailure)).isTrue();
        jdbc.update("delete from rival_pairing_token where owner_id = ?", owner);
        jdbc.update("delete from rival_pairing_display where owner_id = ?", owner);
        jdbc.update("delete from rival_pairing_failure where owner_id = ?", owner);
    }

    @Test
    void invitationsOnlyWhenClosed() {
        UUID expired = invitation("EXPIRED", JUST_BEFORE);
        UUID revoked = invitation("REVOKED", JUST_BEFORE);
        UUID recent = invitation("EXPIRED", JUST_AFTER);
        UUID accepted = invitation("ACCEPTED", JUST_BEFORE);

        purge("invitations");

        assertThat(exists("invitation", expired)).isFalse();
        assertThat(exists("invitation", revoked)).isFalse();
        assertThat(exists("invitation", recent)).isTrue();
        assertThat(exists("invitation", accepted)).isTrue();
        jdbc.update("delete from invitation where id in (?, ?)", recent, accepted);
    }

    // --- Hilfen

    private Set<String> names() {
        return policies.stream().map(RetentionPolicy::name).collect(Collectors.toCollection(TreeSet::new));
    }

    private long purge(String name) {
        RetentionPolicy policy = policies.stream().filter(candidate -> candidate.name().equals(name)).findFirst().orElseThrow();
        return policy.purge(CUTOFF, CUTOFF);
    }

    private boolean exists(String table, UUID id) {
        return jdbc.queryForObject("select count(*) from " + table + " where id = ?", Integer.class, id) > 0;
    }

    private String statusOf(String table, UUID id) {
        return jdbc.queryForObject("select status from " + table + " where id = ?", String.class, id);
    }

    private UUID run(UUID owner, UUID conversation, UUID message, Instant createdAt) {
        UUID id = TestIds.id();
        jdbc.update(
            "insert into agent_run (id, version, created_at, updated_at, owner_id, conversation_id, message_id, task, priority, status, queued_at) values (?, 0, ?, now(), ?, ?, ?, 'chat', 0, 'done', ?)",
            id,
            Timestamp.from(createdAt),
            owner,
            conversation,
            message,
            Timestamp.from(createdAt)
        );
        return id;
    }

    private UUID tool(UUID owner, UUID message, Instant createdAt) {
        UUID id = TestIds.id();
        jdbc.update(
            "insert into tool_invocation (id, version, created_at, updated_at, owner_id, message_id, tool_name, success) values (?, 0, ?, now(), ?, ?, 'get_plans', true)",
            id,
            Timestamp.from(createdAt),
            owner,
            message
        );
        return id;
    }

    private void usageDay(UUID owner, LocalDate day) {
        jdbc.update("insert into ai_usage_day (owner_id, usage_date, runs, updated_at) values (?, ?, 1, now())", owner, Date.valueOf(day));
    }

    private void usageCost(UUID owner, LocalDate day) {
        jdbc.update(
            "insert into ai_usage_cost (owner_id, usage_date, kind, model, calls, input_tokens, cache_write_tokens, cache_read_tokens, output_tokens, cost_micros, unpriced_calls, currency, updated_at) values (?, ?, 'chat', 'm', 1, 1, 0, 0, 1, 1, 0, 'USD', now())",
            owner,
            Date.valueOf(day)
        );
    }

    private long change(UUID owner, String scope, Instant changedAt) {
        return jdbc.queryForObject(
            "insert into sync_change (seq, owner_id, scope, entity, entity_id, kind, version, changed_at) values (nextval('sync_change_seq'), ?, ?, 'example-note', ?, 'UPDATED', 1, ?) returning seq",
            Long.class,
            owner,
            scope,
            TestIds.id(),
            Timestamp.from(changedAt)
        );
    }

    private UUID event(Instant deliveredAt) {
        UUID id = TestIds.id();
        jdbc.update(
            "insert into domain_event (id, event_type, payload, occurred_at, attempts, next_attempt_at, delivered_at) values (?, 'test', '{}', ?, 1, ?, ?)",
            id,
            Timestamp.from(deliveredAt),
            Timestamp.from(deliveredAt),
            Timestamp.from(deliveredAt)
        );
        return id;
    }

    private UUID dispatch(UUID owner, Instant createdAt) {
        UUID id = TestIds.id();
        jdbc.update(
            "insert into reminder_dispatch (id, owner_id, scheduled_at, created_at, outcome) values (?, ?, ?, ?, 'sent')",
            id,
            owner,
            Timestamp.from(createdAt),
            Timestamp.from(createdAt)
        );
        return id;
    }

    private UUID rivalEvent(UUID owner, Instant createdAt) {
        UUID id = TestIds.id();
        jdbc.update(
            "insert into rival_event (id, owner_id, kind, workout_id, occurred_at, status, published_at, created_at) values (?, ?, 'record', ?, ?, 'published', ?, ?)",
            id,
            owner,
            TestIds.id(),
            Timestamp.from(createdAt),
            Timestamp.from(createdAt),
            Timestamp.from(createdAt)
        );
        return id;
    }

    private UUID delivery(UUID event, UUID recipient, Instant createdAt) {
        UUID id = TestIds.id();
        jdbc.update(
            "insert into rival_delivery (id, event_id, recipient_id, status, created_at, sent_at) values (?, ?, ?, 'sent', ?, ?)",
            id,
            event,
            recipient,
            Timestamp.from(createdAt),
            Timestamp.from(createdAt)
        );
        return id;
    }

    private UUID reaction(UUID event, UUID owner, Instant reactedAt) {
        UUID id = TestIds.id();
        jdbc.update(
            "insert into rival_reaction (id, event_id, owner_id, template_id, variant, text_de, text_en, version, status, reacted_at, sent_at, created_at) " +
            "values (?, ?, ?, '5a1c0002-0000-4000-8000-000000000001', 'neutral', 'Respekt!', 'Respect!', 0, 'sent', ?, ?, ?)",
            id,
            event,
            owner,
            Timestamp.from(reactedAt),
            Timestamp.from(reactedAt),
            Timestamp.from(reactedAt)
        );
        return id;
    }

    private UUID display(UUID owner, Instant startedAt, Instant endsAt) {
        UUID id = TestIds.id();
        jdbc.update(
            "insert into rival_pairing_display (id, owner_id, started_at, ends_at) values (?, ?, ?, ?)",
            id,
            owner,
            Timestamp.from(startedAt),
            Timestamp.from(endsAt)
        );
        return id;
    }

    private UUID token(UUID owner, UUID display, Instant expiresAt) {
        UUID id = TestIds.id();
        jdbc.update(
            "insert into rival_pairing_token (id, owner_id, display_id, kind, value_hash, expires_at, created_at) values (?, ?, ?, 'code', ?, ?, ?)",
            id,
            owner,
            display,
            id.toString().replace("-", "") + id.toString().replace("-", ""),
            Timestamp.from(expiresAt),
            Timestamp.from(expiresAt.minusSeconds(15))
        );
        return id;
    }

    private UUID failure(UUID owner, Instant failedAt) {
        UUID id = TestIds.id();
        jdbc.update("insert into rival_pairing_failure (id, owner_id, failed_at) values (?, ?, ?)", id, owner, Timestamp.from(failedAt));
        return id;
    }

    private UUID invitation(String status, Instant closedAt) {
        UUID id = TestIds.id();
        jdbc.update(
            "insert into invitation (id, version, created_at, updated_at, email, by_admin, status, sent_at, expires_at, closed_at) values (?, 0, ?, ?, ?, true, ?, ?, ?, ?)",
            id,
            Timestamp.from(closedAt),
            Timestamp.from(closedAt),
            "retention-" + id + "@example.test",
            status,
            Timestamp.from(closedAt),
            Timestamp.from(closedAt),
            "ACCEPTED".equals(status) ? null : Timestamp.from(closedAt)
        );
        return id;
    }
}
