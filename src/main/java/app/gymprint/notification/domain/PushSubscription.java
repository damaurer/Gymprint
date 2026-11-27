package app.gymprint.notification.domain;

import app.gymprint.domain.OwnedEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.UUID;

/**
 * Web-Push-Abonnement eines Geräts (#91, docs/02 §3.3, ADR 0064). Eindeutig je {@code endpoint}: Meldet ein Browser
 * denselben Endpoint für eine andere Person an (Kontowechsel ohne Abmelden), zieht das Abonnement um.
 *
 * <p>Endpoint und Schlüssel verlassen den Server nie wieder; nach außen gehen nur Bezeichnung, Plattform und Zeitpunkte.
 */
@Entity
@Table(name = "push_subscription")
public class PushSubscription extends OwnedEntity {

    public static final int ENDPOINT_LENGTH = 1000;
    public static final int LABEL_LENGTH = 100;

    @Column(name = "endpoint", nullable = false, length = ENDPOINT_LENGTH)
    private String endpoint;

    /** Öffentlicher Schlüssel des Geräts (P-256, unkomprimiert, Base64url). */
    @Column(name = "p256dh", nullable = false, length = 100)
    private String p256dh;

    /** Authentisierungsgeheimnis des Geräts (16 Byte, Base64url). */
    @Column(name = "auth", nullable = false, length = 50)
    private String auth;

    @Column(name = "device_label", length = LABEL_LENGTH)
    private String deviceLabel;

    @Column(name = "platform", length = 20)
    private String platform;

    @Column(name = "language", length = 10)
    private String language;

    @Column(name = "last_success_at")
    private Instant lastSuccessAt;

    /** Nur für JPA. */
    protected PushSubscription() {}

    public PushSubscription(UUID id, UUID ownerId) {
        super(id, ownerId);
    }

    public String getEndpoint() {
        return endpoint;
    }

    public String getP256dh() {
        return p256dh;
    }

    public String getAuth() {
        return auth;
    }

    /** Neuer Endpoint und neue Schlüssel, z. B. nach {@code pushsubscriptionchange} oder einem VAPID-Wechsel. */
    public void setKeys(String endpoint, String p256dh, String auth) {
        this.endpoint = endpoint;
        this.p256dh = p256dh;
        this.auth = auth;
    }

    public String getDeviceLabel() {
        return deviceLabel;
    }

    public void setDeviceLabel(String deviceLabel) {
        this.deviceLabel = deviceLabel;
    }

    public String getPlatform() {
        return platform;
    }

    public void setPlatform(String platform) {
        this.platform = platform;
    }

    public String getLanguage() {
        return language;
    }

    public void setLanguage(String language) {
        this.language = language;
    }

    public Instant getLastSuccessAt() {
        return lastSuccessAt;
    }

    public void setLastSuccessAt(Instant lastSuccessAt) {
        this.lastSuccessAt = lastSuccessAt;
    }
}
