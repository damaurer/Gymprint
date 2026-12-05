package app.gymprint.ai.service;

import app.gymprint.ai.domain.AiModelConfig;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

/**
 * Modellkonfiguration für die Administration (#96). Statt des Schlüssels nur die Referenz und ob der Geheimnisspeicher
 * einen Wert dazu hat ({@code apiKeyPresent}).
 *
 * @param tested Verbindungstest für den aktuellen Stand bestanden; Voraussetzung für {@code active}
 * @param providerAllowed Anbieter ist in dieser Umgebung freigegeben ({@code gymprint.ai.allowed-providers})
 */
public record AiModelConfigDto(
    UUID id,
    long version,
    String purpose,
    String provider,
    String model,
    String apiKeyRef,
    boolean apiKeyPresent,
    String region,
    int contextWindow,
    BigDecimal temperature,
    int maxIterations,
    int dailyQuota,
    int concurrency,
    boolean debugAllowed,
    boolean active,
    boolean tested,
    Instant testedAt,
    boolean providerAllowed,
    Instant updatedAt
) {
    static AiModelConfigDto of(AiModelConfig config, boolean apiKeyPresent, boolean providerAllowed) {
        return new AiModelConfigDto(
            config.getId(),
            config.getVersion(),
            config.getPurpose().wire(),
            config.getProvider(),
            config.getModel(),
            config.getApiKeyRef(),
            apiKeyPresent,
            config.getRegion(),
            config.getContextWindow(),
            config.getTemperature(),
            config.getMaxIterations(),
            config.getDailyQuota(),
            config.getConcurrency(),
            config.isDebugAllowed(),
            config.isActive(),
            config.tested(),
            config.getTestedAt(),
            providerAllowed,
            config.getUpdatedAt()
        );
    }
}
