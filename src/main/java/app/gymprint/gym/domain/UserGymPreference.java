package app.gymprint.gym.domain;

import app.gymprint.domain.OwnedEntity;
import jakarta.persistence.CollectionTable;
import jakarta.persistence.Column;
import jakarta.persistence.ElementCollection;
import jakarta.persistence.Entity;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.MapKeyColumn;
import jakarta.persistence.OrderColumn;
import jakarta.persistence.Table;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

/**
 * Festes Gym oder Anbieter, Favoriten und zuletzt genutzter Standort je Anbieter (#80, FA-GYM-17, docs/02 §3.3). 1:1
 * zum Profil, die ID ist die Profil-ID. Festes Gym und Anbieter schließen sich aus: genau eins oder keins (Dienst und
 * Check-Constraint). Konfliktregel „neuester gewinnt“ je Feld ({@code fieldClock}).
 */
@Entity
@Table(name = "user_gym_preference")
public class UserGymPreference extends OwnedEntity {

    /** Höchstzahl der Favoriten; der Spiegel auf dem Gerät wächst mit jedem. */
    public static final int MAX_FAVORITES = 50;

    @Column(name = "home_gym_id")
    private UUID homeGymId;

    @Column(name = "provider_id")
    private UUID providerId;

    @ElementCollection
    @CollectionTable(name = "user_gym_favorite", joinColumns = @JoinColumn(name = "preference_id"))
    @OrderColumn(name = "position")
    @Column(name = "gym_id", nullable = false)
    private List<UUID> favorites = new ArrayList<>();

    /** Anbieter → zuletzt genutztes Gym dieses Anbieters (für die Gym-Bestimmung in #86). */
    @ElementCollection
    @CollectionTable(name = "user_gym_last_used", joinColumns = @JoinColumn(name = "preference_id"))
    @MapKeyColumn(name = "provider_id")
    @Column(name = "gym_id", nullable = false)
    private Map<UUID, UUID> lastUsed = new LinkedHashMap<>();

    @Column(name = "field_clock")
    private String fieldClock;

    /** Nur für JPA. */
    protected UserGymPreference() {}

    public UserGymPreference(UUID ownerId) {
        super(ownerId, ownerId);
    }

    public UUID getHomeGymId() {
        return homeGymId;
    }

    public UUID getProviderId() {
        return providerId;
    }

    /** Festes Gym; ein Gym hebt den Anbieter auf. */
    public void changeHomeGymId(UUID homeGymId) {
        this.homeGymId = homeGymId;
        if (homeGymId != null) {
            this.providerId = null;
        }
    }

    /** Anbieter; ein Anbieter hebt das feste Gym auf. */
    public void changeProviderId(UUID providerId) {
        this.providerId = providerId;
        if (providerId != null) {
            this.homeGymId = null;
        }
    }

    public List<UUID> getFavorites() {
        return List.copyOf(favorites);
    }

    public void changeFavorites(List<UUID> favorites) {
        this.favorites.clear();
        this.favorites.addAll(favorites);
    }

    public Map<UUID, UUID> getLastUsed() {
        return Map.copyOf(lastUsed);
    }

    public void changeLastUsed(Map<UUID, UUID> lastUsed) {
        this.lastUsed.clear();
        this.lastUsed.putAll(lastUsed);
    }

    public String getFieldClock() {
        return fieldClock;
    }

    public void changeFieldClock(String fieldClock) {
        this.fieldClock = fieldClock;
    }
}
