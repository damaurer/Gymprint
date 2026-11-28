package app.gymprint.profile.domain;

import app.gymprint.domain.OwnedEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.UUID;

/**
 * Herkunft eines Abschnitts im Fitnessprofil (#105, E-28): aus dem Erstgespräch, einem Formular, den Einstellungen oder
 * einem Import, mit Zeitpunkt und optional dem Satz, aus dem die Angabe stammt. Zitate zu Gesundheitsangaben nur mit
 * Einwilligung; ein Widerruf schwärzt sie. Schreibt nur der Server; ändert die Person den Abschnitt, entfällt die
 * Herkunft. Je Person und Abschnitt höchstens eine.
 */
@Entity
@Table(name = "setting_provenance")
public class SettingProvenance extends OwnedEntity {

    @Column(name = "section", nullable = false, updatable = false)
    private String section;

    @Column(name = "origin", nullable = false)
    private String origin;

    @Column(name = "recorded_at", nullable = false)
    private Instant recordedAt;

    @Column(name = "quote")
    private String quote;

    @Column(name = "conversation_id")
    private UUID conversationId;

    protected SettingProvenance() {}

    public SettingProvenance(UUID id, UUID ownerId, String section) {
        super(id, ownerId);
        this.section = section;
    }

    public String getSection() {
        return section;
    }

    public String getOrigin() {
        return origin;
    }

    public Instant getRecordedAt() {
        return recordedAt;
    }

    public String getQuote() {
        return quote;
    }

    public UUID getConversationId() {
        return conversationId;
    }

    public void record(String origin, Instant recordedAt, String quote, UUID conversationId) {
        this.origin = origin;
        this.recordedAt = recordedAt;
        this.quote = quote;
        this.conversationId = conversationId;
    }

    public void redactQuote() {
        this.quote = null;
    }
}
