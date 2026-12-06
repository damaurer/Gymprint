package app.gymprint.gym.domain;

import app.gymprint.domain.AbstractEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

/**
 * Gym als gemeinsame Daten aller Mitglieder (#80, docs/02 §3.3, FA-GYM-01). Bewusst keine {@code OwnedEntity}: Wer es
 * lesen darf, entscheidet allein {@code GymAccessPolicy}. {@code createdBy} ist nur intern (Missbrauchsschutz) und wird
 * bei der Kontolöschung geleert; das Gym bleibt dabei erhalten (E-19).
 *
 * <p>Die Suchspalten ({@code searchName}, {@code searchCity}, {@code searchText}) setzt {@link #indexSearch} aus Name,
 * Anbieter und Ort; jede Änderung an diesen Feldern ruft es auf.
 */
@Entity
@Table(name = "gym")
public class Gym extends AbstractEntity {

    @Column(name = "name", nullable = false, length = 200)
    private String name;

    @Column(name = "provider_id")
    private UUID providerId;

    @Column(name = "address", length = 300)
    private String address;

    @Column(name = "postal_code", length = 20)
    private String postalCode;

    /** Leer bei Homegyms (#89). */
    @Column(name = "city", length = 120)
    private String city;

    /** Leer bei Homegyms (#89). */
    @Column(name = "country", length = 2)
    private String country;

    @Column(name = "latitude")
    private Double latitude;

    @Column(name = "longitude")
    private Double longitude;

    @Column(name = "time_zone", nullable = false, length = 64)
    private String timeZone;

    @Convert(converter = GymConverters.StatusConverter.class)
    @Column(name = "status", nullable = false, length = 16)
    private GymStatus status = GymStatus.ACTIVE;

    @Column(name = "merged_into_id")
    private UUID mergedIntoId;

    @Convert(converter = GymConverters.KindConverter.class)
    @Column(name = "kind", nullable = false, length = 16)
    private GymKind kind = GymKind.PUBLIC;

    @Column(name = "created_by")
    private UUID createdBy;

    /** Eigentümer eines Homegyms (#89); bei öffentlichen Gyms leer, bei der Kontolöschung geleert. */
    @Column(name = "home_owner_id")
    private UUID homeOwnerId;

    /** Gelöschtes Homegym (#89): bleibt für Verweise stehen, ist aber für niemanden mehr lesbar. */
    @Column(name = "deleted_at")
    private Instant deletedAt;

    @Column(name = "search_name", nullable = false)
    private String searchName;

    @Column(name = "search_city", nullable = false)
    private String searchCity;

    @Column(name = "search_text", nullable = false)
    private String searchText;

    /** Nur für JPA. */
    protected Gym() {}

    public Gym(UUID id, String name, String city, String country, String timeZone, UUID createdBy) {
        super(id);
        this.name = Objects.requireNonNull(name, "name");
        this.city = Objects.requireNonNull(city, "city");
        this.country = Objects.requireNonNull(country, "country");
        this.timeZone = Objects.requireNonNull(timeZone, "timeZone");
        this.createdBy = createdBy;
        indexSearch(null);
    }

    /**
     * Homegym (#89, FA-GYM-18): nur Name, Zeitzone und Eigentümer; ohne Adresse, Ort, Land und Koordinaten, nie in der
     * Suche.
     */
    public static Gym home(UUID id, String name, String timeZone, UUID ownerId) {
        return new Gym(id, name, timeZone, ownerId);
    }

    private Gym(UUID id, String name, String timeZone, UUID ownerId) {
        super(id);
        this.name = Objects.requireNonNull(name, "name");
        this.timeZone = Objects.requireNonNull(timeZone, "timeZone");
        this.kind = GymKind.HOME;
        this.homeOwnerId = Objects.requireNonNull(ownerId, "ownerId");
        this.createdBy = ownerId;
        indexSearch(null);
    }

    /** Setzt die Suchspalten aus Name, Anbieter (Name, falls vorhanden) und Ort. */
    public void indexSearch(String providerName) {
        this.searchName = GymSearchText.normalize(name);
        this.searchCity = GymSearchText.normalize(city);
        this.searchText = GymSearchText.of(name, providerName, city);
    }

    public String getName() {
        return name;
    }

    /** Stammdaten ändern (#88); danach {@link #indexSearch} aufrufen. */
    public void changeName(String name) {
        this.name = Objects.requireNonNull(name, "name");
    }

    /** Stammdaten ändern (#88); danach {@link #indexSearch} aufrufen. */
    public void changeCity(String city) {
        this.city = Objects.requireNonNull(city, "city");
    }

    public UUID getProviderId() {
        return providerId;
    }

    public void changeProviderId(UUID providerId) {
        this.providerId = providerId;
    }

    public String getAddress() {
        return address;
    }

    public void changeAddress(String address) {
        this.address = address;
    }

    public String getPostalCode() {
        return postalCode;
    }

    public void changePostalCode(String postalCode) {
        this.postalCode = postalCode;
    }

    public String getCity() {
        return city;
    }

    public String getCountry() {
        return country;
    }

    public Double getLatitude() {
        return latitude;
    }

    public Double getLongitude() {
        return longitude;
    }

    /**
     * Koordinaten, beide oder keine. Sie kommen nur vom Gerät (Standort beim Anlegen vor Ort); aus der Adresse werden
     * keine ermittelt (ADR 0115). Ohne Koordinaten findet nur die Suche nach Name und Ort das Gym.
     */
    public void changeCoordinates(Double latitude, Double longitude) {
        if ((latitude == null) != (longitude == null)) {
            throw new IllegalArgumentException("latitude and longitude");
        }
        this.latitude = latitude;
        this.longitude = longitude;
    }

    public String getTimeZone() {
        return timeZone;
    }

    public GymStatus getStatus() {
        return status;
    }

    public UUID getMergedIntoId() {
        return mergedIntoId;
    }

    public GymKind getKind() {
        return kind;
    }

    public UUID getCreatedBy() {
        return createdBy;
    }

    public UUID getHomeOwnerId() {
        return homeOwnerId;
    }

    public Instant getDeletedAt() {
        return deletedAt;
    }

    public boolean isDeleted() {
        return deletedAt != null;
    }

    /**
     * Homegym löschen (#89, FA-GYM-18c): nur markiert, damit Einheiten und Programme ihren Bezug behalten. Name und
     * Eigentümer gehen, weil sie persönliche Daten sind.
     */
    public void markDeleted(Instant at, String placeholderName) {
        this.deletedAt = Objects.requireNonNull(at, "at");
        this.homeOwnerId = null;
        this.createdBy = null;
        this.name = Objects.requireNonNull(placeholderName, "placeholderName");
        indexSearch(null);
    }

    public String getSearchName() {
        return searchName;
    }

    /** Moderation (#90): gesperrt bzw. wieder aktiv; ein zusammengeführtes Gym bleibt, wie es ist. */
    public void changeBlocked(boolean blocked) {
        if (status == GymStatus.MERGED) {
            throw new IllegalStateException("merged");
        }
        this.status = blocked ? GymStatus.BLOCKED : GymStatus.ACTIVE;
    }

    /** Moderation (#90): in {@code targetId} zusammengeführt; Abfragen leiten danach auf das Ziel um. */
    public void mergeInto(UUID targetId) {
        if (status == GymStatus.MERGED || Objects.equals(targetId, getId())) {
            throw new IllegalStateException("merged");
        }
        this.status = GymStatus.MERGED;
        this.mergedIntoId = Objects.requireNonNull(targetId, "targetId");
    }
}
