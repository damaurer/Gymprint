package app.gymprint.settings.domain;

import app.gymprint.domain.OwnedEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.util.UUID;

/**
 * Einstellungen einer Person (#51, docs/02 §3.3), 1:1 zum Profil: Die ID ist die Profil-ID, damit jedes Gerät sie
 * kennt, ohne sie erst zu laden. Jedes Feld darf leer sein und bedeutet dann „nicht gewählt“; es gilt der Standard
 * ({@link #DEFAULT_WEEK_START} usw.) bzw. beim Design und der Sprache die Systemeinstellung des Geräts. So überschreibt
 * ein Gerät, das nur ein Feld ändert, auf anderen Geräten nichts mit Standardwerten.
 *
 * <p>Konfliktregel „neuester gewinnt“ je Feld ({@code fieldClock}, ADR 0023).
 */
@Entity
@Table(name = "user_settings")
public class UserSettings extends OwnedEntity {

    /** Wochenbeginn Montag (E-39), ISO-Nummer 1 bis 7. */
    public static final int DEFAULT_WEEK_START = 1;
    /** KI-Trainer ist an, bis die Person ihn abschaltet (FA-AI-14). */
    public static final boolean DEFAULT_AI_ENABLED = true;
    /** Dauer von „Rückgängig“ nach einer Erfassung (FA-LOG-03, FA-LOG-04). */
    public static final int DEFAULT_UNDO_SECONDS = 10;

    /** {@code kg} oder {@code lb}; gespeichert wird immer in kg (FA-SET-01). */
    @Column(name = "weight_unit", length = 2)
    private String weightUnit;

    /** {@code system}, {@code light} oder {@code dark} (FA-SET-03). */
    @Column(name = "theme", length = 10)
    private String theme;

    /** {@code de} oder {@code en} (FA-SET-02). */
    @Column(name = "language", length = 5)
    private String language;

    /** Bewegung und Lichteffekte anhalten, auch wenn das System sie erlaubt. */
    @Column(name = "reduce_motion")
    private Boolean reduceMotion;

    /** ISO-Wochentag 1 (Montag) bis 7 (Sonntag). */
    @Column(name = "week_start")
    private Integer weekStart;

    @Column(name = "ai_enabled")
    private Boolean aiEnabled;

    /** Anstrengung je Satz erfassen (FA-LOG-04). */
    @Column(name = "log_effort")
    private Boolean logEffort;

    /** Notiz je Satz erfassen (FA-LOG-04). */
    @Column(name = "log_note")
    private Boolean logNote;

    @Column(name = "undo_seconds")
    private Integer undoSeconds;

    /** Zeitpunkte je Feld für „neuester gewinnt“ ({@code FieldClocks}). */
    @Column(name = "field_clock")
    private String fieldClock;

    protected UserSettings() {}

    public UserSettings(UUID ownerId) {
        super(ownerId, ownerId);
    }

    public String getWeightUnit() {
        return weightUnit;
    }

    public void changeWeightUnit(String weightUnit) {
        this.weightUnit = weightUnit;
    }

    public String getTheme() {
        return theme;
    }

    public void changeTheme(String theme) {
        this.theme = theme;
    }

    public String getLanguage() {
        return language;
    }

    public void changeLanguage(String language) {
        this.language = language;
    }

    public Boolean getReduceMotion() {
        return reduceMotion;
    }

    public void changeReduceMotion(Boolean reduceMotion) {
        this.reduceMotion = reduceMotion;
    }

    public Integer getWeekStart() {
        return weekStart;
    }

    public void changeWeekStart(Integer weekStart) {
        this.weekStart = weekStart;
    }

    public Boolean getAiEnabled() {
        return aiEnabled;
    }

    public void changeAiEnabled(Boolean aiEnabled) {
        this.aiEnabled = aiEnabled;
    }

    public Boolean getLogEffort() {
        return logEffort;
    }

    public void changeLogEffort(Boolean logEffort) {
        this.logEffort = logEffort;
    }

    public Boolean getLogNote() {
        return logNote;
    }

    public void changeLogNote(Boolean logNote) {
        this.logNote = logNote;
    }

    public Integer getUndoSeconds() {
        return undoSeconds;
    }

    public void changeUndoSeconds(Integer undoSeconds) {
        this.undoSeconds = undoSeconds;
    }

    public String getFieldClock() {
        return fieldClock;
    }

    public void changeFieldClock(String fieldClock) {
        this.fieldClock = fieldClock;
    }

    /** Wirksamer Wert für „KI-Trainer verwenden“. */
    public boolean aiEnabledOrDefault() {
        return aiEnabled != null ? aiEnabled : DEFAULT_AI_ENABLED;
    }
}
