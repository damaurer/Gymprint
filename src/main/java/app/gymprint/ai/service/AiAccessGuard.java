package app.gymprint.ai.service;

import app.gymprint.ai.domain.AiModelConfig;
import app.gymprint.ai.domain.AiPlatformSetting;
import app.gymprint.ai.domain.AiPurpose;
import app.gymprint.ai.repository.AiModelConfigRepository;
import app.gymprint.ai.repository.AiPlatformSettingRepository;
import app.gymprint.settings.service.UserSettingsService;
import java.util.UUID;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

/**
 * Prüfung vor jedem Modellaufruf für eine Person (#96, FA-AI, NFA-06): „KI-Trainer verwenden“ der Person (#51), der
 * globale Schalter „Trainer für alle aus“, eine aktive Konfiguration mit erlaubtem Anbieter und die Abrechnung (#255:
 * Zahlungsmittel hinterlegt, keine offene Rechnung, sofern die Kosten weitergegeben werden, {@link AiBillingGate}).
 * Schlägt eine Prüfung fehl, verlässt nichts den Server ({@link AiUnavailableException}).
 */
@Component
public class AiAccessGuard {

    private final UserSettingsService settings;
    private final AiPlatformSettingRepository platform;
    private final AiModelConfigRepository configs;
    private final ChatModelRegistry registry;
    private final ObjectProvider<AiBillingGate> billing;

    public AiAccessGuard(
        UserSettingsService settings,
        AiPlatformSettingRepository platform,
        AiModelConfigRepository configs,
        ChatModelRegistry registry,
        ObjectProvider<AiBillingGate> billing
    ) {
        this.settings = settings;
        this.platform = platform;
        this.configs = configs;
        this.registry = registry;
        this.billing = billing;
    }

    /** Aktive Konfiguration, wenn die Person den Zweck jetzt nutzen darf; sonst die Ausnahme mit dem Grund. */
    @Transactional(readOnly = true)
    public AiModelConfig check(UUID ownerId, AiPurpose purpose) {
        if (!settings.aiEnabled(ownerId)) {
            throw new AiUnavailableException(AiUnavailableException.Reason.USER_DISABLED);
        }
        if (!coachEnabled()) {
            throw new AiUnavailableException(AiUnavailableException.Reason.GLOBALLY_DISABLED);
        }
        AiModelConfig config = configs
            .findByPurposeAndActiveTrue(purpose)
            .orElseThrow(() -> new AiUnavailableException(AiUnavailableException.Reason.NOT_CONFIGURED));
        if (!registry.allowed(config.getProvider())) {
            throw new AiUnavailableException(AiUnavailableException.Reason.PROVIDER_BLOCKED);
        }
        AiBillingGate gate = billing.getIfAvailable();
        if (gate != null) {
            gate.blocked(ownerId).ifPresent(reason -> {
                throw new AiUnavailableException(reason);
            });
        }
        return config;
    }

    /**
     * Aktive Konfiguration für einen Lauf ohne Person (#104, Stapellauf für den Grundbestand): globaler Schalter,
     * aktive Konfiguration und freigegebener Anbieter; eine Einstellung einer Person gibt es dabei nicht.
     */
    @Transactional(readOnly = true)
    public AiModelConfig checkWithoutPerson(AiPurpose purpose) {
        if (!coachEnabled()) {
            throw new AiUnavailableException(AiUnavailableException.Reason.GLOBALLY_DISABLED);
        }
        AiModelConfig config = configs
            .findByPurposeAndActiveTrue(purpose)
            .orElseThrow(() -> new AiUnavailableException(AiUnavailableException.Reason.NOT_CONFIGURED));
        if (!registry.allowed(config.getProvider())) {
            throw new AiUnavailableException(AiUnavailableException.Reason.PROVIDER_BLOCKED);
        }
        return config;
    }

    /** „Trainer für alle aus“ = {@code false}. */
    @Transactional(readOnly = true)
    public boolean coachEnabled() {
        return platform.findById(AiPlatformSetting.ID).map(AiPlatformSetting::isCoachEnabled).orElse(true);
    }
}
