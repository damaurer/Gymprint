package app.gymprint.ai.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.oidcLogin;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.ai.AiTestSupport;
import app.gymprint.ai.anonymization.AiAnonymizer;
import app.gymprint.ai.anonymization.AiRun;
import app.gymprint.ai.domain.AiModelConfig;
import app.gymprint.ai.domain.AiPurpose;
import app.gymprint.ai.domain.AiTask;
import app.gymprint.ai.domain.AiUsageKind;
import app.gymprint.ai.repository.AiModelConfigRepository;
import app.gymprint.ai.repository.AiPlatformSettingRepository;
import app.gymprint.ai.repository.AiUsageCostStore;
import app.gymprint.security.AuthoritiesConstants;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import java.math.BigDecimal;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.YearMonth;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.request.RequestPostProcessor;
import org.springframework.transaction.PlatformTransactionManager;

/**
 * KI-Kosten je Person (#254, ADR 0110): jede Runde eines Agentenlaufs wird mit Art, Modell und den vier Token-Arten
 * erfasst; Kosten mit Cache-Anteilen und dem am Tag gültigen Preis, spätere Preise ändern nichts; ohne Preis „unbekannt“;
 * Anzeige für die Person und die Administration, Export und Löschung mit dem Konto. Preise des Replay-Modells
 * {@code fixtures} aus {@code application-test.yml}.
 */
class AiUsageCostIT extends AbstractRepositoryIT {

    @Autowired
    private AgentRunService runs;

    @Autowired
    private AiModelConfigRepository configs;

    @Autowired
    private AiPlatformSettingRepository platform;

    @Autowired
    private AiUsageCostStore store;

    @Autowired
    private AiAnonymizer anonymizer;

    @Autowired
    private PlatformTransactionManager transactions;

    @Autowired
    private CoachDataContributor contributor;

    @jakarta.persistence.PersistenceContext
    private jakarta.persistence.EntityManager entityManager;

    @BeforeEach
    void replayActive() {
        AiTestSupport.reset(tx, configs, platform);
        AiTestSupport.activate(
            tx,
            entityManager,
            configs,
            AiPurpose.CHAT,
            new AiModelConfig.Settings("replay", "fixtures", null, "local", 32_000, new BigDecimal("0.20"), 8, 100, 4, false)
        );
    }

    @Test
    void everyRoundOfAnAgentRunIsRecorded() {
        TestUser user = newUser();
        // Drei Runden: Werkzeug, Hinweis auf den doppelten Aufruf, Ende (wie AgentLoopIT)
        run(user, "Zeig meine Ernährung immer wieder");

        List<AiUsageCostStore.Row> rows = rows(user.ownerId());
        assertThat(rows).singleElement().satisfies(row -> {
            assertThat(row.kind()).isEqualTo("chat");
            assertThat(row.model()).isEqualTo("fixtures");
            assertThat(row.calls()).isEqualTo(3);
            assertThat(row.tokens().input()).isPositive();
            assertThat(row.tokens().output()).isPositive();
            assertThat(row.costMicros()).isPositive();
            assertThat(row.unpricedCalls()).isZero();
            assertThat(row.currency()).isEqualTo("USD");
        });
    }

    @Test
    void cacheTokensArePricedSeparately() {
        TestUser user = newUser();
        run(user, "Was kostet der Zwischenspeicher?");

        assertThat(rows(user.ownerId())).singleElement().satisfies(row -> {
            assertThat(row.calls()).isEqualTo(1);
            assertThat(row.tokens()).isEqualTo(new AiUsageCostStore.Tokens(1000, 2000, 10000, 500));
            // 1000 × 1,00 + 2000 × 1,25 + 10000 × 0,10 + 500 × 5,00 Millionstel
            assertThat(row.costMicros()).isEqualTo(7000);
        });
    }

