package app.gymprint.profile.domain;

import app.gymprint.domain.OwnedEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.time.LocalDate;
import java.util.UUID;

/**
 * Einschränkungen (#105, FA-FIT-07): betroffene Körperbereiche und zu meidende Bewegungen aus normierten Listen
 * ({@link BodyArea}, {@link AvoidedMovement}, durch Komma getrennt) und ein Freitext. Gesundheitsangabe: eigene
 * Tabelle, nur über den {@code ProfileService}; Setzen nur mit Einwilligung, der Freitext geht nie an das Modell. Genau
 * ein Datensatz je Person (ID = Profil-ID), damit das Bottom Sheet alles in einem Schritt ändert (ADR 0078).
 */
@Entity
@Table(name = "limitation")
public class Limitation extends OwnedEntity {

    @Column(name = "body_areas")
    private String bodyAreas;

    @Column(name = "avoided_movements")
    private String avoidedMovements;

    @Column(name = "note")
    private String note;

    /** Seit wann Einschränkungen eingetragen sind; leer, solange keine. */
    @Column(name = "active_since")
    private LocalDate activeSince;

    @Column(name = "field_clock")
    private String fieldClock;

    protected Limitation() {}

    public Limitation(UUID ownerId) {
        super(ownerId, ownerId);
    }

    public String getBodyAreas() {
        return bodyAreas;
    }

    public void changeBodyAreas(String bodyAreas) {
        this.bodyAreas = bodyAreas;
    }

    public String getAvoidedMovements() {
        return avoidedMovements;
    }

    public void changeAvoidedMovements(String avoidedMovements) {
        this.avoidedMovements = avoidedMovements;
    }

    public String getNote() {
        return note;
    }

    public void changeNote(String note) {
        this.note = note;
    }

    public LocalDate getActiveSince() {
        return activeSince;
    }

    public void changeActiveSince(LocalDate activeSince) {
        this.activeSince = activeSince;
    }

    /** Nichts eingetragen. */
    public boolean isEmpty() {
        return (bodyAreas == null || bodyAreas.isEmpty()) && (avoidedMovements == null || avoidedMovements.isEmpty()) && (note == null || note.isEmpty());
    }

    public String getFieldClock() {
        return fieldClock;
    }

    public void changeFieldClock(String fieldClock) {
        this.fieldClock = fieldClock;
    }
}
