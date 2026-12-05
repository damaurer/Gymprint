package app.gymprint.account.web.rest;

import app.gymprint.account.service.PrivacyNoticeDto;
import app.gymprint.account.service.PrivacyNoticeService;
import app.gymprint.web.rest.errors.NotFoundException;
import java.time.Instant;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * Die aktuellen Datenschutzhinweise, ohne Anmeldung lesbar (#45): Die Willkommensseite und Keycloak können darauf
 * verweisen, und die App spiegelt sie für die Offline-Anzeige (FA-SET-11).
 */
@RestController
@RequestMapping("/api/public/privacy-notice")
public class PrivacyNoticeResource {

    private final PrivacyNoticeService notices;

    public PrivacyNoticeResource(PrivacyNoticeService notices) {
        this.notices = notices;
    }

    /** 404, solange keine Fassung aktiviert ist. */
    @GetMapping
    public PublicPrivacyNotice current() {
        return notices.current().map(PublicPrivacyNotice::of).orElseThrow(NotFoundException::new);
    }

    /** Markdown auf Deutsch und Englisch; die App wählt die Sprache selbst. */
    public record PublicPrivacyNotice(int noticeVersion, String textDe, String textEn, Instant validFrom) {
        static PublicPrivacyNotice of(PrivacyNoticeDto notice) {
            return new PublicPrivacyNotice(notice.noticeVersion(), notice.textDe(), notice.textEn(), notice.validFrom());
        }
    }
}
