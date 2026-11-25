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

    /** Zweites Feld für die Synchronisation (#48): zwei Geräte ändern verschiedene Felder. */
    @Column(name = "color", length = 20)
    private String color;

    /** Zeitpunkte je Feld für „neuester gewinnt“ ({@code FieldClocks}). */
    @Column(name = "field_clock")
    private String fieldClock;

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

    public String getColor() {
        return color;
    }

    public void changeColor(String color) {
        this.color = color;
    }

    public String getFieldClock() {
        return fieldClock;
    }

    public void changeFieldClock(String fieldClock) {
        this.fieldClock = fieldClock;
    }
}
