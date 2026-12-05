package app.gymprint.billing.service;

import app.gymprint.ai.service.AiCostService;
import app.gymprint.billing.repository.BillingAccountStore;
import app.gymprint.billing.repository.BillingAccountStore.Account;
import app.gymprint.billing.repository.BillingAccountStore.Exemption;
import app.gymprint.billing.repository.BillingRecordStore;
import app.gymprint.billing.repository.BillingRecordStore.Closure;
import app.gymprint.billing.repository.BillingRecordStore.Pending;
import app.gymprint.billing.repository.BillingRecordStore.Report;
import app.gymprint.billing.repository.ExchangeRateStore;
import java.io.IOException;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.stream.Collectors;
import net.javacrumbs.shedlock.spring.annotation.SchedulerLock;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.transaction.support.TransactionTemplate;

/**
 * Meldet den Verbrauch an Stripe (#255, ADR 0112): je Person mit Abo und Tag genau eine Meldung
 * ({@code billing_usage_report}, Schlüssel Person + Tag), sobald der Tag in der Zeitzone der Person vorbei ist.
 *
 * <ol>
 *   <li>Kosten des Tages aus {@link AiCostService#daily} in Euro mit dem Referenzkurs der EZB vom Verbrauchstag
 *       (gespeichert in der Meldung); der Rest unter einem Cent wandert in den nächsten Tag ({@code carry_micros}).
 *   <li>Die Meldung wird zuerst gespeichert ({@code pending}), dann als Meter-Event gesendet ({@code sent}). Stripe zählt
 *       den {@code identifier} nur einmal; eine Wiederholung nach einem Fehler schickt denselben Schlüssel.
 *   <li>Tage mit ausgesetzter Kostenweitergabe werden {@code exempt}, Tage ohne Kosten {@code empty}: nichts geht an
 *       Stripe.
 * </ol>
 *
 * Danach schließt der Lauf gelöschte Konten ab ({@code billing_closure}: letzten Verbrauch melden, Abo kündigen). An
 * Stripe gehen nur Kundennummer, Betrag in Cent und der Schlüssel (TNFA-05).
 */
@Component
public class BillingReporter {

    private static final Logger LOG = LoggerFactory.getLogger(BillingReporter.class);

    /** EZB-Kurse höchstens so oft nachladen. */
    static final Duration RATE_REFRESH = Duration.ofHours(1);

    private final BillingProperties properties;
    private final BillingAccountStore accounts;
    private final BillingRecordStore records;
    private final ExchangeRateStore rates;
    private final EcbRates ecb;
    private final BillingAccounts rules;
    private final AiCostService costs;
    private final StripeClient stripe;
    private final TransactionTemplate transactions;
    private final Clock clock;
    private volatile Instant lastRateRefresh = Instant.EPOCH;

    BillingReporter(
        BillingProperties properties,
        BillingAccountStore accounts,
        BillingRecordStore records,
        ExchangeRateStore rates,
        EcbRates ecb,
        BillingAccounts rules,
        AiCostService costs,
        StripeClient stripe,
        TransactionTemplate transactions,
        Clock clock
    ) {
        this.properties = properties;
        this.accounts = accounts;
        this.records = records;
        this.rates = rates;
        this.ecb = ecb;
        this.rules = rules;
        this.costs = costs;
        this.stripe = stripe;
        this.transactions = transactions;
        this.clock = clock;
    }

    @Scheduled(cron = "${gymprint.billing.report-cron}", zone = "UTC")
    @SchedulerLock(name = "billing-report", lockAtMostFor = "PT30M", lockAtLeastFor = "PT1M")
    public void scheduled() {
        if (properties.enabled() && properties.configured()) {
            run();
        }
    }

    /** Ein Lauf: Tage vorbereiten, offene Meldungen senden, gelöschte Konten abschließen. */
    public void run() {
        for (Account account : accounts.subscribed()) {
            try {
                transactions.executeWithoutResult(status -> prepare(account.ownerId(), rules.today(account.ownerId())));
            } catch (RuntimeException e) {
                LOG.warn("Abrechnung: Tage einer Person nicht vorbereitet ({})", e.getClass().getSimpleName());
            }
        }
        sendPending();
        closeAccounts();
    }

    /** Deterministischer Schlüssel des Meter-Events für Person und Tag (keine Profil-ID im Klartext an Stripe). */
    static UUID identifier(UUID ownerId, LocalDate day) {
        return UUID.nameUUIDFromBytes(("gymprint-usage:" + ownerId + ":" + day).getBytes(StandardCharsets.UTF_8));
    }

