package app.gymprint.account.service;

import app.gymprint.account.domain.ConsentRecord;
import app.gymprint.account.repository.ConsentRecordRepository;
import java.time.Clock;
import java.util.Optional;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** Einwilligung in die Datenschutzhinweise (FA-AUTH-06, #45): Stand abfragen, Bestätigung speichern. */
@Service
@Transactional(readOnly = true)
public class ConsentService {

    private final ConsentRecordRepository consents;
    private final PrivacyNoticeService notices;
    private final Clock clock;

    public ConsentService(ConsentRecordRepository consents, PrivacyNoticeService notices, Clock clock) {
        this.consents = consents;
        this.notices = notices;
        this.clock = clock;
    }

    public ConsentStatusDto status(UUID ownerId) {
        Integer current = notices.currentVersion();
        Optional<ConsentRecord> latest = consents.findFirstByOwnerIdOrderByNoticeVersionDescDecidedAtDesc(ownerId);
        Integer accepted = latest.map(ConsentRecord::getNoticeVersion).orElse(null);
        boolean required = current != null && (accepted == null || accepted < current);
        return new ConsentStatusDto(current, accepted, latest.map(ConsentRecord::getDecidedAt).orElse(null), required);
    }

    /** Hat die Person die Fassung {@code noticeVersion} bestätigt? */
    public boolean hasAccepted(UUID ownerId, int noticeVersion) {
        return consents.existsByOwnerIdAndNoticeVersion(ownerId, noticeVersion);
    }

    /**
     * Speichert die Bestätigung der gelesenen Fassung. Nur die aktuelle zählt; eine ältere (z. B. während des Lesens
     * abgelöst) ergibt einen Konflikt. Eine zweite Bestätigung derselben Fassung schreibt nichts.
     */
    @Transactional
    public ConsentStatusDto accept(UUID ownerId, int noticeVersion) {
        Integer current = notices.currentVersion();
        if (current == null || current != noticeVersion) {
            throw new ConsentOutdatedException();
        }
        if (!consents.existsByOwnerIdAndNoticeVersion(ownerId, noticeVersion)) {
            consents.saveAndFlush(new ConsentRecord(UUID.randomUUID(), ownerId, noticeVersion, clock.instant()));
        }
        return status(ownerId);
    }
}
