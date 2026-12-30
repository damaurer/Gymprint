package app.gymprint.billing;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.account.data.UserDataRegistry;
import app.gymprint.ai.AiTestSupport;
import app.gymprint.ai.domain.AiPurpose;
import app.gymprint.ai.repository.AiModelConfigRepository;
import app.gymprint.ai.repository.AiPlatformSettingRepository;
import app.gymprint.ai.service.AiAccessGuard;
import app.gymprint.ai.service.AiBillingGate;
import app.gymprint.ai.service.AiUnavailableException;
import app.gymprint.billing.service.BillingReporter;
import app.gymprint.billing.service.StripeClient;
import app.gymprint.billing.service.StripeSignature;
import app.gymprint.security.AuthoritiesConstants;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import jakarta.persistence.EntityManager;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.junit.jupiter.api.extension.ExtendWith;

/**
 * Abrechnung der KI-Kosten über Stripe (#255, ADR 0112) gegen einen Fake der Stripe-API: Zahlungsmittel hinterlegen,
 * Sperre und Freigabe, Meldungen genau einmal je Person und Tag, Gebühr als eigene Position, Mindestbetrag, Ausgleich der
 * tatsächlichen Gebühr, Webhook-Signatur und Idempotenz, Kostenweitergabe aussetzen und Kontolöschung.
 */
@ExtendWith(OutputCaptureExtension.class)
class BillingIT extends AbstractRepositoryIT {

    static final String WEBHOOK_SECRET = "whsec_test_billing";
    /** Die Testkonten haben keine Zeitzone, ihr Tag läuft deshalb in UTC. */
    static final ZoneId ZONE = ZoneOffset.UTC;
    private static final FakeStripe STRIPE = start();

    private static FakeStripe start() {
        try {
            return new FakeStripe();
        } catch (java.io.IOException e) {
            throw new IllegalStateException(e);
        }
    }

    @DynamicPropertySource
    static void stripe(DynamicPropertyRegistry registry) {
        registry.add("gymprint.billing.enabled", () -> "true");
        registry.add("gymprint.billing.api-url", STRIPE::url);
        registry.add("gymprint.billing.secret-key", () -> "sk_test_billing");
        registry.add("gymprint.billing.webhook-secret", () -> WEBHOOK_SECRET);
        registry.add("gymprint.billing.price-id", () -> "price_ai");
        registry.add("gymprint.billing.base-url", () -> "https://gymprint.test");
    }

    @AfterAll
    static void stop() {
        STRIPE.close();
    }

    @Autowired
    private JdbcTemplate jdbc;

    @Autowired
    private AiBillingGate gate;

    @Autowired
    private AiAccessGuard guard;

    @Autowired
    private BillingReporter reporter;

    @Autowired
    private UserDataRegistry registry;

    @Autowired
    private AiModelConfigRepository configs;

    @Autowired
    private AiPlatformSettingRepository platform;

    @Autowired
    private EntityManager entityManager;

    @BeforeEach
    void setUp() {
        STRIPE.reset();
        // Kurs der EZB für die letzten Tage (USD je Euro)
        LocalDate today = LocalDate.now(ZONE);
        for (int i = 0; i <= 40; i++) {
            jdbc.update(
                "insert into exchange_rate (rate_date, currency, rate) values (?, 'USD', 1.25) on conflict (rate_date, currency) do nothing",
                java.sql.Date.valueOf(today.minusDays(i))
            );
        }
        // Meldungen anderer Tests sind schon versendet oder abgeschlossen
        reporter.run();
        STRIPE.reset();
    }