    /**
     * Legt die Meldungen der noch nicht gemeldeten Tage einer Person vor {@code today} an (im Lauf: heute in der Zone
     * der Person; bei der Kontolöschung: morgen, damit auch der laufende Tag abgerechnet wird).
     */
    void prepare(UUID ownerId, LocalDate today) {
        Account account = accounts.lock(ownerId).orElse(null);
        if (account == null || account.subscriptionId() == null || account.subscribedOn() == null) {
            return;
        }
        LocalDate first = account.subscribedOn();
        if (first.isBefore(today.minusDays(properties.lookbackDays()))) {
            first = today.minusDays(properties.lookbackDays());
        }
        if (!first.isBefore(today)) {
            return;
        }
        Set<LocalDate> reported = records.reportedDays(ownerId, first, today);
        List<Exemption> exemptions = accounts.exemptions(ownerId);
        Map<LocalDate, List<AiCostService.DayCost>> byDay = costs
            .daily(ownerId, first, today)
            .stream()
            .collect(Collectors.groupingBy(AiCostService.DayCost::date));
        long carry = account.carryMicros();
        Instant now = clock.instant();
        for (LocalDate day = first; day.isBefore(today); day = day.plusDays(1)) {
            if (reported.contains(day)) {
                continue;
            }
            List<AiCostService.DayCost> dayCosts = byDay.getOrDefault(day, List.of());
            long micros = dayCosts.stream().mapToLong(AiCostService.DayCost::costMicros).sum();
            String currency = dayCosts.isEmpty() ? properties.currency() : dayCosts.getFirst().currency();
            if (!BillingAccounts.passThrough(exemptions, day)) {
                records.insert(new Report(ownerId, day, micros, currency, null, 0, 0, identifier(ownerId, day), BillingRecordStore.EXEMPT, now, null));
                continue;
            }
            Optional<Converted> converted = toEuro(dayCosts, day);
            if (converted.isEmpty()) {
                // Kurs fehlt noch: dieser und alle späteren Tage im nächsten Lauf (Übertrag bleibt in Reihenfolge)
                break;
            }
            long total = carry + converted.get().eurMicros();
            long cents = Math.max(0, total / 10_000);
            carry = total - cents * 10_000;
            records.insert(
                new Report(
                    ownerId,
                    day,
                    micros,
                    currency,
                    converted.get().rate(),
                    converted.get().eurMicros(),
                    cents,
                    identifier(ownerId, day),
                    cents > 0 ? BillingRecordStore.PENDING : BillingRecordStore.EMPTY,
                    now,
                    null
                )
            );
        }
        if (carry != account.carryMicros()) {
            accounts.setCarry(ownerId, carry, now);
        }
    }

    private record Converted(long eurMicros, BigDecimal rate) {}

    private Optional<Converted> toEuro(List<AiCostService.DayCost> dayCosts, LocalDate day) {
        long eur = 0;
        BigDecimal used = null;
        String billing = properties.currency().toUpperCase(Locale.ROOT);
        for (AiCostService.DayCost cost : dayCosts) {
            if (cost.costMicros() == 0) {
                continue;
            }
            if (billing.equalsIgnoreCase(cost.currency())) {
                eur += cost.costMicros();
                continue;
            }
            Optional<BigDecimal> rate = rate(day, cost.currency());
            if (rate.isEmpty()) {
                return Optional.empty();
            }
            used = rate.get();
            eur += BillingFees.toEurMicros(cost.costMicros(), rate.get());
        }
        return Optional.of(new Converted(eur, used));
    }

    private Optional<BigDecimal> rate(LocalDate day, String currency) {
        Optional<BigDecimal> rate = rates.rateOn(day, currency);
        if (rate.isPresent()) {
            return rate;
        }
        Instant now = clock.instant();
        if (Duration.between(lastRateRefresh, now).compareTo(RATE_REFRESH) >= 0) {
            lastRateRefresh = now;
            try {
                ecb.refresh();
            } catch (IOException | RuntimeException e) {
                LOG.warn("Referenzkurse der EZB nicht geladen ({})", e.getClass().getSimpleName());
            }
            return rates.rateOn(day, currency);
        }
        return Optional.empty();
    }

    private void sendPending() {
        for (Pending pending : records.pending()) {
            try {
                stripe.meterEvent(pending.customerId(), pending.cents(), pending.identifier().toString(), clock.instant());
                records.markSent(pending.ownerId(), pending.date(), clock.instant());
            } catch (StripeException e) {
                LOG.warn("Meldung an Stripe offen: {}", e.getMessage());
            }
        }
    }

    private void closeAccounts() {
        for (Closure closure : new ArrayList<>(records.closures())) {
            try {
                if (closure.cents() > 0) {
                    stripe.meterEvent(closure.customerId(), closure.cents(), closure.identifier().toString(), clock.instant());
                    records.closureReported(closure.id());
                }
                if (closure.subscriptionId() != null) {
                    try {
                        stripe.cancelSubscription(closure.subscriptionId());
                    } catch (StripeException e) {
                        // schon gekündigt
                        if (e.status() != 404) {
                            throw e;
                        }
                    }
                }
                records.deleteClosure(closure.id());
            } catch (StripeException e) {
                records.closureFailed(closure.id());
                LOG.warn("Abschluss eines gelöschten Kontos offen: {}", e.getMessage());
            }
        }
    }
}
