package app.gymprint.rival.service;

import app.gymprint.rival.domain.RivalProfile;
import app.gymprint.rival.repository.RivalConnectionStore;
import app.gymprint.rival.repository.RivalEventStore;
import app.gymprint.rival.repository.RivalPairingStore;
import app.gymprint.rival.repository.RivalProfileRepository;
import app.gymprint.rival.repository.RivalReportStore;
import app.gymprint.rival.repository.RivalSubjectStore;
import app.gymprint.sync.service.FieldClocks;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.annotation.Lazy;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

/**
 * Löschkaskade des Kontrahenten-Modus (#115, docs/02 §3.8a „Aufbewahrung und Löschung“, E-71). Widerruf und
 * Kontolöschung beenden alle Verbindungen und löschen eigene Mitteilungen und Reaktionen, auch bei den Kontrahenten;
 * Blockierungen bleiben beim Widerruf. Die Kontolöschung entfernt zusätzlich das Profil. Bloßes Ausschalten löscht nichts.
 *
 * <p>Wiederverwendet von der Kontolöschung ({@link RivalDataContributor}, #52) und der Datenschutzprüfung (#122).
 * Verbindungen und Kopplungen (#116) löschen {@link #revokeConsent} und {@link #eraseAccount} selbst; Mitteilungen (#118)
 * und Reaktionen (#119) hängen ihre Tabellen in {@link #eraseShared} ein.
 */
@Component
public class RivalDataEraser {

    private static final Logger LOG = LoggerFactory.getLogger(RivalDataEraser.class);

    private final RivalProfileRepository profiles;
    private final SyncChangeRecorder changes;
    private final Clock clock;
    private final RivalConnectionStore connections;
    private final RivalPairingStore pairings;
    private final ApplicationEventPublisher events;
    private final RivalEventStore rivalEvents;
    private final RivalReactionService reactions;
    private final RivalReportStore reports;
    private final RivalSubjectStore subjects;

    RivalDataEraser(
        RivalProfileRepository profiles,
        SyncChangeRecorder changes,
        Clock clock,
        RivalConnectionStore connections,
        RivalPairingStore pairings,
        ApplicationEventPublisher events,
        RivalEventStore rivalEvents,
        @Lazy RivalReactionService reactions,
        RivalReportStore reports,
        RivalSubjectStore subjects
    ) {
        this.reports = reports;
        this.subjects = subjects;
        this.reactions = reactions;
        this.rivalEvents = rivalEvents;
        this.connections = connections;
        this.events = events;
        this.pairings = pairings;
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
        eraseShared(ownerId, true);
        connections.deleteConnected(ownerId);
        erasePairings(ownerId, false);
        Instant now = clock.instant();
        profile.revokeConsent();
        // Ein älteres „einschalten“ aus der Warteschlange eines anderen Geräts gewinnt nicht mehr (es würde ohnehin abgelehnt)
        profile.changeFieldClock(FieldClocks.parse(profile.getFieldClock()).with("active", now).format());
        RivalProfile saved = profiles.saveAndFlush(profile);
        changes.record(ownerId, RivalProfileSyncHandler.ENTITY, saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
        LOG.info("Einwilligung in den Kontrahenten-Modus widerrufen");
    }

    /**
     * Kontolöschung (#52, FA-RIVAL-24): wie der Widerruf, zusätzlich Blockierungen durch die und gegen die Person, die
     * Nummer der Administration und das Profil; Meldungen bleiben mit Ergebnis, aber ohne die Person (#122).
     */
    @Transactional
    public void eraseAccount(UUID ownerId) {
        eraseShared(ownerId, false);
        connections.deleteAll(ownerId);
        // Meldungen behalten ihr Ergebnis: offene über die Person schließen, die Person steht in keiner mehr; eigene
        // bleiben ohne meldende Person für die Bearbeitung (#120, #122)
        reports.erase(ownerId, clock.instant());
        subjects.erase(ownerId);
        erasePairings(ownerId, true);
        profiles.deleteAllByOwnerId(ownerId);
    }

    /**
     * Löscht Token und Vorgänge der Person; die Gegenseite eines offenen Vorgangs erfährt nach dem Commit nur
     * {@code not-connected} (wie bei Ablehnung oder Fristablauf), statt beim nächsten Abruf ins Leere zu laufen.
     */
    private void erasePairings(UUID ownerId, boolean withLimits) {
        for (var open : pairings.openPairings(ownerId)) {
            events.publishEvent(new RivalPairingNotice(open.other(ownerId), RivalPairingNotice.NOT_CONNECTED, open.id(), null, null));
        }
        pairings.deleteAll(ownerId, withLimits);
    }

    /**
     * Was Widerruf und Kontolöschung gemeinsam entfernen: gemeinsamer Verlauf, eigene Ereignisse und Reaktionen (#118,
     * #119). Läuft vor dem Löschen der Verbindungen, damit der Verlauf noch je Verbindung zu finden ist. Verbindungen und
     * Kopplungen selbst löschen {@link #revokeConsent} (Sperren bleiben) und {@link #eraseAccount} (alles).
     */
    void eraseShared(UUID ownerId, boolean revoking) {
        // Reaktionen auf eigene Mitteilungen (Spiegel der Reagierenden erfahren es) und eigene Reaktionen (#119), dann
        // eigene Mitteilungen samt Zustellungen bei den Kontrahenten und Zustellungen an die Person (#118)
        reactions.eraseFor(ownerId, revoking);
        rivalEvents.deleteAll(ownerId);
        // Stummschaltungen enden mit den Verbindungen; die Spiegel beider Seiten erfahren es (#120)
        long version = clock.instant().toEpochMilli();
        for (RivalConnectionStore.ContactRow contact : connections.contacts(ownerId)) {
            changes.record(contact.other(), RivalContactService.MUTE_ENTITY, ownerId, SyncChangeKind.DELETED, version);
            if (revoking) {
                changes.record(ownerId, RivalContactService.MUTE_ENTITY, contact.other(), SyncChangeKind.DELETED, version);
            }
        }
    }
}