    @Test
    void withoutAPaymentMethodOnlyTheCoachIsBlockedAndCheckoutStoresNoPaymentData() throws Exception {
        AiTestSupport.reset(tx, configs, platform);
        AiTestSupport.activate(tx, entityManager, configs, AiPurpose.CHAT, AiTestSupport.replay());
        TestUser user = newUser();

        assertThat(gate.blocked(user.ownerId())).contains(AiUnavailableException.Reason.PAYMENT_REQUIRED);
        assertThatThrownBy(() -> guard.check(user.ownerId(), AiPurpose.CHAT))
            .isInstanceOf(AiUnavailableException.class)
            .extracting(e -> ((AiUnavailableException) e).reason())
            .isEqualTo(AiUnavailableException.Reason.PAYMENT_REQUIRED);
        // andere Funktionen bleiben nutzbar
        mockMvc.perform(get("/api/ai/usage").with(user.login())).andExpect(status().isOk());

        mockMvc
            .perform(get("/api/billing").with(user.login()))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.enabled").value(true))
            .andExpect(jsonPath("$.passThrough").value(true))
            .andExpect(jsonPath("$.status").value("none"))
            .andExpect(jsonPath("$.termsAccepted").value(false));

        // veraltete Fassung der Nutzungsvereinbarung
        mockMvc
            .perform(post("/api/billing/checkout").with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"termsVersion\":0}"))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.errorKey").value("error.billing.termsOutdated"));
        mockMvc
            .perform(post("/api/billing/checkout").with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"termsVersion\":1}"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.url").value("https://checkout.stripe.test/c/1"));

        FakeStripe.Call customer = STRIPE.calls("POST", "/v1/customers").getFirst();
        assertThat(customer.form()).containsOnlyKeys("metadata[gymprint_account]");
        assertThat(customer.authorization()).isEqualTo("Bearer sk_test_billing");
        assertThat(customer.version()).isEqualTo(StripeClient.API_VERSION);
        FakeStripe.Call checkout = STRIPE.calls("POST", "/v1/checkout/sessions").getFirst();
        assertThat(checkout.form())
            .containsEntry("mode", "setup")
            .containsEntry("success_url", "https://gymprint.test/settings/ai-usage?billing=done")
            .containsEntry("payment_method_types[0]", "card")
            .containsEntry("payment_method_types[1]", "sepa_debit")
            .containsEntry("payment_method_types[2]", "paypal");
        String customerId = customerOf(user);

        // Checkout abgeschlossen: Zahlungsmittel als Standard, Abo, KI-Trainer frei
        webhook("checkout.session.completed", Map.of("mode", "setup", "customer", customerId, "setup_intent", "seti_1")).andExpect(status().isNoContent());
        assertThat(STRIPE.calls("POST", "/v1/customers/" + customerId).getFirst().form()).containsEntry("invoice_settings[default_payment_method]", "pm_1");
        FakeStripe.Call subscription = STRIPE.calls("POST", "/v1/subscriptions").getFirst();
        assertThat(subscription.form()).containsEntry("items[0][price]", "price_ai").containsEntry("billing_cycle_anchor_config[day_of_month]", "1");
        assertThat(gate.blocked(user.ownerId())).isEmpty();
        assertThat(guard.check(user.ownerId(), AiPurpose.CHAT)).isNotNull();
        assertThat(jdbc.queryForObject("select status from billing_account where owner_id = ?", String.class, user.ownerId())).isEqualTo("active");

        mockMvc
            .perform(post("/api/billing/portal").with(user.login()).with(csrf()))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.url").value("https://billing.stripe.test/p/1"));
        assertThat(STRIPE.calls("POST", "/v1/billing_portal/sessions").getFirst().form()).containsEntry("return_url", "https://gymprint.test/settings/ai-usage");
    }

