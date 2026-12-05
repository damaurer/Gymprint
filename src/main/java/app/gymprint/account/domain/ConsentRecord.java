package app.gymprint.account.domain;

import app.gymprint.domain.OwnedEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

/**
 * Bestätigung der Datenschutzhinweise in einer Fassung (FA-AUTH-06, #45). Jede Bestätigung ist ein eigener Datensatz,
 * damit der Verlauf erhalten bleibt; maßgeblich ist die zur aktuellen Fassung. {@code accepted} ist heute immer
 * {@code true}: Wer ablehnt, meldet sich ab, und es entsteht kein Datensatz.
 */
@Entity
@Table(name = "consent_record")
public class ConsentRecord extends OwnedEntity {

    @Column(name = "notice_version", nullable = false, updatable = false)
    private int noticeVersion;

    @Column(name = "accepted", nullable = false, updatable = false)
    private boolean accepted;

    @Column(name = "decided_at", nullable = false, updatable = false)
    private Instant decidedAt;

    /** Nur für JPA. */
    protected ConsentRecord() {}

    public ConsentRecord(UUID id, UUID ownerId, int noticeVersion, Instant decidedAt) {
        super(id, ownerId);
        this.noticeVersion = noticeVersion;
        this.accepted = true;
        this.decidedAt = Objects.requireNonNull(decidedAt, "decidedAt");
    }

    public int getNoticeVersion() {
        return noticeVersion;
    }

    public boolean isAccepted() {
        return accepted;
    }

    public Instant getDecidedAt() {
        return decidedAt;
    }
}
