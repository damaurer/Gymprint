package app.gymprint.rival.service;

import app.gymprint.account.service.UserProfileService;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.rival.repository.RivalConnectionStore;
import app.gymprint.rival.repository.RivalPairingStore;
import app.gymprint.rival.repository.RivalPairingStore.DisplayRow;
import app.gymprint.rival.repository.RivalPairingStore.TokenRow;
import app.gymprint.web.ratelimit.RateLimitExceededException;
import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.NotFoundException;
import app.gymprint.web.rest.errors.ProblemTypes;
import jakarta.annotation.PreDestroy;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HexFormat;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.regex.Pattern;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

/**
 * Verbinden per QR-Code und Zahlencode (#116, docs/02 §3.8a Kopplung, FA-RIVAL-04 bis 07, E-68, E-70, ADR 0089).
 *
 * <ol>
 *   <li><b>Anzeigen</b> ({@link #start}, {@link #refresh}): 128 Bit Zufall als QR-Token (15 Sekunden) und ein
 *       sechsstelliger Zahlencode (60 Sekunden); gespeichert nur als SHA-256. Höchstens zwei gültige QR-Token und ein
 *       Zahlencode je Person, 10 Anzeigen je Stunde zu je 5 Minuten.
 *   <li><b>Einlösen</b> ({@link #redeem}): Einwilligung und Modus beider Seiten, einmalige Verwendung, Höchstzahl,
 *       Blockierung und Ausschluss; ein Zahlencode nur, wenn genau ein offener dazu passt, 5 Fehlversuche je 10 Minuten.
 *       Danach sind alle anderen Token der zeigenden Person ungültig und ihre Anzeige vorbei; sie erhält {@code scanned}.
 *   <li><b>Bestätigen</b> ({@link #confirm}) innerhalb von 2 Minuten; erst wenn beide bestätigt haben, entsteht in einer
 *       Transaktion die gegenseitige Verbindung, mit erneuter Prüfung. {@link #decline} und Fristablauf verwerfen den
 *       Vorgang, die Gegenseite erfährt nur {@code not-connected}.
 * </ol>
 *
 * Token und Codes stehen in keinem Protokoll (das QR-Token reist im Fragment der URL, beide nur im Body).
 */
@Service
public class RivalPairingService {

    private static final Logger LOG = LoggerFactory.getLogger(RivalPairingService.class);
    private static final Pattern TOKEN = Pattern.compile("[A-Za-z0-9_-]{22}");
    private static final Pattern CODE = Pattern.compile("\\d{6}");
    /** Ein neuer Zahlencode, wenn der alte in weniger als dieser Zeit abläuft (der Client holt rund 2 s vor dem Wechsel). */
    private static final Duration CODE_RENEWAL_LEAD = Duration.ofSeconds(3);

    private final RivalPairingStore pairings;
    private final RivalConnectionStore connections;
    private final RivalAccessPolicy access;
    private final RivalProperties properties;
    private final RivalPairingMetrics metrics;
    private final UserProfileService accounts;
    private final ApplicationEventPublisher events;
    private final TransactionTemplate tx;
    private final Clock clock;
    private final SecureRandom random = new SecureRandom();
    private final ScheduledExecutorService deadlines = Executors.newSingleThreadScheduledExecutor(Thread.ofVirtual().name("gp-rival-pairing-deadline").factory());

    private final SyncChangeRecorder changes;

    private final RivalCounters counters;
    private final RivalSettingsService settings;

    RivalPairingService(
        RivalPairingStore pairings,
        RivalConnectionStore connections,
        RivalAccessPolicy access,
        RivalProperties properties,
        RivalPairingMetrics metrics,
        UserProfileService accounts,
        ApplicationEventPublisher events,
        PlatformTransactionManager transactions,
        Clock clock,
        SyncChangeRecorder changes,
        RivalCounters counters,
        RivalSettingsService settings
    ) {
        this.counters = counters;
        this.settings = settings;
        this.changes = changes;
        this.pairings = pairings;
        this.connections = connections;
        this.access = access;
        this.properties = properties;
        this.metrics = metrics;
        this.accounts = accounts;
        this.events = events;
        this.tx = new TransactionTemplate(transactions);
        this.clock = clock;
    }

