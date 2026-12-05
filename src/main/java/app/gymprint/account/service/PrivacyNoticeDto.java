package app.gymprint.account.service;

import app.gymprint.account.domain.PrivacyNoticeVersion;
import java.time.Instant;
import java.util.UUID;

/**
 * Eine Fassung der Datenschutzhinweise mit beiden Sprachen; der Client wählt die Sprache selbst und spiegelt beide
 * für die Offline-Anzeige (#45). {@code validFrom} ist bei Entwürfen {@code null}.
 */
public record PrivacyNoticeDto(UUID id, long version, int noticeVersion, String textDe, String textEn, Instant validFrom) {
    public static PrivacyNoticeDto of(PrivacyNoticeVersion notice) {
        return new PrivacyNoticeDto(
            notice.getId(),
            notice.getVersion(),
            notice.getNoticeVersion(),
            notice.getTextDe(),
            notice.getTextEn(),
            notice.getValidFrom()
        );
    }
}
