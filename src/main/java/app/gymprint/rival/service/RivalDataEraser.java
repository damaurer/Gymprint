package app.gymprint.rival.service;

import app.gymprint.rival.domain.RivalProfile;
import app.gymprint.rival.repository.RivalProfileRepository;
import app.gymprint.sync.service.FieldClocks;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

/**
 * Löschkaskade des Kontrahenten-Modus (#115, docs/02 §3.8a „Aufbewahrung und Löschung“, E-71). Widerruf und
 * Kontolöschung beenden alle Verbindungen und löschen eigene Mitteilungen und Reaktionen, auch bei den Kontrahenten;
 * Blockierungen bleiben beim Widerruf. Die Kontolöschung entfernt zusätzlich das Profil. Bloßes Ausschalten löscht nichts.
 *
 * <p>Wiederverwendet von der Kontolöschung ({@link RivalDataContributor}, #52) und der Datenschutzprüfung (#122).
 * Verbindungen (#117), Mitteilungen (#118) und Reaktionen (#119) hängen ihre Tabellen in {@link #eraseShared} ein.
 */
@Component
public class RivalDataEraser {

    private static final Logger LOG = LoggerFactory.getLogger(RivalDataEraser.class);

    private final RivalProfileRepository profiles;
    private final SyncChangeRecorder changes;
    private final Clock clock;

    RivalDataEraser(RivalProfileRepository profiles, SyncChangeRecorder changes, Clock clock) {
        this.profiles = profiles;
        this.changes = changes;
        this.clock = clock;
    }

    /**
     * Widerruf (E-71): alle Verbindungen enden, eigene Mitteilungen und Reaktionen verschwinden auch bei den
     * Kontrahenten, Blockierungen bleiben; danach Modus aus und Einwilligung gelöscht. Ohne Einwilligung ändert sich nichts.
     */
    @Transactional
    public void revokeConsent(UUID ownerId) {
        RivalProfile profile = profiles.findByIdAndOwnerId(ownerId, ownerId).orElse(null);
        if (profile == null || profile.getConsentVersion() == null) {
            return;
        }
        eraseShared(ownerId);
        Instant now = clock.instant();
        profile.revokeConsent();
        // Ein älteres „einschalten“ aus der Warteschlange eines anderen Geräts gewinnt nicht mehr (es würde ohnehin abgelehnt)
        profile.changeFieldClock(FieldClocks.parse(profile.getFieldClock()).with("active", now).format());
        RivalProfile saved = profiles.saveAndFlush(profile);
        changes.record(ownerId, RivalProfileSyncHandler.ENTITY, saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
        LOG.info("Einwilligung in den Kontrahenten-Modus widerrufen");
    }

    /** Kontolöschung (#52): wie der Widerruf, zusätzlich Blockierungen der und an die Person und das Profil. */
    @Transactional
    public void eraseAccount(UUID ownerId) {
        eraseShared(ownerId);
        profiles.deleteAllByOwnerId(ownerId);
    }

    /**
     * Was Widerruf und Kontolöschung gemeinsam entfernen: Verbindungen samt gemeinsamem Verlauf, eigene Ereignisse und
     * Reaktionen. Die Tabellen dazu entstehen mit #117 bis #119; bis dahin gibt es nichts zu löschen.
     */
    void eraseShared(UUID ownerId) {
        // Verbindungen (#117), Mitteilungen (#118) und Reaktionen (#119) folgen
    }
}
