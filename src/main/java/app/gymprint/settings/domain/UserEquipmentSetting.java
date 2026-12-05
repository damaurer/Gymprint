package app.gymprint.settings.domain;

import app.gymprint.domain.OwnedEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.UUID;

/**
 * Geräteeinstellungen einer Person für eine Übung in einem Gym (#71, FA-SET-EX-02, ADR 0044): frei benannte Werte wie
 * „Sitz“ = „5“. Eindeutig je Person, Übung und Gym; bis es Gyms gibt (#80) ist das Gym leer („ohne Gym“). Die ID ist
 * aus den drei abgeleitet ({@code ExerciseSettingIds}).
 *
 * <p>Konfliktregel „neuester gewinnt“ je Feld; die Liste ist ein Feld und wird als Ganzes ersetzt.
 */
@Entity
@Table(name = "user_equipment_setting")
public class UserEquipmentSetting extends OwnedEntity {

    @Column(name = "exercise_id", nullable = false)
    private UUID exerciseId;

    @Column(name = "gym_id")
    private UUID gymId;

    @Column(name = "gym_equipment_id")
    private UUID gymEquipmentId;

    /** Liste aus Name und Wert als JSON. */
    @Column(name = "entries")
    private String entries;

    @Column(name = "changed_at")
    private Instant changedAt;

    @Column(name = "field_clock")
    private String fieldClock;

    protected UserEquipmentSetting() {}

    public UserEquipmentSetting(UUID id, UUID ownerId) {
        super(id, ownerId);
    }

    public UUID getExerciseId() {
        return exerciseId;
    }

    public void changeExerciseId(UUID exerciseId) {
        this.exerciseId = exerciseId;
    }

    public UUID getGymId() {
        return gymId;
    }

    public void changeGymId(UUID gymId) {
        this.gymId = gymId;
    }

    public UUID getGymEquipmentId() {
        return gymEquipmentId;
    }

    public void changeGymEquipmentId(UUID gymEquipmentId) {
        this.gymEquipmentId = gymEquipmentId;
    }

    public String getEntries() {
        return entries;
    }

    public void changeEntries(String entries) {
        this.entries = entries;
    }

    public Instant getChangedAt() {
        return changedAt;
    }

    public void changeChangedAt(Instant changedAt) {
        this.changedAt = changedAt;
    }

    public String getFieldClock() {
        return fieldClock;
    }

    public void changeFieldClock(String fieldClock) {
        this.fieldClock = fieldClock;
    }
}