    @Test
    void theUsageOfADayReachesStripeExactlyOnceInEuroCentsWithTheRateStored(CapturedOutput output) throws Exception {
        TestUser user = subscribedUser();
        LocalDate today = LocalDate.now(ZONE);
        // 2,50 USD vorgestern, 1,000 001 USD gestern (Rest unter einem Cent geht weiter), heute zählt noch nicht
        cost(user, today.minusDays(2), "chat", 2_500_000);
        cost(user, today.minusDays(1), "chat", 1_000_001);
        cost(user, today.minusDays(1), "voice", 12_499);
        cost(user, today, "chat", 9_000_000);

        reporter.run();
        reporter.run();

        Map<String, String> events = STRIPE.meterEvents();
        assertThat(STRIPE.calls("POST", "/v1/billing/meter_events")).hasSize(2);
        // 2,50 USD / 1,25 = 2,00 EUR = 200 ct; 1,0125 USD / 1,25 = 0,81 EUR = 81 ct
        assertThat(events.values()).containsExactly("200", "81");
        FakeStripe.Call first = STRIPE.calls("POST", "/v1/billing/meter_events").getFirst();
        assertThat(first.form()).containsOnlyKeys("event_name", "payload[stripe_customer_id]", "payload[value]", "identifier", "timestamp");
        assertThat(first.idempotencyKey()).isEqualTo("meter-" + first.form().get("identifier"));
        assertThat(first.form().get("identifier")).doesNotContain(user.ownerId().toString());
        assertThat(
            jdbc.queryForList("select status from billing_usage_report where owner_id = ? and cents > 0", String.class, user.ownerId())
        ).containsOnly("sent");
        assertThat(jdbc.queryForObject("select rate from billing_usage_report where owner_id = ? and usage_date = ?", BigDecimal.class, user.ownerId(), java.sql.Date.valueOf(today.minusDays(1))))
            .isEqualByComparingTo("1.25");

        // Stripe nicht erreichbar: die Meldung bleibt offen und geht beim nächsten Lauf mit demselben Schlüssel
        cost(user, today.minusDays(3), "chat", 1_250_000);
        jdbc.update("delete from billing_usage_report where owner_id = ? and usage_date = ?", user.ownerId(), java.sql.Date.valueOf(today.minusDays(3)));
        STRIPE.reset();
        STRIPE.failNext(500);
        reporter.run();
        assertThat(jdbc.queryForObject("select status from billing_usage_report where owner_id = ? and usage_date = ?", String.class, user.ownerId(), java.sql.Date.valueOf(today.minusDays(3))))
            .isEqualTo("pending");
        reporter.run();
        assertThat(STRIPE.calls("POST", "/v1/billing/meter_events")).hasSize(2);
        assertThat(STRIPE.meterEvents()).hasSize(1).containsValue("100");
        assertThat(output.getAll()).doesNotContain(customerOf(user)).doesNotContain("sk_test_billing");
    }

    @Test
    void theFeeIsASeparateInvoiceLineSmallAmountsAreCarriedAtMostTwiceAndTheActualFeeIsSettled() throws Exception {
        TestUser user = subscribedUser();
        String customer = customerOf(user);

        // 3,00 EUR KI-Kosten mit SEPA: (3,00 + 0,35) / 0,993 = 3,3736 → 3,38 < 5,00: Übertrag
        STRIPE.paymentMethodType("sepa_debit");
        webhook("invoice.created", invoice("in_a", customer, 300)).andExpect(status().isNoContent());
        List<FakeStripe.Call> items = STRIPE.calls("POST", "/v1/invoiceitems");
        assertThat(items).hasSize(2);
        assertThat(items.get(0).form()).containsEntry("invoice", "in_a").containsEntry("amount", "-300");
        assertThat(items.get(1).form()).doesNotContainKey("invoice").containsEntry("amount", "300");

        STRIPE.reset();
        STRIPE.paymentMethodType("sepa_debit");
        webhook("invoice.created", invoice("in_b", customer, 320)).andExpect(status().isNoContent());
        assertThat(STRIPE.calls("POST", "/v1/invoiceitems")).hasSize(2);

        // dritter Monat in Folge: wird eingezogen, auch unter dem Mindestbetrag
        STRIPE.reset();
        STRIPE.paymentMethodType("sepa_debit");
        webhook("invoice.created", invoice("in_c", customer, 340)).andExpect(status().isNoContent());
        items = STRIPE.calls("POST", "/v1/invoiceitems");
        // (3,40 + 0,35) / 0,993 = 3,7764 → 3,78: Gebühr 38 ct
        assertThat(items).singleElement().satisfies(item -> {
            assertThat(item.form()).containsEntry("invoice", "in_c").containsEntry("amount", "38").containsEntry("description", "Zahlungsgebühr");
            assertThat(item.idempotencyKey()).isEqualTo("fee-in_c");
        });

        // Standardkarte über dem Mindestbetrag: (12,00 + 0,25) / 0,978 = 12,5256 → 12,53, Gebühr 53 ct
        STRIPE.reset();
        STRIPE.paymentMethodType("card");
        webhook("invoice.created", invoice("in_d", customer, 1200)).andExpect(status().isNoContent());
        assertThat(STRIPE.calls("POST", "/v1/invoiceitems")).singleElement().satisfies(item -> assertThat(item.form()).containsEntry("amount", "53"));

        // Tatsächlich Premiumkarte: 2,8 % + 0,25 = 35 + 25 = 60 ct, dazu Billing 0,7 % von 12,53 = 9 ct → 69 ct, 16 ct Ausgleich
        STRIPE.reset();
        STRIPE.paymentFee(60);
        webhook("invoice.paid", Map.of("id", "in_d", "customer", customer, "amount_paid", 1253, "status", "paid")).andExpect(status().isNoContent());
        assertThat(STRIPE.calls("POST", "/v1/invoiceitems")).singleElement().satisfies(item -> {
            assertThat(item.form()).doesNotContainKey("invoice").containsEntry("amount", "16").containsEntry("description", "Ausgleich Zahlungsgebühr");
        });
        assertThat(jdbc.queryForMap("select actual_fee_cents, adjustment_cents, status from billing_invoice where id = 'in_d'"))
            .containsEntry("actual_fee_cents", 69L)
            .containsEntry("adjustment_cents", 16L)
            .containsEntry("status", "paid");
        mockMvc.perform(get("/api/billing").with(user.login())).andExpect(jsonPath("$.lastPaidCents").value(1253));
    }