    @PreDestroy
    void shutdown() {
        deadlines.shutdownNow();
    }

    /**
     * Stand einer Anzeige. {@code code} ist nur gesetzt, wenn ein neuer Zahlencode entstanden ist (gespeichert wird nur die
     * Prüfsumme); sonst zeigt der Client den bisherigen bis {@code codeExpiresAt}.
     */
    public record DisplayDto(UUID displayId, String token, Instant tokenExpiresAt, String code, Instant codeExpiresAt, Instant displayEndsAt) {}

    /**
     * Ein Vorgang aus Sicht einer beteiligten Person: Rolle ({@code owner} zeigt, {@code scanner} hat eingelöst), Name der
     * Gegenseite, Frist, eigene und fremde Bestätigung, Zustand {@code pending}, {@code connected}, {@code not_connected}
     * oder {@code expired}.
     */
    public record PairingDto(UUID pairingId, String role, String name, Instant confirmDeadline, boolean confirmed, boolean otherConfirmed, String state) {}

    /** Einlösen mit QR-Token oder Zahlencode (genau eines). */
    public record RedeemCommand(String token, String code) {}

    private enum Failure {
        EXPIRED,
        DEADLINE,
        UNAVAILABLE,
        LIMIT,
        ALREADY_CONNECTED;

        GymprintException exception() {
            return switch (this) {
                case EXPIRED -> RivalErrors.pairingExpired();
                case DEADLINE -> RivalErrors.pairingDeadline();
                case UNAVAILABLE -> RivalErrors.pairingUnavailable();
                case LIMIT -> RivalErrors.limitReached();
                case ALREADY_CONNECTED -> RivalErrors.alreadyConnected();
            };
        }

        String reason() {
            return name().toLowerCase(java.util.Locale.ROOT);
        }
    }

    /** Ergebnis einer Transaktion: entweder ein Vorgang oder ein Fehler, dazu die Ereignisse für nach dem Commit. */
    private record Outcome(PairingDto pairing, Failure failure, List<RivalPairingNotice> notices) {
        static Outcome ok(PairingDto pairing, List<RivalPairingNotice> notices) {
            return new Outcome(pairing, null, notices);
        }

        static Outcome failed(Failure failure, List<RivalPairingNotice> notices) {
            return new Outcome(null, failure, notices);
        }
    }

    private PairingDto finish(Outcome outcome, String failedMetric) {
        outcome.notices().forEach(events::publishEvent);
        if (outcome.failure() != null) {
            metrics.failed(failedMetric == null ? outcome.failure().reason() : failedMetric);
            throw outcome.failure().exception();
        }
        return outcome.pairing();
    }

    // --- 1. Anzeigen

    /** „Meinen Code zeigen“: neue Anzeige mit QR-Token und Zahlencode; laufende Anzeigen der Person enden. */
    public DisplayDto start(UUID ownerId) {
        return tx.execute(status -> {
            access.requireActive(ownerId);
            // Gleichzeitige Anfragen derselben Person nacheinander, damit die Grenze je Stunde hält
            connections.lockProfiles(List.of(ownerId));
            Instant now = now();
            List<Instant> recent = pairings.displayStartsSince(ownerId, now.minus(Duration.ofHours(1)));
            if (recent.size() >= properties.pairing().displaysPerHour()) {
                throw new RateLimitExceededException(retryAfter(recent.getFirst().plus(Duration.ofHours(1)), now));
            }
            pairings.endDisplays(ownerId, now);
            pairings.deleteAllOpenTokens(ownerId);
            UUID displayId = UUID.randomUUID();
            Instant endsAt = now.plus(properties.pairing().displayDuration());
            pairings.insertDisplay(displayId, ownerId, now, endsAt);
            metrics.started();
            return issue(ownerId, new DisplayRow(displayId, ownerId, now, endsAt), now);
        });
    }

