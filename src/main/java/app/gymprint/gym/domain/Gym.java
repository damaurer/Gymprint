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

    @Column(name = "city", nullable = false, length = 120)
    private String city;

    @Column(name = "country", nullable = false, length = 2)
    private String country;

    @Column(name = "latitude")
    private Double latitude;

    @Column(name = "longitude")
    private Double longitude;

    @Convert(converter = GymConverters.CoordinatesSourceConverter.class)
    @Column(name = "coordinates_source", length = 16)
    private CoordinatesSource coordinatesSource;

    /** Fehlgeschlagene Versuche, die Koordinaten aus der Adresse zu ermitteln (#81). */
    @Column(name = "geocode_attempts", nullable = false)
    private int geocodeAttempts;

    /** Nächster Versuch, fehlende Koordinaten aus der Adresse zu ermitteln; leer = keiner geplant (#81). */
    @Column(name = "geocode_due_at")
    private Instant geocodeDueAt;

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
     * Koordinaten vom Gerät, beide oder keine. Fehlen sie, plant das Gym einen Versuch ein, sie aus der Adresse zu
     * ermitteln ({@code due}); vorhandene beenden jeden geplanten Versuch.
     */
    public void changeCoordinates(Double latitude, Double longitude, Instant due) {
        if ((latitude == null) != (longitude == null)) {
            throw new IllegalArgumentException("latitude and longitude");
        }
        this.latitude = latitude;
        this.longitude = longitude;
        this.coordinatesSource = latitude == null ? null : CoordinatesSource.DEVICE;
        this.geocodeAttempts = 0;
        this.geocodeDueAt = latitude == null ? due : null;
    }

    /** Aus der Adresse ermittelte Koordinaten (#81); beendet die Versuche. */
    public void coordinatesFromAddress(double latitude, double longitude) {
        this.latitude = latitude;
        this.longitude = longitude;
        this.coordinatesSource = CoordinatesSource.ADDRESS;
        this.geocodeAttempts = 0;
        this.geocodeDueAt = null;
    }

    /** Ermitteln misslungen: nächster Versuch zu {@code next}, leer = keiner mehr. */
    public void geocodingFailed(Instant next) {
        this.geocodeAttempts++;
        this.geocodeDueAt = next;
    }

    /** Ermitteln nicht möglich (Dienst nicht erreichbar): später erneut, ohne einen Versuch zu verbrauchen. */
    public void geocodingPostponed(Instant next) {
        this.geocodeDueAt = next;
    }

    /** Kein Ermitteln mehr nötig oder möglich (keine Adresse, zusammengeführt). */
    public void geocodingCancelled() {
        this.geocodeDueAt = null;
    }

    public CoordinatesSource getCoordinatesSource() {
        return coordinatesSource;
    }

    public int getGeocodeAttempts() {
        return geocodeAttempts;
    }

    public Instant getGeocodeDueAt() {
        return geocodeDueAt;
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

    public String getSearchName() {
        return searchName;
    }
}
