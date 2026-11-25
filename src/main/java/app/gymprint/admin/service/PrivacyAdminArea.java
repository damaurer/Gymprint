package app.gymprint.admin.service;

import app.gymprint.account.service.PrivacyNoticeService;
import org.springframework.stereotype.Component;

/** Bereich „Datenschutzhinweise“ (FA-ADM-03, #45); ein offener Entwurf zählt als offener Punkt. */
@Component
class PrivacyAdminArea implements AdminArea {

    static final String KEY = "privacy";

    private final PrivacyNoticeService notices;

    PrivacyAdminArea(PrivacyNoticeService notices) {
        this.notices = notices;
    }

    @Override
    public String key() {
        return KEY;
    }

    @Override
    public long openItems() {
        return notices.openDrafts();
    }
}