    @Test
    void anOpenInvoiceAfterTheLastAttemptBlocksTheCoachUntilItIsPaid() throws Exception {
        TestUser user = subscribedUser();
        String customer = customerOf(user);
        webhook("invoice.created", invoice("in_f", customer, 900)).andExpect(status().isNoContent());

        // Stripe versucht es noch einmal: keine Sperre
        webhook("invoice.payment_failed", Map.of("id", "in_f", "customer", customer, "amount_remaining", 925, "next_payment_attempt", 1_900_000_000L))
            .andExpect(status().isNoContent());
        assertThat(gate.blocked(user.ownerId())).isEmpty();

        // letzter Versuch gescheitert
        var failed = new java.util.HashMap<String, Object>(Map.of("id", "in_f", "customer", customer, "amount_remaining", 925));
        failed.put("next_payment_attempt", null);
        webhook("invoice.payment_failed", failed).andExpect(status().isNoContent());
        assertThat(gate.blocked(user.ownerId())).contains(AiUnavailableException.Reason.PAYMENT_OVERDUE);
        mockMvc.perform(get("/api/billing").with(user.login())).andExpect(jsonPath("$.status").value("overdue")).andExpect(jsonPath("$.openCents").value(925));
        assertThat(gate.openItems()).isPositive();

        webhook("invoice.paid", Map.of("id", "in_f", "customer", customer, "amount_paid", 925, "status", "paid")).andExpect(status().isNoContent());
        assertThat(gate.blocked(user.ownerId())).isEmpty();
        mockMvc.perform(get("/api/billing").with(user.login())).andExpect(jsonPath("$.status").value("active")).andExpect(jsonPath("$.openCents").value(0));
    }

    @Test
    void webhooksWithAnInvalidSignatureAreRejectedAndDuplicatesChangeNothing() throws Exception {
        TestUser user = subscribedUser();
        String customer = customerOf(user);
        byte[] body = event("evt_dup_" + UUID.randomUUID(), "invoice.created", invoice("in_" + UUID.randomUUID(), customer, 2000));

        mockMvc
            .perform(post("/api/public/billing/stripe/webhook").contentType(MediaType.APPLICATION_JSON).content(body).header("Stripe-Signature", StripeSignature.header(Instant.now().getEpochSecond(), body, "whsec_falsch")))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.errorKey").value("error.billing.signature"));
        mockMvc.perform(post("/api/public/billing/stripe/webhook").contentType(MediaType.APPLICATION_JSON).content(body)).andExpect(status().isBadRequest());
        assertThat(STRIPE.calls()).isEmpty();

        String signature = StripeSignature.header(Instant.now().getEpochSecond(), body, WEBHOOK_SECRET);
        // ohne Anmeldung, ohne CSRF-Token und ohne Einwilligung
        mockMvc.perform(post("/api/public/billing/stripe/webhook").contentType(MediaType.APPLICATION_JSON).content(body).header("Stripe-Signature", signature)).andExpect(status().isNoContent());
        mockMvc.perform(post("/api/public/billing/stripe/webhook").contentType(MediaType.APPLICATION_JSON).content(body).header("Stripe-Signature", signature)).andExpect(status().isNoContent());
        assertThat(STRIPE.calls("POST", "/v1/invoiceitems")).hasSize(1);
    }

