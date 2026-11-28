package app.gymprint.program.domain;

import app.gymprint.domain.OwnedEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

/**
 * Version eines Programms (#106, docs/02 §3.3): Nummer, gültig ab, Gesamterklärung, Split, Laufzeit, Grundlage
 * (Momentaufnahme als JSON, gefüllt ab #107) und Herkunft ({@code agent}, {@code manual}, {@code reverted}). Eine neue
 * Version beendet die vorige ({@code endedAt}).
 */
@Entity
@Table(name = "program_version")
public class ProgramVersion extends OwnedEntity {

    public static final int MAX_EXPLANATION = 4000;

    @Column(name = "program_id", nullable = false, updatable = false)
    private UUID programId;

    @Column(name = "number", nullable = false, updatable = false)
    private int number;

    @Column(name = "valid_from", nullable = false)
    private LocalDate validFrom;

    @Column(name = "explanation")
    private String explanation;

    @Column(name = "split")
    private String split;

    @Column(name = "duration_weeks")
    private Integer durationWeeks;

    @Column(name = "basis", nullable = false)
    private String basis = "{}";

    @Column(name = "origin", nullable = false)
    private String origin;

    @Column(name = "ended_at")
    private Instant endedAt;

    protected ProgramVersion() {}

    public ProgramVersion(UUID id, UUID ownerId, UUID programId, int number) {
        super(id, ownerId);
        this.programId = programId;
        this.number = number;
    }

    public UUID getProgramId() {
        return programId;
    }

    public int getNumber() {
        return number;
    }

    public LocalDate getValidFrom() {
        return validFrom;
    }

    public void changeValidFrom(LocalDate validFrom) {
        this.validFrom = validFrom;
    }

    public String getExplanation() {
        return explanation;
    }

    public void changeExplanation(String explanation) {
        this.explanation = explanation;
    }

    public String getSplit() {
        return split;
    }

    public void changeSplit(String split) {
        this.split = split;
    }

    public Integer getDurationWeeks() {
        return durationWeeks;
    }

    public void changeDurationWeeks(Integer durationWeeks) {
        this.durationWeeks = durationWeeks;
    }

    public String getBasis() {
        return basis;
    }

    public void changeBasis(String basis) {
        this.basis = basis;
    }

    public String getOrigin() {
        return origin;
    }

    public void changeOrigin(String origin) {
        this.origin = origin;
    }

    public Instant getEndedAt() {
        return endedAt;
    }

    public void end(Instant at) {
        this.endedAt = at;
    }
}