    /** Nächster QR-Token der Anzeige (der Client holt ihn rund 2 Sekunden vor dem Wechsel), bei Bedarf neuer Zahlencode. */
    public DisplayDto refresh(UUID ownerId, UUID displayId) {
        return tx.execute(status -> {
            DisplayRow display = pairings.lockDisplay(displayId, ownerId).orElseThrow(NotFoundException::new);
            access.requireActive(ownerId);
            Instant now = now();
            if (!display.endsAt().isAfter(now)) {
                throw RivalErrors.displayEnded();
            }
            return issue(ownerId, display, now);
        });
    }

    /** Code ausgeblendet oder Bildschirm verlassen: keine gültigen Token mehr, die Anzeige ist vorbei. */
    public void stop(UUID ownerId, UUID displayId) {
        tx.executeWithoutResult(status -> {
            pairings.lockDisplay(displayId, ownerId).orElseThrow(NotFoundException::new);
            Instant now = now();
            pairings.endDisplays(ownerId, now);
            pairings.deleteAllOpenTokens(ownerId);
        });
    }

    private DisplayDto issue(UUID ownerId, DisplayRow display, Instant now) {
        // Höchstens zwei gültige QR-Token: der neueste bisherige (für einen Scan im Augenblick des Wechsels) und der neue
        List<TokenRow> open = pairings.openTokens(ownerId, RivalPairingStore.QR, now);
        pairings.deleteOpenTokens(ownerId, RivalPairingStore.QR, open.isEmpty() ? List.of() : List.of(open.getFirst().id()));
        String token = Base64.getUrlEncoder().withoutPadding().encodeToString(bytes(16));
        // Kein Token gilt über das Ende der Anzeige hinaus (je Anzeige höchstens 5 Minuten)
        Instant tokenExpiresAt = earliest(now.plus(properties.pairing().tokenValidity()), display.endsAt());
        pairings.insertToken(UUID.randomUUID(), ownerId, display.id(), RivalPairingStore.QR, hash(RivalPairingStore.QR, token), tokenExpiresAt, now);

        List<TokenRow> codes = pairings.openTokens(ownerId, RivalPairingStore.CODE, now);
        String code = null;
        Instant codeExpiresAt;
        if (codes.isEmpty() || codes.getFirst().expiresAt().isBefore(now.plus(CODE_RENEWAL_LEAD))) {
            pairings.deleteOpenTokens(ownerId, RivalPairingStore.CODE, List.of());
            code = "%06d".formatted(random.nextInt(1_000_000));
            codeExpiresAt = earliest(now.plus(properties.pairing().codeValidity()), display.endsAt());
            pairings.insertToken(UUID.randomUUID(), ownerId, display.id(), RivalPairingStore.CODE, hash(RivalPairingStore.CODE, code), codeExpiresAt, now);
        } else {
            codeExpiresAt = codes.getFirst().expiresAt();
        }
        return new DisplayDto(display.id(), token, tokenExpiresAt, code, codeExpiresAt, display.endsAt());
    }

    // --- 2. Einlösen

