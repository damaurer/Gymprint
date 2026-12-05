package app.gymprint.settings.service;

import app.gymprint.account.data.UserDataRegistry;
import app.gymprint.account.data.UserDataStatistic;
import app.gymprint.settings.domain.UserSettings;
import app.gymprint.settings.repository.UserSettingsRepository;
import java.util.Map;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Lesender Zugang zu den Einstellungen für andere Module (#51). Geschrieben wird nur über die Synchronisation
 * ({@link UserSettingsSyncHandler}), damit jede Änderung auf allen Geräten ankommt.
 */
@Service
public class UserSettingsService {

    private final UserSettingsRepository settings;
    private final UserDataRegistry registry;

    public UserSettingsService(UserSettingsRepository settings, UserDataRegistry registry) {
        this.settings = settings;
        this.registry = registry;
    }

    /**
     * „KI-Trainer verwenden“ (FA-AI-14). Ist es aus, startet das Modul {@code ai} keinen Agentenlauf und übergibt nichts
     * an ein Sprachmodell (Prüfung in #96 und #98). Ohne gespeicherte Einstellungen gilt der Standard „an“.
     */
    @Transactional(readOnly = true)
    public boolean aiEnabled(UUID ownerId) {
        return settings.findByIdAndOwnerId(ownerId, ownerId).map(UserSettings::aiEnabledOrDefault).orElse(UserSettings.DEFAULT_AI_ENABLED);
    }

    /** Wochenbeginn (1 = Montag bis 7 = Sonntag, E-39), ohne gespeicherte Einstellung der Standard. */
    @Transactional(readOnly = true)
    public int weekStart(UUID ownerId) {
        return settings
            .findByIdAndOwnerId(ownerId, ownerId)
            .map(UserSettings::getWeekStart)
            .filter(day -> day >= 1 && day <= 7)
            .orElse(UserSettings.DEFAULT_WEEK_START);
    }

    /**
     * Gewählte Sprache der App ({@code de} oder {@code en}), z. B. für Texte von Benachrichtigungen (#91); {@code null},
     * wenn die Person keine gewählt hat (dann gilt die Sprache des Geräts).
     */
    @Transactional(readOnly = true)
    public String language(UUID ownerId) {
        return settings.findByIdAndOwnerId(ownerId, ownerId).map(UserSettings::getLanguage).orElse(null);
    }

    /** Kennzahlen für die Einstellungen (FA-SET-08) über die Zählung der Module. */
    public StatisticsDto statistics(UUID ownerId) {
        Map<UserDataStatistic, Long> totals = registry.statistics(ownerId);
        return new StatisticsDto(totals.get(UserDataStatistic.WORKOUTS), totals.get(UserDataStatistic.PLANS), totals.get(UserDataStatistic.EXERCISES));
    }

    /** Einheiten, Pläne und eigene Übungen der Person. */
    public record StatisticsDto(long workouts, long plans, long exercises) {}
}
