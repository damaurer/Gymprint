package app.gymprint.gym.domain;

import app.gymprint.domain.AbstractEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.util.Objects;
import java.util.UUID;

/**
 * Anbieter (Kette) mehrerer Gyms, global (docs/02 §3.3, #80). Gepflegt von der Administration (#90) und über den Seed
 * der Entwicklung; der Suchname hält sich über {@link GymSearchText} selbst aktuell.
 */
@Entity
@Table(name = "provider")
public class Provider extends AbstractEntity {

    @Column(name = "name", nullable = false, length = 200)
    private String name;

    @Column(name = "website", length = 500)
    private String website;

    @Column(name = "active", nullable = false)
    private boolean active = true;

    @Column(name = "search_name", nullable = false)
    private String searchName;

    /** Nur für JPA. */
    protected Provider() {}

    public Provider(UUID id, String name) {
        super(id);
        rename(name);
    }

    public String getName() {
        return name;
    }

    public void rename(String name) {
        this.name = Objects.requireNonNull(name, "name");
        this.searchName = GymSearchText.normalize(name);
    }

    public String getWebsite() {
        return website;
    }

    public void changeWebsite(String website) {
        this.website = website;
    }

    public boolean isActive() {
        return active;
    }

    public void changeActive(boolean active) {
        this.active = active;
    }
}
