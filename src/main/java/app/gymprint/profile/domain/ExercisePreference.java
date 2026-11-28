package app.gymprint.profile.domain;

import app.gymprint.domain.OwnedEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.util.UUID;

/**
 * Vorliebe für eine Übung (#105, FA-FIT-08): Lieblingsübung, ungeliebt oder ausgeschlossen ({@link PreferenceKind}).
 * Ausgeschlossene Übungen verwendet der Agent nie. Je Person und Übung eine; die ID ist aus beiden abgeleitet
 * ({@code ProfileIds}), damit zwei Geräte offline denselben Datensatz anlegen.
 */
@Entity
@Table(name = "exercise_preference")
public class ExercisePreference extends OwnedEntity {

    @Column(name = "exercise_id", nullable = false, updatable = false)
    private UUID exerciseId;

    @Column(name = "kind", nullable = false)
    private String kind;

    @Column(name = "field_clock")
    private String fieldClock;

    protected ExercisePreference() {}

    public ExercisePreference(UUID id, UUID ownerId) {
        super(id, ownerId);
    }

    public UUID getExerciseId() {
        return exerciseId;
    }

    public void changeExerciseId(UUID exerciseId) {
        this.exerciseId = exerciseId;
    }

    public String getKind() {
        return kind;
    }

    public void changeKind(String kind) {
        this.kind = kind;
    }

    public String getFieldClock() {
        return fieldClock;
    }

    public void changeFieldClock(String fieldClock) {
        this.fieldClock = fieldClock;
    }
}
