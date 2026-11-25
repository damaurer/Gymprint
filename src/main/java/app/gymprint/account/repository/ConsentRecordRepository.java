package app.gymprint.account.repository;

import app.gymprint.account.domain.ConsentRecord;
import app.gymprint.repository.OwnedRepository;
import java.util.Optional;
import java.util.UUID;

/** Bestätigungen der Datenschutzhinweise je Person (#45). */
public interface ConsentRecordRepository extends OwnedRepository<ConsentRecord> {
    /** Die zuletzt bestätigte Fassung der Person. */
    Optional<ConsentRecord> findFirstByOwnerIdOrderByNoticeVersionDescDecidedAtDesc(UUID ownerId);

    boolean existsByOwnerIdAndNoticeVersion(UUID ownerId, int noticeVersion);
}