    @Test
    void theAdministratorCanSuspendAndResumeThePassThroughAndEveryChangeIsRecorded() throws Exception {
        TestUser admin = newUser();
        TestUser member = newUser();
        TestUser withoutPayment = newUser();
        var adminLogin = org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors
            .oidcLogin()
            .idToken(token -> token.subject(admin.subject()))
            .authorities(new SimpleGrantedAuthority(AuthoritiesConstants.ADMIN));

        // Ohne Zahlungsmittel aussetzen: sofort frei, kein Zahlungsmittel nötig
        assertThat(gate.blocked(withoutPayment.ownerId())).isPresent();
        mockMvc
            .perform(put("/api/admin/billing/members/{id}/pass-through", withoutPayment.ownerId()).with(adminLogin).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"passThrough\":false}"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.passThrough").value(false));
        assertThat(gate.blocked(withoutPayment.ownerId())).isEmpty();
        mockMvc.perform(get("/api/billing").with(withoutPayment.login())).andExpect(jsonPath("$.passThrough").value(false));
        mockMvc
            .perform(post("/api/billing/checkout").with(withoutPayment.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"termsVersion\":1}"))
            .andExpect(status().isConflict());

        // Mit Abo: ab heute ausgesetzt, Verbrauch bis gestern wird noch abgerechnet, ab heute nicht mehr
        subscribe(member);
        LocalDate today = LocalDate.now(ZONE);
        jdbc.update("update billing_account set subscribed_on = ? where owner_id = ?", java.sql.Date.valueOf(today.minusDays(5)), member.ownerId());
        cost(member, today.minusDays(1), "chat", 1_250_000);
        mockMvc
            .perform(put("/api/admin/billing/members/{id}/pass-through", member.ownerId()).with(adminLogin).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"passThrough\":false,\"effectiveFrom\":\"" + today + "\"}"))
            .andExpect(status().isOk());
        reporter.run();
        assertThat(STRIPE.meterEvents()).containsValue("100");

        // Am nächsten Tag (simuliert: Zeitraum ab gestern) zählt nichts mehr
        STRIPE.reset();
        jdbc.update("update billing_exemption set starts_on = ? where owner_id = ?", java.sql.Date.valueOf(today.minusDays(2)), member.ownerId());
        jdbc.update("delete from billing_usage_report where owner_id = ? and usage_date = ?", member.ownerId(), java.sql.Date.valueOf(today.minusDays(1)));
        reporter.run();
        assertThat(STRIPE.meterEvents()).isEmpty();
        assertThat(jdbc.queryForObject("select status from billing_usage_report where owner_id = ? and usage_date = ?", String.class, member.ownerId(), java.sql.Date.valueOf(today.minusDays(1))))
            .isEqualTo("exempt");
        // Erfassung aus #254 läuft weiter
        mockMvc.perform(get("/api/ai/usage").with(member.login())).andExpect(jsonPath("$.months[-1].costMicros").isNumber());

        // wieder einschalten
        mockMvc
            .perform(put("/api/admin/billing/members/{id}/pass-through", member.ownerId()).with(adminLogin).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"passThrough\":true}"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.passThrough").value(true));
        assertThat(jdbc.queryForList("select action from admin_audit_event where target_id = ? order by created_at", String.class, member.ownerId()))
            .containsExactly("billing.pass-through.suspended", "billing.pass-through.resumed");

        mockMvc
            .perform(get("/api/admin/billing").with(adminLogin))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.enabled").value(true));
        // nur für Administratoren
        mockMvc.perform(get("/api/admin/billing").with(member.login())).andExpect(status().isForbidden());
        mockMvc
            .perform(put("/api/admin/billing/members/{id}/pass-through", UUID.randomUUID()).with(adminLogin).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"passThrough\":false}"))
            .andExpect(status().isNotFound());
    }

