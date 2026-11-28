package app.gymprint.account.domain;

import app.gymprint.domain.AbstractEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.time.ZoneId;
import java.util.Objects;
import java.util.UUID;

/**
 * Gymprint-Profil einer Person (docs/02 §3.3). Die ID ist der Eigentümer aller Fachdaten ({@code owner_id}); die
 * Verbindung zu Keycloak hält nur {@code keycloakSubject}. Name, E-Mail und Sprache kommen bei jeder Anmeldung aus
 * dem ID-Token (FA-AUTH-04, docs/02 §3.5); die Zeitzone setzt der Client (Tagesgrenzen).
 */
@Entity
@Table(name = "user_profile")
public class UserProfile extends AbstractEntity {

    public static final int DISPLAY_NAME_LENGTH = 255;
    public static final int LANGUAGE_LENGTH = 16;

    @Column(name = "keycloak_subject", nullable = false, updatable = false, length = 255)
    private String keycloakSubject;

    @Column(name = "display_name", length = DISPLAY_NAME_LENGTH)
    private String displayName;

    @Column(name = "email", length = 320)
    private String email;

    @Column(name = "language", length = LANGUAGE_LENGTH)
    private String language;

    @Column(name = "time_zone", length = 64)
    private String timeZone;

    /** Tag (UTC) der letzten Anfrage (#103); schreibt nur {@code AccountActivityStore}, JPA liest ihn nur. */
    @Column(name = "last_seen_on", insertable = false, updatable = false)
    private java.time.LocalDate lastSeenOn;

    protected UserProfile() {}

    public UserProfile(UUID id, String keycloakSubject) {
        super(id);
        this.keycloakSubject = Objects.requireNonNull(keycloakSubject, "keycloakSubject");
    }

    public String getKeycloakSubject() {
        return keycloakSubject;
    }

    public String getDisplayName() {
        return displayName;
    }

    public String getEmail() {
        return email;
    }

    public String getLanguage() {
        return language;
    }

    public java.time.LocalDate getLastSeenOn() {
        return lastSeenOn;
    }

    public String getTimeZone() {
        return timeZone;
    }

    /** Übernimmt die Angaben aus Keycloak; {@code true}, wenn sich etwas geändert hat. */
    public boolean applyIdentity(String displayName, String email, String language) {
        boolean changed = !Objects.equals(this.displayName, displayName) || !Objects.equals(this.email, email) || !Objects.equals(this.language, language);
        this.displayName = displayName;
        this.email = email;
        this.language = language;
        return changed;
    }

    public void changeTimeZone(ZoneId zone) {
        this.timeZone = Objects.requireNonNull(zone, "zone").getId();
    }
}
