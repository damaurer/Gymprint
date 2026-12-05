package app.gymprint.profile.domain;

import app.gymprint.domain.OwnedEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.util.UUID;

/**
 * Fitnessprofil (#105, docs/02 §3.3, FA-FIT-02 bis FA-FIT-06): genau ein Datensatz je Person, die ID ist die Profil-ID.
 * Alle Felder sind freiwillig ({@code null} = keine Angabe). Geburtsjahr und Größe sind Gesundheitsangaben: Setzen nur
 * mit Einwilligung, lesen nur über den {@code ProfileService}. Bekannte Bestwerte als Text {@code slug=kg} je Zeile.
 * Konfliktregel „neuester gewinnt“ je Feld ({@code fieldClock}).
 */
@Entity
@Table(name = "fitness_profile")
public class FitnessProfile extends OwnedEntity {

    @Column(name = "main_goal")
    private String mainGoal;

    @Column(name = "secondary_goal")
    private String secondaryGoal;

    @Column(name = "experience")
    private String experience;

    @Column(name = "training_years")
    private Integer trainingYears;

    @Column(name = "days_per_week")
    private Integer daysPerWeek;

    /** Bitmaske Montag = 1 bis Sonntag = 64 (wie die Erinnerungen). */
    @Column(name = "preferred_weekdays")
    private Integer preferredWeekdays;

    @Column(name = "session_minutes")
    private Integer sessionMinutes;

    @Column(name = "birth_year")
    private Integer birthYear;

    @Column(name = "height_cm")
    private Integer heightCm;

    @Column(name = "sex")
    private String sex;

    @Column(name = "known_maxes")
    private String knownMaxes;

    @Column(name = "field_clock")
    private String fieldClock;

    protected FitnessProfile() {}

    public FitnessProfile(UUID ownerId) {
        super(ownerId, ownerId);
    }

    public String getMainGoal() {
        return mainGoal;
    }

    public void changeMainGoal(String mainGoal) {
        this.mainGoal = mainGoal;
    }

    public String getSecondaryGoal() {
        return secondaryGoal;
    }

    public void changeSecondaryGoal(String secondaryGoal) {
        this.secondaryGoal = secondaryGoal;
    }

    public String getExperience() {
        return experience;
    }

    public void changeExperience(String experience) {
        this.experience = experience;
    }

    public Integer getTrainingYears() {
        return trainingYears;
    }

    public void changeTrainingYears(Integer trainingYears) {
        this.trainingYears = trainingYears;
    }

    public Integer getDaysPerWeek() {
        return daysPerWeek;
    }

    public void changeDaysPerWeek(Integer daysPerWeek) {
        this.daysPerWeek = daysPerWeek;
    }

    public Integer getPreferredWeekdays() {
        return preferredWeekdays;
    }

    public void changePreferredWeekdays(Integer preferredWeekdays) {
        this.preferredWeekdays = preferredWeekdays;
    }

    public Integer getSessionMinutes() {
        return sessionMinutes;
    }

    public void changeSessionMinutes(Integer sessionMinutes) {
        this.sessionMinutes = sessionMinutes;
    }

    public Integer getBirthYear() {
        return birthYear;
    }

    public void changeBirthYear(Integer birthYear) {
        this.birthYear = birthYear;
    }

    public Integer getHeightCm() {
        return heightCm;
    }

    public void changeHeightCm(Integer heightCm) {
        this.heightCm = heightCm;
    }

    public String getSex() {
        return sex;
    }

    public void changeSex(String sex) {
        this.sex = sex;
    }

    public String getKnownMaxes() {
        return knownMaxes;
    }

    public void changeKnownMaxes(String knownMaxes) {
        this.knownMaxes = knownMaxes;
    }

    public String getFieldClock() {
        return fieldClock;
    }

    public void changeFieldClock(String fieldClock) {
        this.fieldClock = fieldClock;
    }
}
