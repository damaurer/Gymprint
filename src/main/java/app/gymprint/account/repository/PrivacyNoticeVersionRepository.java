package app.gymprint.account.repository;

import app.gymprint.account.domain.PrivacyNoticeVersion;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;

/** Fassungen der Datenschutzhinweise; global, ohne Eigentümer (#45). */
public interface PrivacyNoticeVersionRepository extends Repository<PrivacyNoticeVersion, UUID> {
    PrivacyNoticeVersion save(PrivacyNoticeVersion notice);

    PrivacyNoticeVersion saveAndFlush(PrivacyNoticeVersion notice);

    Optional<PrivacyNoticeVersion> findById(UUID id);

    /** Die aktuelle Fassung: aktiviert, höchste Nummer. */
    Optional<PrivacyNoticeVersion> findFirstByValidFromIsNotNullOrderByNoticeVersionDesc();

    /** Alle Fassungen für die Administration, neueste zuerst. */
    List<PrivacyNoticeVersion> findAllByOrderByNoticeVersionDesc();

    boolean existsByValidFromIsNull();

    long countByValidFromIsNull();

    @Query("select coalesce(max(p.noticeVersion), 0) from PrivacyNoticeVersion p")
    int findMaxNoticeVersion();
}
