package app.gymprint.profile.domain;

import app.gymprint.domain.OwnedEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.util.UUID;

/**
 * Notiz zum Training (#105, docs/07 10.2): Aussagen, die in kein Feld passen (z. B. „Hindernislauf im Mai“), aus dem
 * Gespräch oder selbst geschrieben. Nur aktive Notizen gehen (maskiert) an den Trainer.
 */
@Entity
@Table(name = "training_note")
public class TrainingNote extends OwnedEntity {

    @Column(name = "text", nullable = false)
    private String text;

    @Column(name = "origin", nullable = false)
    private String origin;

    @Column(name = "active", nullable = false)
    private boolean active = true;

    @Column(name = "field_clock")
    private String fieldClock;

    protected TrainingNote() {}

    public TrainingNote(UUID id, UUID ownerId) {
        super(id, ownerId);
    }

    public String getText() {
        return text;
    }

    public void changeText(String text) {
        this.text = text;
    }

    public String getOrigin() {
        return origin;
    }

    public void changeOrigin(String origin) {
        this.origin = origin;
    }

    public boolean isActive() {
        return active;
    }

    public void changeActive(boolean active) {
        this.active = active;
    }

    public String getFieldClock() {
        return fieldClock;
    }

    public void changeFieldClock(String fieldClock) {
        this.fieldClock = fieldClock;
    }
}
