package app.gymprint.program.domain;

import app.gymprint.domain.OwnedEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

/**
 * Einstellungen zum Programm (#106, docs/02 §3.3), genau eine je Person (ID = Profil-ID): „Automatisch nach Leistung“
 * (FA-PROG-20, Wirkung ab #109), letzte nächtliche Entscheidung mit Begründung, letzter automatischer Vorschlag,
 * manuelle Auslösungen heute und Gym für das Programm. Die Person ändert nur {@code autoUpdate}; den Rest schreibt der
 * Server (#107 ff.).
 */
@Entity
@Table(name = "program_settings")
public class ProgramSettings extends OwnedEntity {

    @Column(name = "auto_update", nullable = false)
    private boolean autoUpdate = true;

    @Column(name = "last_decision")
    private String lastDecision;

    @Column(name = "last_decision_at")
    private Instant lastDecisionAt;

    @Column(name = "last_auto_proposal_at")
    private Instant lastAutoProposalAt;

    @Column(name = "manual_triggers")
    private int manualTriggers;

    @Column(name = "manual_triggers_on")
    private LocalDate manualTriggersOn;

    @Column(name = "gym_id")
    private UUID gymId;

    @Column(name = "field_clock", nullable = false)
    private String fieldClock = "";

    protected ProgramSettings() {}

    public ProgramSettings(UUID ownerId) {
        super(ownerId, ownerId);
    }

    public boolean isAutoUpdate() {
        return autoUpdate;
    }

    public void changeAutoUpdate(boolean autoUpdate) {
        this.autoUpdate = autoUpdate;
    }

    public String getLastDecision() {
        return lastDecision;
    }

    public Instant getLastDecisionAt() {
        return lastDecisionAt;
    }

    public Instant getLastAutoProposalAt() {
        return lastAutoProposalAt;
    }

    public int getManualTriggers() {
        return manualTriggers;
    }

    public LocalDate getManualTriggersOn() {
        return manualTriggersOn;
    }

    public UUID getGymId() {
        return gymId;
    }

    /** Gym des Programms (#107, FR-23); {@code null} = ohne Gym (verbreitete Geräte). */
    public void changeGymId(UUID gymId) {
        this.gymId = gymId;
    }

    /**
     * Zählt eine Anforderung durch die Person am Tag {@code today} (#107, FR-32); {@code false}, wenn {@code limit}
     * heute schon erreicht ist. Ein neuer Tag beginnt bei null.
     */
    public boolean countManualTrigger(LocalDate today, int limit) {
        if (!today.equals(manualTriggersOn)) {
            manualTriggersOn = today;
            manualTriggers = 0;
        }
        if (manualTriggers >= limit) {
            return false;
        }
        manualTriggers++;
        return true;
    }

    public String getFieldClock() {
        return fieldClock;
    }

    public void changeFieldClock(String fieldClock) {
        this.fieldClock = fieldClock;
    }
}
