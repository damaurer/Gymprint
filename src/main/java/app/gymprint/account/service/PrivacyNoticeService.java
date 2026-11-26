package app.gymprint.account.service;

import app.gymprint.account.domain.PrivacyNoticeVersion;
import app.gymprint.account.repository.PrivacyNoticeVersionRepository;
import app.gymprint.web.rest.errors.NotFoundException;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.orm.ObjectOptimisticLockingFailureException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

/**
 * Datenschutzhinweise lesen und versioniert pflegen (FA-AUTH-06, FA-ADM-03, #45). Es gibt höchstens einen Entwurf;
 * aktivierte Fassungen sind unveränderlich. Die aktuelle Nummer prüft jede Fachanfrage, deshalb hält der Dienst sie
 * kurz im Speicher; nach einer Aktivierung auf diesem Knoten sofort neu, auf anderen spätestens nach {@link #CACHE_TTL}.
 */
@Service
@Transactional(readOnly = true)
public class PrivacyNoticeService {

    static final Duration CACHE_TTL = Duration.ofSeconds(30);

    private static final Logger LOG = LoggerFactory.getLogger(PrivacyNoticeService.class);

    private final PrivacyNoticeVersionRepository notices;
    private final Clock clock;

    private volatile CachedVersion cached;

    public PrivacyNoticeService(PrivacyNoticeVersionRepository notices, Clock clock) {
        this.notices = notices;
        this.clock = clock;
    }

    /** Die aktuelle Fassung, z. B. für die öffentliche Anzeige; leer, solange keine aktiviert ist. */
    public Optional<PrivacyNoticeDto> current() {
        return notices.findFirstByValidFromIsNotNullOrderByNoticeVersionDesc().map(PrivacyNoticeDto::of);
    }

    /** Nummer der aktuellen Fassung; {@code null}, solange keine aktiviert ist. */
    public Integer currentVersion() {
        CachedVersion entry = cached;
        Instant now = clock.instant();
        if (entry == null || entry.loadedAt().plus(CACHE_TTL).isBefore(now)) {
            Integer version = notices
                .findFirstByValidFromIsNotNullOrderByNoticeVersionDesc()
                .map(PrivacyNoticeVersion::getNoticeVersion)
                .orElse(null);
            entry = new CachedVersion(version, now);
            cached = entry;
        }
        return entry.version();
    }

    /** Alle Fassungen für die Administration, neueste zuerst. */
    public List<PrivacyNoticeDto> list() {
        return notices.findAllByOrderByNoticeVersionDesc().stream().map(PrivacyNoticeDto::of).toList();
    }

    public PrivacyNoticeDto get(UUID id) {
        return PrivacyNoticeDto.of(require(id));
    }

    /** Offene Entwürfe für den Prüflisten-Zähler der Administration. */
    public long openDrafts() {
        return notices.countByValidFromIsNull();
    }

    /** Legt die nächste Fassung als Entwurf an; ein zweiter Entwurf neben einem offenen ist nicht erlaubt. */
    @Transactional
    public PrivacyNoticeDto createDraft(String textDe, String textEn) {
        if (notices.existsByValidFromIsNull()) {
            throw new PrivacyDraftExistsException();
        }
        int next = notices.findMaxNoticeVersion() + 1;
        PrivacyNoticeVersion draft = notices.saveAndFlush(new PrivacyNoticeVersion(UUID.randomUUID(), next, textDe, textEn));
        LOG.info("Entwurf der Datenschutzhinweise {} angelegt", next);
        return PrivacyNoticeDto.of(draft);
    }

    /** Ändert einen Entwurf, wenn {@code expectedVersion} dem gespeicherten Stand entspricht. */
    @Transactional
    public PrivacyNoticeDto changeDraft(UUID id, long expectedVersion, String textDe, String textEn) {
        PrivacyNoticeVersion draft = require(id);
        if (draft.isActivated()) {
            throw new PrivacyNoticeLockedException();
        }
        if (draft.getVersion() != expectedVersion) {
            throw new ObjectOptimisticLockingFailureException(PrivacyNoticeVersion.class, id);
        }
        draft.changeTexts(textDe, textEn);
        return PrivacyNoticeDto.of(notices.saveAndFlush(draft));
    }

    /**
     * Aktiviert einen Entwurf. Ab dann ist er die aktuelle Fassung, und alle müssen beim nächsten Online-Start erneut
     * zustimmen (FA-AUTH-06).
     */
    @Transactional
    public PrivacyNoticeDto activate(UUID id) {
        PrivacyNoticeVersion draft = require(id);
        if (draft.isActivated()) {
            throw new PrivacyNoticeLockedException();
        }
        draft.activate(clock.instant());
        PrivacyNoticeDto activated = PrivacyNoticeDto.of(notices.saveAndFlush(draft));
        cached = null;
        // Eine Anfrage zwischen hier und dem Commit läse noch die alte Fassung und hielte sie bis CACHE_TTL
        TransactionSynchronizationManager.registerSynchronization(
            new TransactionSynchronization() {
                @Override
                public void afterCommit() {
                    cached = null;
                }
            }
        );
        LOG.info("Datenschutzhinweise {} aktiviert", activated.noticeVersion());
        return activated;
    }

    private PrivacyNoticeVersion require(UUID id) {
        return notices.findById(id).orElseThrow(NotFoundException::new);
    }

    private record CachedVersion(Integer version, Instant loadedAt) {}
}
