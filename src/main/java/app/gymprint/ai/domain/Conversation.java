package app.gymprint.ai.domain;

import app.gymprint.domain.OwnedEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.UUID;

/**
 * Eine Konversation mit dem KI-Trainer (#98, docs/02 §3.3, FA-AI-10): Titel (leer, bis der Client einen setzt oder ihn
 * aus der ersten Nachricht ableitet) und Zeitpunkt der letzten Aktivität. Über die Synchronisation auf allen Geräten
 * lesbar (Entität {@code conversation}); geschrieben wird nur auf dem Server.
 */
@Entity
@Table(name = "conversation")
public class Conversation extends OwnedEntity {

    public static final int TITLE_LENGTH = 200;

    @Column(name = "title", length = TITLE_LENGTH)
    private String title;

    @Column(name = "last_activity_at", nullable = false)
    private Instant lastActivityAt;

    protected Conversation() {}

    public Conversation(UUID id, UUID ownerId, Instant now) {
        super(id, ownerId);
        this.lastActivityAt = now;
    }

    public String getTitle() {
        return title;
    }

    public void changeTitle(String title) {
        this.title = title == null || title.isBlank() ? null : title.strip();
    }

    public Instant getLastActivityAt() {
        return lastActivityAt;
    }

    public void touch(Instant at) {
        if (lastActivityAt == null || at.isAfter(lastActivityAt)) {
            lastActivityAt = at;
        }
    }
}
