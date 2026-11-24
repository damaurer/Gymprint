package app.gymprint.example.domain;

import app.gymprint.domain.AbstractEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.util.Objects;
import java.util.UUID;

/** Beispiel-Entität: eine Notiz, die genau einer Person gehört. */
@Entity
@Table(name = "example_note")
public class ExampleNote extends AbstractEntity {

    @Column(name = "owner_id", nullable = false, updatable = false)
    private UUID ownerId;

    @Column(name = "text", nullable = false, length = 500)
    private String text;

    protected ExampleNote() {}

    public ExampleNote(UUID id, UUID ownerId, String text) {
        super(id);
        this.ownerId = Objects.requireNonNull(ownerId, "ownerId");
        this.text = Objects.requireNonNull(text, "text");
    }

    public UUID getOwnerId() {
        return ownerId;
    }

    public String getText() {
        return text;
    }

    public void changeText(String text) {
        this.text = Objects.requireNonNull(text, "text");
    }
}
