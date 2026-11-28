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
 * (FA-PROG-07, FA-PROG-20; Standard aus, weil der Trainer ohne Zustimmung nichts von sich aus vorschlägt), letzte
 * nächtliche Entscheidung mit Ausgang, Signalen und Begründung (#109, FR-31), letzter automatischer Vorschlag,
 * vorgemerkte Auslöser aus Profil, Gym und Geräten, manuelle Auslösungen heute und Gym für das Programm. Die Person
 * ändert nur {@code autoUpdate}; den Rest schreibt der Server (#107 ff.).
 */
@Entity
@Table(name = "program_settings")
public class ProgramSettings extends OwnedEntity {

    @Column(name = "auto_update", nullable = false)
    private boolean autoUpdate;

    @Column(name = "last_decision")
    private String lastDecision;

    @Column(name = "last_decision_at")
    private Instant lastDecisionAt;

    @Column(name = "last_decision_outcome")
    private String lastDecisionOutcome;

    @Column(name = "last_decision_signals")
    private String lastDecisionSignals;

    @Column(name = "night_run_on")
    private LocalDate nightRunOn;

    @Column(name = "last_event_proposal_at")
    private Instant lastEventProposalAt;

    @Column(name = "pending_profile_at")
    private Instant pendingProfileAt;

    @Column(name = "pending_gym_at")
    private Instant pendingGymAt;

    @Column(name = "pending_equipment_at")
    private Instant pendingEquipmentAt;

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

    /** {@code proposal}, {@code none} (Modell sah keinen Anlass) oder {@code no_signal} (kein Modellaufruf). */
    public String getLastDecisionOutcome() {
        return lastDecisionOutcome;
    }

    /** Signale der letzten Entscheidung, durch Komma getrennt (z. B. {@code stagnation,low_adherence}). */
    public String getLastDecisionSignals() {
        return lastDecisionSignals;
    }

    /** Nächtliche Entscheidung (FR-31) mit Begründung; {@code reason} leer, wenn kein Modell gefragt wurde. */
    public void decide(String outcome, String signals, String reason, Instant at) {
        this.lastDecisionOutcome = outcome;
        this.lastDecisionSignals = signals == null || signals.isBlank() ? null : signals;
        this.lastDecision = reason == null || reason.isBlank() ? null : reason;
        this.lastDecisionAt = at;
    }

    public LocalDate getNightRunOn() {
        return nightRunOn;
    }

    public Instant getLastEventProposalAt() {
        return lastEventProposalAt;
    }

    public Instant getPendingProfileAt() {
        return pendingProfileAt;
    }

    public Instant getPendingGymAt() {
        return pendingGymAt;
    }

    public Instant getPendingEquipmentAt() {
        return pendingEquipmentAt;
    }

    /** Merkt eine wesentliche Profiländerung vor; der früheste Zeitpunkt bleibt (Entprellung). */
    public void markProfileChanged(Instant at) {
        if (pendingProfileAt == null) {
            pendingProfileAt = at;
        }
    }

    /** Merkt einen Wechsel des festen Gyms oder Anbieters vor. */
    public void markGymChanged(Instant at) {
        if (pendingGymAt == null) {
            pendingGymAt = at;
        }
    }

    /** Merkt einen Ausfall von Geräten im Gym des Programms vor (verarbeitet in der Nacht). */
    public void markEquipmentChanged(Instant at) {
        if (pendingEquipmentAt == null) {
            pendingEquipmentAt = at;
        }
    }

    /** Ein automatischer Vorschlag ist angestoßen; {@code event} = aus Profil, Gym oder Geräten (alle vorgemerkten erledigt). */
    public void automaticProposal(Instant at, boolean event) {
        lastAutoProposalAt = at;
        if (event) {
            lastEventProposalAt = at;
            pendingProfileAt = null;
            pendingGymAt = null;
            pendingEquipmentAt = null;
        }
    }

    /** Vorgemerkte Auslöser verwerfen (z. B. Gerät doch ausführbar, Schalter aus). */
    public void clearPending() {
        pendingProfileAt = null;
        pendingGymAt = null;
        pendingEquipmentAt = null;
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

    /** Ein Vorschlag, den die Person am Tag {@code day} angefordert hat, ist fehlgeschlagen: zählt nicht (FR-32). */
    public void refundManualTrigger(LocalDate day) {
        if (day.equals(manualTriggersOn) && manualTriggers > 0) {
            manualTriggers--;
        }
    }

    public String getFieldClock() {
        return fieldClock;
    }

    public void changeFieldClock(String fieldClock) {
        this.fieldClock = fieldClock;
    }
}
