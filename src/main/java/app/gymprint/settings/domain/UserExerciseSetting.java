package app.gymprint.settings.domain;

import app.gymprint.domain.OwnedEntity;
import app.gymprint.exercise.domain.TrackingType;
import app.gymprint.exercise.domain.WireValueConverters.TrackingTypeConverter;
import app.gymprint.settings.domain.SettingConverters.SettingSourceConverter;
import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.UUID;

/**
 * Übungseinstellung einer Person (#71, docs/02 §3.3, ADR 0044): Erfassungsart und ihre Parameter, Satzanzahl und Pause
 * für eine Übung in allen Plänen (E-34). Eindeutig je Person und Übung; die ID ist aus beiden abgeleitet
 * ({@code ExerciseSettingIds}). Leere Felder heißen „nicht festgelegt“, dann gilt der Plan bzw. die Übung.
 *
 * <p>Konfliktregel „neuester gewinnt“ je Feld ({@code fieldClock}, ADR 0023).
 */
@Entity
@Table(name = "user_exercise_setting")
public class UserExerciseSetting extends OwnedEntity {

    @Column(name = "exercise_id", nullable = false)
    private UUID exerciseId;

    @Convert(converter = TrackingTypeConverter.class)
    @Column(name = "tracking_type", length = 30)
    private TrackingType trackingType;

    /** Parameter der Erfassungsart als flaches JSON-Objekt mit sortierten Schlüsseln (z. B. Arbeits- und Pausenzeit). */
    @Column(name = "params")
    private String params;

    @Column(name = "set_count")
    private Integer setCount;

    @Column(name = "rest_seconds")
    private Integer restSeconds;

    @Convert(converter = SettingSourceConverter.class)
    @Column(name = "source", length = 20)
    private SettingSource source;

    /** Zeitpunkt der letzten Änderung auf dem Gerät, für „zuletzt geändert“. */
    @Column(name = "changed_at")
    private Instant changedAt;

    @Column(name = "field_clock")
    private String fieldClock;

    protected UserExerciseSetting() {}

    public UserExerciseSetting(UUID id, UUID ownerId) {
        super(id, ownerId);
    }

    public UUID getExerciseId() {
        return exerciseId;
    }

    public void changeExerciseId(UUID exerciseId) {
        this.exerciseId = exerciseId;
    }

    public TrackingType getTrackingType() {
        return trackingType;
    }

    public void changeTrackingType(TrackingType trackingType) {
        this.trackingType = trackingType;
    }

    public String getParams() {
        return params;
    }

    public void changeParams(String params) {
        this.params = params;
    }

    public Integer getSetCount() {
        return setCount;
    }

    public void changeSetCount(Integer setCount) {
        this.setCount = setCount;
    }

    public Integer getRestSeconds() {
        return restSeconds;
    }

    public void changeRestSeconds(Integer restSeconds) {
        this.restSeconds = restSeconds;
    }

    public SettingSource getSource() {
        return source;
    }

    public void changeSource(SettingSource source) {
        this.source = source;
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