    @Test
    void deletingTheAccountReportsTheOpenUsageAndCancelsTheSubscription() throws Exception {
        TestUser user = subscribedUser();
        String customer = customerOf(user);
        String subscription = jdbc.queryForObject("select stripe_subscription_id from billing_account where owner_id = ?", String.class, user.ownerId());
        LocalDate today = LocalDate.now(ZONE);
        cost(user, today, "chat", 2_500_000);

        tx.executeWithoutResult(status -> registry.deleteAll(user.ownerId()));
        assertThat(jdbc.queryForObject("select count(*) from billing_account where owner_id = ?", Long.class, user.ownerId())).isZero();
        assertThat(jdbc.queryForObject("select count(*) from billing_usage_report where owner_id = ?", Long.class, user.ownerId())).isZero();

        reporter.run();
        assertThat(STRIPE.calls("POST", "/v1/billing/meter_events")).singleElement().satisfies(call -> {
            assertThat(call.form()).containsEntry("payload[stripe_customer_id]", customer).containsEntry("payload[value]", "200");
        });
        assertThat(STRIPE.calls("DELETE", "/v1/subscriptions/" + subscription)).singleElement().satisfies(call -> assertThat(call.form()).containsEntry("invoice_now", "true"));
        assertThat(jdbc.queryForObject("select count(*) from billing_closure where stripe_customer_id = ?", Long.class, customer)).isZero();

        // Schlussrechnung ohne Konto: Gebühr ohne Übertrag
        STRIPE.reset();
        webhook("invoice.created", invoice("in_final_" + UUID.randomUUID(), customer, 200)).andExpect(status().isNoContent());
        assertThat(STRIPE.calls("POST", "/v1/invoiceitems")).singleElement().satisfies(item -> assertThat(item.form().get("description")).isEqualTo("Zahlungsgebühr"));
    }

    // --- Hilfen ---

    private TestUser subscribedUser() throws Exception {
        TestUser user = newUser();
        subscribe(user);
        LocalDate today = LocalDate.now(ZONE);
        jdbc.update("update billing_account set subscribed_on = ? where owner_id = ?", java.sql.Date.valueOf(today.minusDays(10)), user.ownerId());
        STRIPE.reset();
        return user;
    }

    private void subscribe(TestUser user) throws Exception {
        mockMvc
            .perform(post("/api/billing/checkout").with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"termsVersion\":1}"))
            .andExpect(status().isOk());
        webhook("checkout.session.completed", Map.of("mode", "setup", "customer", customerOf(user), "setup_intent", "seti_1")).andExpect(status().isNoContent());
    }

    private String customerOf(TestUser user) {
        return jdbc.queryForObject("select stripe_customer_id from billing_account where owner_id = ?", String.class, user.ownerId());
    }

    private void cost(TestUser user, LocalDate day, String kind, long micros) {
        jdbc.update(
            """
            insert into ai_usage_cost (owner_id, usage_date, kind, model, calls, input_tokens, cache_write_tokens, cache_read_tokens, output_tokens, cost_micros, unpriced_calls, currency, updated_at)
            values (?, ?, ?, 'm', 1, 1, 0, 0, 1, ?, 0, 'USD', now())
            """,
            user.ownerId(),
            java.sql.Date.valueOf(day),
            kind,
            micros
        );
    }

    private static Map<String, Object> invoice(String id, String customer, long subtotal) {
        return Map.of("id", id, "customer", customer, "status", "draft", "subtotal", subtotal, "currency", "eur");
    }

    private byte[] event(String id, String type, Map<String, Object> object) throws Exception {
        return new tools.jackson.databind.json.JsonMapper().writeValueAsBytes(Map.of("id", id, "type", type, "data", Map.of("object", object)));
    }

    private org.springframework.test.web.servlet.ResultActions webhook(String type, Map<String, Object> object) throws Exception {
        byte[] body = event("evt_" + UUID.randomUUID(), type, object);
        return mockMvc.perform(
            post("/api/public/billing/stripe/webhook")
                .contentType(MediaType.APPLICATION_JSON)
                .content(body)
                .header("Stripe-Signature", StripeSignature.header(Instant.now().getEpochSecond(), body, WEBHOOK_SECRET))
        );
    }

    @SuppressWarnings("unused")
    private static String text(byte[] bytes) {
        return new String(bytes, StandardCharsets.UTF_8);
    }
}