    /** QR-Token oder Zahlencode einlösen; Antwort: Vorgang mit dem Namen der zeigenden Person. */
    public PairingDto redeem(UUID scannerId, RedeemCommand command) {
        boolean byCode = command.code() != null;
        if (byCode == (command.token() != null)) {
            throw new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.VALIDATION, "error.validation");
        }
        Outcome outcome = tx.execute(status -> {
            access.requireActive(scannerId);
            Instant now = now();
            List<TokenRow> candidates;
            if (byCode) {
                // Gleichzeitige Versuche derselben Person nacheinander, sonst überholen parallele Anfragen die Zählung
                connections.lockProfiles(List.of(scannerId));
                Duration window = properties.pairing().codeFailureWindow();
                List<Instant> failures = pairings.failuresSince(scannerId, now.minus(window));
                if (failures.size() >= properties.pairing().codeFailures()) {
                    metrics.codeRateLimited();
                    throw new RateLimitExceededException(retryAfter(failures.getFirst().plus(window), now));
                }
                candidates = CODE.matcher(command.code()).matches() ? pairings.findRedeemable(RivalPairingStore.CODE, hash(RivalPairingStore.CODE, command.code()), now) : List.of();
                // Ein Zahlencode gilt nur, solange genau ein offener dazu passt
                if (candidates.size() != 1) {
                    pairings.insertFailure(scannerId, now);
                    metrics.codeFailure();
                    return Outcome.failed(Failure.EXPIRED, List.of());
                }
            } else {
                candidates = TOKEN.matcher(command.token()).matches() ? pairings.findRedeemable(RivalPairingStore.QR, hash(RivalPairingStore.QR, command.token()), now) : List.of();
                if (candidates.isEmpty()) {
                    return Outcome.failed(Failure.EXPIRED, List.of());
                }
            }
            // Erst die Anzeige, dann das Token sperren (wie Wechsel, Beenden und neue Anzeige), sonst droht ein Deadlock
            TokenRow found = candidates.getFirst();
            pairings.lockDisplay(found.displayId(), found.ownerId());
            TokenRow token = pairings.lockRedeemable(found.id(), now).orElse(null);
            if (token == null) {
                // Inzwischen eingelöst, ersetzt oder die Anzeige beendet
                return Outcome.failed(Failure.EXPIRED, List.of());
            }
            UUID ownerId = token.ownerId();
            Failure failure = check(ownerId, scannerId);
            if (failure != null) {
                return Outcome.failed(failure, List.of());
            }
            Instant deadline = now.plus(properties.pairing().confirmWindow());
            pairings.redeem(token.id(), scannerId, now, deadline);
            // Alle anderen offenen Token und der Zahlencode werden ungültig, die Anzeige wechselt nicht weiter
            pairings.deleteAllOpenTokens(ownerId);
            pairings.endDisplays(ownerId, now);
            String scannerName = accounts.get(scannerId).getDisplayName();
            PairingDto pairing = new PairingDto(token.id(), "scanner", accounts.get(ownerId).getDisplayName(), deadline, false, false, "pending");
            return Outcome.ok(pairing, List.of(new RivalPairingNotice(ownerId, RivalPairingNotice.SCANNED, token.id(), scannerName, deadline)));
        });
        PairingDto pairing = finish(outcome, null);
        metrics.redeemed(byCode);
        scheduleDeadline(pairing.pairingId(), pairing.confirmDeadline());
        return pairing;
    }

    /**
     * Darf zwischen beiden eine Verbindung entstehen? Die scannende Person ist schon geprüft. Gegenseite ohne gültige
     * Einwilligung, pausiert oder ausgeschlossen, Blockierung in beide Richtungen und die eigene Person ergeben dasselbe
     * „nicht möglich“.
     */
    private Failure check(UUID ownerId, UUID scannerId) {
        if (ownerId.equals(scannerId) || !access.isActive(ownerId) || !access.isActive(scannerId)) {
            return Failure.UNAVAILABLE;
        }
        var existing = connections.find(ownerId, scannerId);
        if (existing.isPresent()) {
            return RivalConnectionStore.BLOCKED.equals(existing.get().status()) ? Failure.UNAVAILABLE : Failure.ALREADY_CONNECTED;
        }
        // Wert aus der Administration (#121); eine Senkung trennt nichts, verhindert nur neue Verbindungen darüber
        int max = settings.maxRivals();
        if (connections.countConnected(scannerId) >= max || connections.countConnected(ownerId) >= max) {
            return Failure.LIMIT;
        }
        return null;
    }

    // --- 3. Bestätigen

    public PairingDto get(UUID personId, UUID pairingId) {
        TokenRow row = pairings.findPairing(pairingId, personId).orElseThrow(NotFoundException::new);
        access.requireConsent(personId);
        return dto(row, personId, now());
    }

    /** „Verbinden“ im Sheet; wenn beide bestätigt haben, entsteht die Verbindung. */
    public PairingDto confirm(UUID personId, UUID pairingId) {
        Outcome outcome = tx.execute(status -> {
            TokenRow row = pairings.lockPairing(pairingId, personId).orElseThrow(NotFoundException::new);
            access.requireConsent(personId);
            Instant now = now();
            UUID other = row.other(personId);
            if (RivalPairingStore.CONNECTED.equals(row.outcome())) {
                return Outcome.ok(dto(row, personId, now), List.of());
            }
            if (row.outcome() != null) {
                // Schon verworfen (und dabei gezählt): nach der Frist „Zeit abgelaufen“, sonst „nicht möglich“
                throw row.confirmDeadline().isAfter(now) ? RivalErrors.pairingUnavailable() : RivalErrors.pairingDeadline();
            }
            if (!row.confirmDeadline().isAfter(now)) {
                pairings.finish(row.id(), RivalPairingStore.NOT_CONNECTED);
                return Outcome.failed(Failure.DEADLINE, List.of(notice(other, RivalPairingNotice.NOT_CONNECTED, row.id())));
            }
            boolean owner = personId.equals(row.ownerId());
            pairings.confirm(row.id(), owner, now);
            boolean otherConfirmed = row.confirmedBy(other);
            if (!otherConfirmed) {
                PairingDto pending = new PairingDto(row.id(), owner ? "owner" : "scanner", name(other), row.confirmDeadline(), true, false, "pending");
                return Outcome.ok(pending, List.of(notice(other, RivalPairingNotice.CONFIRMED, row.id())));
            }
            // Beide haben bestätigt: in fester Reihenfolge sperren, erneut prüfen, anlegen
            connections.lockProfiles(List.of(row.ownerId(), row.scannerId()));
            Failure failure = check(row.ownerId(), row.scannerId());
            if (failure == Failure.ALREADY_CONNECTED) {
                failure = null;
            }
            if (failure != null) {
                pairings.finish(row.id(), RivalPairingStore.NOT_CONNECTED);
                return Outcome.failed(failure, List.of(notice(other, RivalPairingNotice.NOT_CONNECTED, row.id())));
            }
            if (connections.insertConfirmed(UUID.randomUUID(), row.ownerId(), row.scannerId(), now)) {
                counters.count(RivalCounters.CONNECTIONS, now);
                // Spiegel der Stummschaltung beider Seiten (#120): neu, nicht stumm
                changes.record(row.ownerId(), RivalContactService.MUTE_ENTITY, row.scannerId(), SyncChangeKind.CREATED, now.toEpochMilli());
                changes.record(row.scannerId(), RivalContactService.MUTE_ENTITY, row.ownerId(), SyncChangeKind.CREATED, now.toEpochMilli());
            }
            pairings.finish(row.id(), RivalPairingStore.CONNECTED);
            PairingDto connected = new PairingDto(row.id(), owner ? "owner" : "scanner", name(other), row.confirmDeadline(), true, true, "connected");
            return Outcome.ok(connected, List.of(notice(other, RivalPairingNotice.CONNECTED, row.id()), notice(personId, RivalPairingNotice.CONNECTED, row.id())));
        });
        PairingDto pairing = finish(outcome, null);
        if ("connected".equals(pairing.state())) {
            metrics.connected();
            LOG.info("Kontrahenten verbunden");
        }
        return pairing;
    }

    /** „Abbrechen“ auf einer Seite (auch nach der eigenen Zustimmung): der Vorgang ist verworfen. */
    public void decline(UUID personId, UUID pairingId) {
        Outcome outcome = tx.execute(status -> {
            TokenRow row = pairings.lockPairing(pairingId, personId).orElseThrow(NotFoundException::new);
            if (row.outcome() != null) {
                return Outcome.ok(null, List.of());
            }
            pairings.finish(row.id(), RivalPairingStore.NOT_CONNECTED);
            return Outcome.ok(null, List.of(notice(row.other(personId), RivalPairingNotice.NOT_CONNECTED, row.id())));
        });
        if (!outcome.notices().isEmpty()) {
            metrics.failed("declined");
        }
        finish(outcome, null);
    }

    /** Frist vorbei, ohne dass beide bestätigt haben: beide erfahren {@code not-connected}. */
    void expire(UUID pairingId) {
        List<RivalPairingNotice> notices = tx.execute(status -> {
            List<RivalPairingNotice> result = new ArrayList<>();
            TokenRow row = pairings.lockExpired(pairingId, now()).orElse(null);
            if (row != null) {
                pairings.finish(row.id(), RivalPairingStore.NOT_CONNECTED);
                result.add(notice(row.ownerId(), RivalPairingNotice.NOT_CONNECTED, row.id()));
                result.add(notice(row.scannerId(), RivalPairingNotice.NOT_CONNECTED, row.id()));
            }
            return result;
        });
        if (!notices.isEmpty()) {
            metrics.failed(Failure.DEADLINE.reason());
            notices.forEach(events::publishEvent);
        }
    }

    private void scheduleDeadline(UUID pairingId, Instant deadline) {
        long delay = Math.max(0, Duration.between(now(), deadline).toMillis()) + 500;
        try {
            deadlines.schedule(
                () -> {
                    try {
                        expire(pairingId);
                    } catch (RuntimeException e) {
                        LOG.warn("Ablauf eines Kopplungsvorgangs fehlgeschlagen: {}", e.getClass().getSimpleName());
                    }
                },
                delay,
                TimeUnit.MILLISECONDS
            );
        } catch (java.util.concurrent.RejectedExecutionException e) {
            // Beim Herunterfahren: der Client kennt die Frist, das Aufräumen entfernt den Vorgang
        }
    }

    private PairingDto dto(TokenRow row, UUID personId, Instant now) {
        UUID other = row.other(personId);
        String state;
        if (row.outcome() != null) {
            state = row.outcome();
        } else {
            state = row.confirmDeadline().isAfter(now) ? "pending" : "expired";
        }
        return new PairingDto(row.id(), personId.equals(row.ownerId()) ? "owner" : "scanner", name(other), row.confirmDeadline(), row.confirmedBy(personId), row.confirmedBy(other), state);
    }

    private String name(UUID person) {
        return accounts.get(person).getDisplayName();
    }

    /** Auf Mikrosekunden gekürzt wie in PostgreSQL, damit Antworten vor und nach dem Speichern gleich lauten. */
    private Instant now() {
        return clock.instant().truncatedTo(java.time.temporal.ChronoUnit.MICROS);
    }

    private static RivalPairingNotice notice(UUID recipient, String type, UUID pairingId) {
        return new RivalPairingNotice(recipient, type, pairingId, null, null);
    }

    private static Instant earliest(Instant first, Instant second) {
        return first.isBefore(second) ? first : second;
    }

    private static long retryAfter(Instant until, Instant now) {
        return Math.max(1, Duration.between(now, until).toSeconds() + 1);
    }

    private byte[] bytes(int length) {
        byte[] value = new byte[length];
        random.nextBytes(value);
        return value;
    }

    /** SHA-256 über Art und Wert; nur die Prüfsumme wird gespeichert. */
    static String hash(String kind, String value) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            return HexFormat.of().formatHex(digest.digest((kind + ":" + value).getBytes(StandardCharsets.UTF_8)));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }
}
