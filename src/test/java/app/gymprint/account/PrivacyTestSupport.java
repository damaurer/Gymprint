package app.gymprint.account;

import app.gymprint.account.service.PrivacyNoticeDto;
import app.gymprint.account.service.PrivacyNoticeService;

/** Hilfen für Tests mit neuen Fassungen der Datenschutzhinweise (#45). Daten bleiben stehen, Tests räumen nicht auf. */
public final class PrivacyTestSupport {

    private PrivacyTestSupport() {}

    /**
     * Aktiviert eine neue Fassung; ein liegengebliebener Entwurf (z. B. aus einem abgebrochenen Lauf mit
     * wiederverwendetem Container) wird dabei mit aktiviert.
     */
    public static PrivacyNoticeDto activateNewVersion(PrivacyNoticeService notices) {
        PrivacyNoticeDto draft = notices
            .list()
            .stream()
            .filter(notice -> notice.validFrom() == null)
            .findFirst()
            .orElseGet(() -> notices.createDraft("# Neue Fassung", "# New version"));
        return notices.activate(draft.id());
    }
}
