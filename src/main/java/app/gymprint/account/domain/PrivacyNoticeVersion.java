package app.gymprint.account.domain;

import app.gymprint.domain.AbstractEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

/**
 * Eine Fassung der Datenschutzhinweise (FA-AUTH-06, FA-ADM-03, #45), global für alle Personen. Texte als Markdown auf
 * Deutsch und Englisch. Ohne {@code validFrom} ist sie ein Entwurf und lässt sich ändern; mit dem Aktivieren wird sie
 * unveränderlich. Aktuell ist die aktivierte Fassung mit der höchsten Nummer.
 */
@Entity
@Table(name = "privacy_notice_version")
public class PrivacyNoticeVersion extends AbstractEntity {

    @Column(name = "notice_version", nullable = false, updatable = false)
    private int noticeVersion;

    @Column(name = "text_de", nullable = false)
    private String textDe;

    @Column(name = "text_en", nullable = false)
    private String textEn;

    @Column(name = "valid_from")
    private Instant validFrom;

    /** Nur für JPA. */
    protected PrivacyNoticeVersion() {}

    public PrivacyNoticeVersion(UUID id, int noticeVersion, String textDe, String textEn) {
        super(id);
        this.noticeVersion = noticeVersion;
        this.textDe = Objects.requireNonNull(textDe, "textDe");
        this.textEn = Objects.requireNonNull(textEn, "textEn");
    }

    public int getNoticeVersion() {
        return noticeVersion;
    }

    public String getTextDe() {
        return textDe;
    }

    public String getTextEn() {
        return textEn;
    }

    /** Zeitpunkt der Aktivierung; {@code null} bei einem Entwurf. */
    public Instant getValidFrom() {
        return validFrom;
    }

    public boolean isActivated() {
        return validFrom != null;
    }

    /** Nur Entwürfe; der Dienst prüft das vorher und antwortet sonst mit einem Konflikt. */
    public void changeTexts(String textDe, String textEn) {
        if (isActivated()) {
            throw new IllegalStateException("Aktivierte Datenschutzhinweise sind unveränderlich");
        }
        this.textDe = Objects.requireNonNull(textDe, "textDe");
        this.textEn = Objects.requireNonNull(textEn, "textEn");
    }

    public void activate(Instant now) {
        if (isActivated()) {
            throw new IllegalStateException("Datenschutzhinweise sind schon aktiviert");
        }
        this.validFrom = Objects.requireNonNull(now, "now");
    }
}
