package app.gymprint.ai.domain;

import app.gymprint.domain.AbstractEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.util.UUID;

/** Globale Einstellungen der KI-Plattform (#96): genau eine Zeile mit {@link #ID}, angelegt vom Changelog. */
@Entity
@Table(name = "ai_platform_setting")
public class AiPlatformSetting extends AbstractEntity {

    public static final UUID ID = UUID.fromString("00000000-0000-0000-0000-0000000000a1");

    /** {@code false} = „Trainer für alle aus“: keine Anfrage verlässt den Server. */
    @Column(name = "coach_enabled", nullable = false)
    private boolean coachEnabled = true;

    /** Nur für JPA. */
    protected AiPlatformSetting() {}

    public boolean isCoachEnabled() {
        return coachEnabled;
    }

    public void changeCoachEnabled(boolean coachEnabled) {
        this.coachEnabled = coachEnabled;
    }
}
