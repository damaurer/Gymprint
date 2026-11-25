package app.gymprint.example.domain;

import app.gymprint.domain.OwnedEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.util.Objects;
import java.util.UUID;

/** Beispiel-Entität: eine Notiz, die genau einer Person gehört ({@link OwnedEntity}, #43). */
@Entity
@Table(name = "example_note")
public class ExampleNote extends OwnedEntity {

    @Column(name = "text", nullable = false, length = 500)
    private String text;

    protected ExampleNote() {}

    public ExampleNote(UUID id, UUID ownerId, String text) {
        super(id, ownerId);
        this.text = Objects.requireNonNull(text, "text");
    }

    public String getText() {
        return text;
    }

    public void changeText(String text) {
        this.text = Objects.requireNonNull(text, "text");
    }
}