    @Test
    void thePriceValidOnTheDayIsStoredAndLaterPricesChangeNothing() {
        TestUser user = newUser();
        AiCostProperties prices = new AiCostProperties(
            "USD",
            null,
            List.of(
                new AiCostProperties.ModelPrice("claude-opus-5-5", LocalDate.of(2026, 1, 1), new BigDecimal("4"), null, null, new BigDecimal("20")),
                new AiCostProperties.ModelPrice("claude-opus-5-5", LocalDate.of(2027, 1, 1), new BigDecimal("2"), null, null, new BigDecimal("10"))
            )
        );
        AtomicReference<Instant> now = new AtomicReference<>(Instant.parse("2026-12-31T12:00:00Z"));
        Clock clock = new Clock() {
            @Override
            public java.time.ZoneId getZone() {
                return ZoneOffset.UTC;
            }

            @Override
            public Clock withZone(java.time.ZoneId zone) {
                return this;
            }

            @Override
            public Instant instant() {
                return now.get();
            }
        };
        AiCostRecorder recorder = new AiCostRecorder(store, prices, clock, transactions);
        AiTokens tokens = new AiTokens(1_000, 0, 0, 100);
        try (AiRun run = anonymizer.begin(user.ownerId(), AiTask.CHAT)) {
            Map<String, Object> context = new HashMap<>(Map.of(AiRun.CONTEXT_KEY, run));
            recorder.record(context, "claude-opus-5-5", tokens);
            now.set(Instant.parse("2027-01-02T12:00:00Z"));
            context.put(AiUsageKind.CONTEXT_KEY, AiUsageKind.WEB_SEARCH);
            recorder.record(context, "claude-opus-5-5", tokens);
            recorder.record(context, "neues-modell", tokens);
        }

        List<AiUsageCostStore.Row> rows = rows(user.ownerId());
        assertThat(rows).extracting(AiUsageCostStore.Row::date, AiUsageCostStore.Row::kind, AiUsageCostStore.Row::model, AiUsageCostStore.Row::costMicros, AiUsageCostStore.Row::unpricedCalls)
            .containsExactly(
                org.assertj.core.groups.Tuple.tuple(LocalDate.of(2026, 12, 31), "chat", "claude-opus-5-5", 6_000L, 0),
                org.assertj.core.groups.Tuple.tuple(LocalDate.of(2027, 1, 2), "web_search", "claude-opus-5-5", 3_000L, 0),
                org.assertj.core.groups.Tuple.tuple(LocalDate.of(2027, 1, 2), "web_search", "neues-modell", 0L, 1)
            );
    }

    @Test
    void aPersonSeesOnlyTheirOwnUsageAndTheAdminSeesEveryone() throws Exception {
        TestUser spender = newUser();
        TestUser other = newUser();
        run(spender, "Was kostet der Zwischenspeicher?");
        String month = YearMonth.now(ZoneOffset.UTC).toString();

        mockMvc
            .perform(get("/api/ai/usage").with(spender.login()))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.currency").value("USD"))
            .andExpect(jsonPath("$.months.length()").value(6))
            .andExpect(jsonPath("$.months[5].costMicros").value(7000))
            .andExpect(jsonPath("$.kinds[0].kind").value("chat"))
            .andExpect(jsonPath("$.today.quota").value(100));
        mockMvc
            .perform(get("/api/ai/usage").with(other.login()))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.months[5].costMicros").value(0))
            .andExpect(jsonPath("$.kinds.length()").value(0));
        mockMvc.perform(get("/api/ai/usage").param("from", "2026-12").param("to", "2026-01").with(other.login())).andExpect(status().isBadRequest());

        mockMvc.perform(get("/api/admin/ai/usage").with(other.login())).andExpect(status().isForbidden());
        mockMvc
            .perform(get("/api/admin/ai/usage").param("month", month).with(admin(other)))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.month").value(month))
            .andExpect(jsonPath("$.totalMicros").value(org.hamcrest.Matchers.greaterThanOrEqualTo(7000)))
            .andExpect(jsonPath("$.people[?(@.costMicros == 7000)]").exists());
    }

    @Test
    void usageIsExportedAndDeletedWithTheAccount() {
        TestUser user = newUser();
        run(user, "Was kostet der Zwischenspeicher?");
        List<Object> exported = new ArrayList<>();
        tx.executeWithoutResult(status ->
            contributor.export(user.ownerId(), new app.gymprint.account.data.UserDataWriter() {
                @Override
                public void write(String type, Object record) {
                    if ("usageCost".equals(type)) {
                        exported.add(record);
                    }
                }
            })
        );
        assertThat(exported).singleElement().isInstanceOf(CoachDataContributor.UsageCostRecord.class);

        tx.executeWithoutResult(status -> contributor.deleteAll(user.ownerId()));
        assertThat(store.count(user.ownerId())).isZero();
    }

    private void run(TestUser user, String text) {
        AgentRunService.StartedRun started = runs.send(user.ownerId(), UUID.randomUUID(), text, false);
        AgentLoopIT.Collector client = new AgentLoopIT.Collector();
        runs.subscribe(user.ownerId(), started.runId(), client, null);
        await().atMost(Duration.ofSeconds(15)).until(client::completed);
        // Die Kosten schreibt der letzte Aufruf in einer eigenen Transaktion, ggf. kurz nach dem Ende des Laufs
        await().atMost(Duration.ofSeconds(5)).until(() -> !rows(user.ownerId()).isEmpty());
    }

    private List<AiUsageCostStore.Row> rows(UUID ownerId) {
        List<AiUsageCostStore.Row> rows = new ArrayList<>();
        store.rows(ownerId, rows::add);
        return rows;
    }

    private static RequestPostProcessor admin(TestUser user) {
        return oidcLogin()
            .idToken(token -> token.subject(user.subject()).claim("preferred_username", "test-" + user.subject()))
            .authorities(new SimpleGrantedAuthority(AuthoritiesConstants.USER), new SimpleGrantedAuthority(AuthoritiesConstants.ADMIN));
    }
}
