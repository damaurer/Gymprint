package app.gymprint.account.service;

import app.gymprint.account.repository.AccountActivityStore;
import app.gymprint.repository.DailyCounterStore;
import java.time.Clock;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.support.TransactionTemplate;

/**
 * Aktive Konten für die Kennzahlen (#103, FA-ADM-05, docs/07 12.6): Die erste Anfrage einer angemeldeten Person an einem
 * Tag (UTC) setzt {@code user_profile.last_seen_on} und zählt den Tageszähler {@code accounts.active} hoch. Je Person und
 * Tag höchstens ein Schreibzugriff (Merkliste im Speicher); ein Fehler hier bricht keine Anfrage ab.
 */
@Service
public class AccountActivityService {

    /** Tageszähler der täglich aktiven Konten. */
    public static final String ACTIVE_COUNTER = "accounts.active";

    private static final Logger LOG = LoggerFactory.getLogger(AccountActivityService.class);

    private final AccountActivityStore store;
    private final DailyCounterStore counters;
    private final Clock clock;
    private final TransactionTemplate tx;
    private final Map<UUID, LocalDate> seen = new ConcurrentHashMap<>();
    private volatile LocalDate seenDay;

    AccountActivityService(AccountActivityStore store, DailyCounterStore counters, Clock clock, PlatformTransactionManager transactions) {
        this.store = store;
        this.counters = counters;
        this.clock = clock;
        this.tx = new TransactionTemplate(transactions);
        // Eigene Transaktion: der Aufruf kann aus einer lesenden Transaktion kommen
        this.tx.setPropagationBehavior(TransactionDefinition.PROPAGATION_REQUIRES_NEW);
    }

    /** Die Person {@code ownerId} hat heute eine Anfrage gestellt. */
    public void touch(UUID ownerId) {
        LocalDate today = LocalDate.ofInstant(clock.instant(), ZoneOffset.UTC);
        if (!today.equals(seenDay)) {
            seen.clear();
            seenDay = today;
        }
        if (today.equals(seen.get(ownerId))) {
            return;
        }
        try {
            tx.executeWithoutResult(status -> {
                if (store.markSeen(ownerId, today)) {
                    counters.increment(today, ACTIVE_COUNTER);
                }
            });
            seen.put(ownerId, today);
        } catch (RuntimeException e) {
            LOG.warn("Aktivität nicht vermerkt ({})", e.getClass().getSimpleName());
        }
    }

    /** Konten mit einer Anfrage in den letzten {@code days} Tagen (heute eingeschlossen). */
    public long activeAccounts(int days) {
        LocalDate today = LocalDate.ofInstant(clock.instant(), ZoneOffset.UTC);
        return store.countSeenSince(today.minusDays(Math.max(1, days) - 1L));
    }
}
