package app.gymprint.rival.domain;

import app.gymprint.domain.OwnedEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.UUID;

/**
 * Kontrahentenprofil einer Person (#115, docs/02 §3.3), 1:1 zum Profil: Die ID ist die Profil-ID. Es entsteht mit der
 * ersten Einwilligung und bleibt nach einem Widerruf (ohne Einwilligung) bestehen, damit Blockierungen und Vorlieben
 * erhalten bleiben; erst die Kontolöschung entfernt es.
 *
 * <p>Der Modus wirkt nur, wenn {@link #isActive()} gesetzt ist, die Einwilligung in der aktuellen Fassung vorliegt und
 * kein Ausschluss besteht ({@code RivalAccessPolicy}). Name und Textfassung der Reaktionen kommen nicht von hier, sondern
 * aus dem Konto bzw. dem Fitnessprofil; das Geschlecht wird hier nie gespeichert (NFA-14).
 *
 * <p>Konfliktregel „neuester gewinnt“ je Feld ({@code fieldClock}) für die Einstellungen; Einwilligung und Ausschluss
 * schreibt nur der Server.
 */
@Entity
@Table(name = "rival_profile")
public class RivalProfile extends OwnedEntity {

    /** Werte bei Bestleistungen mitteilen ist an, bis die Person es abschaltet (FA-RIVAL-05). */
    public static final boolean DEFAULT_SHARE_VALUES = true;

    /** Modus eingeschaltet; aus heißt pausiert (FA-RIVAL-20), nichts hinaus und nichts herein. */
    @Column(name = "active", nullable = false)
    private boolean active;

    /** Fassung der Einwilligung; {@code null} ohne Einwilligung (nie erteilt oder widerrufen). */
    @Column(name = "consent_version")
    private Integer consentVersion;

    @Column(name = "consented_at")
    private Instant consentedAt;

    @Column(name = "share_values", nullable = false)
    private boolean shareValues = DEFAULT_SHARE_VALUES;

    /** Beginn der Ruhezeit als Ortszeit {@code HH:mm}; beide leer = keine Ruhezeit. */
    @Column(name = "quiet_from", length = 5)
    private String quietFrom;

    @Column(name = "quiet_to", length = 5)
    private String quietTo;

    /** Benachrichtigung zeigt nur „Neues von einem Kontrahenten“. */
    @Column(name = "hide_details", nullable = false)
    private boolean hideDetails;

    /** Ausschluss durch die Administration (FA-RIVAL-21); dann wirkt nichts mehr. */
    @Column(name = "excluded_at")
    private Instant excludedAt;

    @Column(name = "excluded_reason", length = 500)
    private String excludedReason;

    /** Ende eines befristeten Ausschlusses (#121); leer bei gesetztem {@link #excludedAt} = dauerhaft. */
    @Column(name = "excluded_until")
    private Instant excludedUntil;

    /** Lesestand über alle Kontrahenten (#120): Mitteilungen und Reaktionen danach gelten als ungelesen. */
    @Column(name = "read_at")
    private Instant readAt;

    /** Zeitpunkte je Feld für „neuester gewinnt“ ({@code FieldClocks}). */
    @Column(name = "field_clock")
    private String fieldClock;

    protected RivalProfile() {}

    public RivalProfile(UUID ownerId) {
        super(ownerId, ownerId);
    }

    public boolean isActive() {
        return active;
    }

    public void changeActive(boolean active) {
        this.active = active;
    }

    public Integer getConsentVersion() {
        return consentVersion;
    }

    public Instant getConsentedAt() {
        return consentedAt;
    }

    /** Einwilligung in der Fassung {@code version} erteilt; der Modus geht damit an. */
    public void consent(int version, Instant at) {
        this.consentVersion = version;
        this.consentedAt = at;
        this.active = true;
    }

    /** Widerruf (E-71): Einwilligung gelöscht, Modus aus. */
    public void revokeConsent() {
        this.consentVersion = null;
        this.consentedAt = null;
        this.active = false;
    }

    public boolean isShareValues() {
        return shareValues;
    }

    public void changeShareValues(boolean shareValues) {
        this.shareValues = shareValues;
    }

    public String getQuietFrom() {
        return quietFrom;
    }

    public void changeQuietFrom(String quietFrom) {
        this.quietFrom = quietFrom;
    }

    public String getQuietTo() {
        return quietTo;
    }

    public void changeQuietTo(String quietTo) {
        this.quietTo = quietTo;
    }

    public boolean isHideDetails() {
        return hideDetails;
    }

    public void changeHideDetails(boolean hideDetails) {
        this.hideDetails = hideDetails;
    }

    public Instant getExcludedAt() {
        return excludedAt;
    }

    public String getExcludedReason() {
        return excludedReason;
    }

    public Instant getExcludedUntil() {
        return excludedUntil;
    }

    /** Ausschluss wirkt zum Zeitpunkt {@code now}: gesetzt und dauerhaft oder die Frist noch nicht abgelaufen. */
    public boolean isExcluded(Instant now) {
        return excludedAt != null && (excludedUntil == null || excludedUntil.isAfter(now));
    }

    /**
     * Ausschluss durch die Administration (#121, FA-RIVAL-21): befristet bis {@code until} oder dauerhaft ({@code null}).
     * Der Modus geht aus, damit die Person nach Ablauf einer Frist selbst wieder einschaltet.
     */
    public void exclude(Instant at, Instant until, String reason) {
        this.excludedAt = at;
        this.excludedUntil = until;
        this.excludedReason = reason;
        this.active = false;
    }

    /** Ausschluss aufheben; der Modus bleibt aus, bis die Person ihn einschaltet. */
    public void liftExclusion() {
        this.excludedAt = null;
        this.excludedUntil = null;
        this.excludedReason = null;
    }

    public Instant getReadAt() {
        return readAt;
    }

    /** Der Lesestand geht nur vorwärts: ein älterer Stand eines anderen Geräts macht nichts wieder ungelesen. */
    public void changeReadAt(Instant readAt) {
        if (readAt != null && (this.readAt == null || readAt.isAfter(this.readAt))) {
            this.readAt = readAt;
        }
    }

    public String getFieldClock() {
        return fieldClock;
    }

    public void changeFieldClock(String fieldClock) {
        this.fieldClock = fieldClock;
    }
}
