package app.gymprint.billing.service;

import app.gymprint.admin.service.AdminAuditService;
import app.gymprint.billing.domain.BillingStatus;
import app.gymprint.billing.repository.BillingAccountStore;
import app.gymprint.billing.repository.BillingAccountStore.Account;
import app.gymprint.billing.repository.BillingAccountStore.Exemption;
import app.gymprint.billing.repository.BillingRecordStore;
import app.gymprint.billing.repository.BillingRecordStore.Report;
import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.NotFoundException;
import app.gymprint.web.rest.errors.ProblemTypes;
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Abrechnung in der Administration (#255, ADR 0112, FA-ADM-02): je Mitglied Zahlungsstatus, letzter Einzug, offener
 * Betrag und der Schalter „Kostenweitergabe“ mit Datum der Wirkung. Zahlungen selbst bearbeitet die Administration nur
 * im Stripe-Dashboard. Jede Änderung protokolliert {@link AdminAuditService} (Administrator, Zeitpunkt, Datum, ohne
 * Beträge).
 */
@Service
public class BillingAdminService {

    /** Wirkung höchstens so weit zurück (Stripe nimmt Meldungen bis 35 Tage) und voraus. */
    static final int MAX_DAYS_BACK = 30;
    static final int MAX_DAYS_AHEAD = 366;

    private final BillingProperties properties;
    private final BillingAccountStore accounts;
    private final BillingRecordStore records;
    private final BillingAccounts rules;
    private final AdminAuditService audit;
    private final JdbcTemplate jdbc;
    private final Clock clock;

    BillingAdminService(
        BillingProperties properties,
        BillingAccountStore accounts,
        BillingRecordStore records,
        BillingAccounts rules,
        AdminAuditService audit,
        JdbcTemplate jdbc,
        Clock clock
    ) {
        this.properties = properties;
        this.accounts = accounts;
        this.records = records;
        this.rules = rules;
        this.audit = audit;
        this.jdbc = jdbc;
        this.clock = clock;
    }

    /** Ein Mitglied: Konto-Angaben und Zahlen, keine Zahlungsmitteldaten. */
    public record Member(
        UUID id,
        String displayName,
        String email,
        boolean passThrough,
        LocalDate exemptSince,
        LocalDate passThroughFrom,
        String status,
        Instant lastPaidAt,
        Long lastPaidCents,
        long openCents
    ) {}

    /** Übersicht: Abrechnung an, Standard für neue Mitglieder, Mitglieder (offene Rechnungen zuerst). */
    public record Overview(boolean enabled, boolean configured, boolean passThroughDefault, String currency, List<Member> members) {}

    @Transactional(readOnly = true)
    public Overview overview() {
        Map<UUID, Account> byOwner = new HashMap<>();
        accounts.all().forEach(account -> byOwner.put(account.ownerId(), account));
        List<Member> members = jdbc
            .query(
                "select id, display_name, email from user_profile order by lower(display_name), id",
                (rs, row) -> member(rs.getObject(1, UUID.class), rs.getString(2), rs.getString(3), byOwner.get(rs.getObject(1, UUID.class)))
            )
            .stream()
            .sorted(Comparator.comparing((Member m) -> !BillingStatus.OVERDUE.wire().equals(m.status())))
            .toList();
        return new Overview(properties.enabled(), properties.configured(), properties.passThroughDefault(), properties.currency(), members);
    }

    private Member member(UUID id, String name, String email, Account account) {
        LocalDate today = rules.today(id);
        if (account == null) {
            boolean passThrough = properties.passThroughDefault();
            return new Member(id, name, email, passThrough, null, null, BillingStatus.NONE.wire(), null, null, 0);
        }
        List<Exemption> exemptions = accounts.exemptions(id);
        LocalDate since = BillingAccounts.exemptSince(exemptions, today);
        LocalDate upcoming = exemptions
            .stream()
            .filter(e -> e.covers(today) && e.endsOn() != null)
            .map(Exemption::endsOn)
            .findFirst()
            .orElse(null);
        return new Member(
            id,
            name,
            email,
            since == null,
            since,
            upcoming,
            account.status().wire(),
            account.lastPaidAt(),
            account.lastPaidCents(),
            account.openCents()
        );
    }

    /**
     * Kostenweitergabe einschalten oder aussetzen.
     *
     * @param effectiveFrom ab diesem Tag (Zone der Person); leer = heute
     * @param discardPending beim Aussetzen: noch nicht gemeldeten Verbrauch vor dem Tag verwerfen statt abrechnen
     */
    @Transactional
    public Member setPassThrough(UUID actorId, UUID memberId, boolean passThrough, LocalDate effectiveFrom, boolean discardPending) {
        Integer exists = jdbc.queryForObject("select count(*) from user_profile where id = ?", Integer.class, memberId);
        if (exists == null || exists == 0) {
            throw new NotFoundException();
        }
        LocalDate today = rules.today(memberId);
        LocalDate from = effectiveFrom == null ? today : effectiveFrom;
        if (from.isBefore(today.minusDays(MAX_DAYS_BACK)) || from.isAfter(today.plusDays(MAX_DAYS_AHEAD))) {
            throw new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.BAD_REQUEST, "error.billing.effectiveFrom");
        }
        Account account = rules.ensure(memberId);
        List<Exemption> exemptions = accounts.exemptions(memberId);
        boolean open = exemptions.stream().anyMatch(e -> e.endsOn() == null);
        Instant now = clock.instant();
        if (passThrough) {
            if (!open) {
                throw new GymprintException(HttpStatus.CONFLICT, ProblemTypes.CONFLICT, "error.billing.alreadyPassThrough");
            }
            accounts.closeExemption(memberId, from);
            audit.record(actorId, "billing.pass-through.resumed", "user_profile", memberId, "from=" + from);
        } else {
            if (open) {
                throw new GymprintException(HttpStatus.CONFLICT, ProblemTypes.CONFLICT, "error.billing.alreadyExempt");
            }
            accounts.openExemption(memberId, from, now);
            if (discardPending) {
                discardBefore(account, from, now);
            }
            audit.record(actorId, "billing.pass-through.suspended", "user_profile", memberId, "from=" + from + (discardPending ? ",discard" : ""));
        }
        Account current = accounts.find(memberId).orElse(account);
        String name = jdbc.queryForObject("select display_name from user_profile where id = ?", String.class, memberId);
        String email = jdbc.queryForObject("select email from user_profile where id = ?", String.class, memberId);
        return member(memberId, name, email, current);
    }

    /** Noch nicht gemeldete Tage vor {@code until} verwerfen ({@code discarded}) und den Übertrag unter einem Cent löschen. */
    private void discardBefore(Account account, LocalDate until, Instant now) {
        LocalDate first = Optional.ofNullable(account.subscribedOn()).orElse(until);
        LocalDate earliest = rules.today(account.ownerId()).minusDays(properties.lookbackDays());
        if (first.isBefore(earliest)) {
            first = earliest;
        }
        var reported = records.reportedDays(account.ownerId(), first, until);
        for (LocalDate day = first; day.isBefore(until); day = day.plusDays(1)) {
            if (!reported.contains(day)) {
                records.insert(
                    new Report(account.ownerId(), day, 0, properties.currency(), null, 0, 0, BillingReporter.identifier(account.ownerId(), day), BillingRecordStore.DISCARDED, now, null)
                );
            }
        }
        accounts.setCarry(account.ownerId(), 0, now);
    }
}
