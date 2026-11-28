package app.gymprint.settings.service;

import app.gymprint.account.data.UserDataRegistry;
import app.gymprint.account.data.UserDataStatistic;
import app.gymprint.settings.domain.UserSettings;
import app.gymprint.settings.repository.UserSettingsRepository;
import java.time.LocalTime;
import java.time.format.DateTimeParseException;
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

    /** Gewichtseinheit der Person ({@code kg} oder {@code lb}), z. B. für Texte an Kontrahenten (#118); Standard kg. */
    @Transactional(readOnly = true)
    public String weightUnit(UUID ownerId) {
        return settings.findByIdAndOwnerId(ownerId, ownerId).map(UserSettings::getWeightUnit).filter("lb"::equals).orElse("kg");
    }

    /**
     * Erinnerung und Schalter je Anlass (#92) mit Standardwerten für nicht gewählte Felder. Eine unlesbare Uhrzeit
     * (kann nur aus alten Daten kommen) gilt als Standard.
     */
    @Transactional(readOnly = true)
    public NotificationSettings notifications(UUID ownerId) {
        return settings
            .findByIdAndOwnerId(ownerId, ownerId)
            .map(entity ->
                new NotificationSettings(
                    orDefault(entity.getReminderEnabled(), UserSettings.DEFAULT_REMINDER_ENABLED),
                    time(entity.getReminderTime()),
                    entity.getReminderDays() != null ? entity.getReminderDays() & 0x7f : UserSettings.DEFAULT_REMINDER_DAYS,
                    orDefault(entity.getNotifyPlanProposal(), UserSettings.DEFAULT_NOTIFY),
                    orDefault(entity.getNotifyProposalExpiring(), UserSettings.DEFAULT_NOTIFY),
                    orDefault(entity.getNotifyCoachAnswer(), UserSettings.DEFAULT_NOTIFY)
                )
            )
            .orElse(NotificationSettings.DEFAULTS);
    }

    private static boolean orDefault(Boolean value, boolean fallback) {
        return value != null ? value : fallback;
    }

    private static LocalTime time(String value) {
        try {
            return value != null ? LocalTime.parse(value) : LocalTime.parse(UserSettings.DEFAULT_REMINDER_TIME);
        } catch (DateTimeParseException e) {
            return LocalTime.parse(UserSettings.DEFAULT_REMINDER_TIME);
        }
    }

    /**
     * Wirksame Einstellungen zu Benachrichtigungen (#92).
     *
     * @param reminderEnabled an Trainingstagen erinnern
     * @param reminderTime Ortszeit der Erinnerung in der Zeitzone des Profils
     * @param reminderDays Wochentage als Bitmaske, Bit 0 = Montag bis Bit 6 = Sonntag
     * @param planProposal „Neuer Planvorschlag“
     * @param proposalExpiring „Vorschlag läuft bald ab“
     * @param coachAnswer „KI-Antwort fertig“
     */
    public record NotificationSettings(
        boolean reminderEnabled,
        LocalTime reminderTime,
        int reminderDays,
        boolean planProposal,
        boolean proposalExpiring,
        boolean coachAnswer
    ) {
        public static final NotificationSettings DEFAULTS = new NotificationSettings(
            UserSettings.DEFAULT_REMINDER_ENABLED,
            LocalTime.parse(UserSettings.DEFAULT_REMINDER_TIME),
            UserSettings.DEFAULT_REMINDER_DAYS,
            UserSettings.DEFAULT_NOTIFY,
            UserSettings.DEFAULT_NOTIFY,
            UserSettings.DEFAULT_NOTIFY
        );

        /** Ist der ISO-Wochentag (1 = Montag) gewählt? */
        public boolean remindsOn(java.time.DayOfWeek day) {
            return (reminderDays & (1 << (day.getValue() - 1))) != 0;
        }
    }

    /** Kennzahlen für die Einstellungen (FA-SET-08) über die Zählung der Module. */
    public StatisticsDto statistics(UUID ownerId) {
        Map<UserDataStatistic, Long> totals = registry.statistics(ownerId);
        return new StatisticsDto(totals.get(UserDataStatistic.WORKOUTS), totals.get(UserDataStatistic.PLANS), totals.get(UserDataStatistic.EXERCISES));
    }

    /** Einheiten, Pläne und eigene Übungen der Person. */
    public record StatisticsDto(long workouts, long plans, long exercises) {}
}
