package app.gymprint.ai;

import app.gymprint.ai.domain.AiModelConfig;
import app.gymprint.ai.domain.AiPlatformSetting;
import app.gymprint.ai.domain.AiPurpose;
import app.gymprint.ai.repository.AiModelConfigRepository;
import app.gymprint.ai.repository.AiPlatformSettingRepository;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;
import org.springframework.transaction.support.TransactionTemplate;

/** Testdaten der KI-Plattform (#96). Tests teilen sich die Datenbank: vorher alles deaktivieren. */
public final class AiTestSupport {

    /** Wert der Schlüssel-Referenz {@link #KEY_REF} (Systemeigenschaft, Environment liest sie live). */
    public static final String KEY_VALUE = "sk-test-0000-geheim";
    public static final String KEY_REF = "GYMPRINT_AI_KEY_TEST";

    static {
        System.setProperty(KEY_REF, KEY_VALUE);
    }

    private AiTestSupport() {}

    public static AiModelConfig.Settings replay() {
        return new AiModelConfig.Settings("replay", "fixtures", null, "local", 32_000, new BigDecimal("0.20"), 8, 10, 2, false);
    }

    public static AiModelConfig.Settings mistral(String model) {
        return new AiModelConfig.Settings("mistral", model, KEY_REF, "test", 128_000, new BigDecimal("0.30"), 8, 10, 2, false);
    }

    /** Claude (#252) gegen den WireMock aus {@code PhotonStubTestcontainer} (Region {@code test}). */
    public static AiModelConfig.Settings claude(String model) {
        return new AiModelConfig.Settings("anthropic", model, KEY_REF, "test", 200_000, new BigDecimal("0.30"), 8, 10, 2, false);
    }

    /** Alle Konfigurationen aus, Trainer für alle an. */
    public static void reset(TransactionTemplate tx, AiModelConfigRepository configs, AiPlatformSettingRepository platform) {
        tx.executeWithoutResult(status -> {
            configs.findAllByOrderByPurposeAscCreatedAtAsc().forEach(config -> {
                config.deactivate();
                configs.save(config);
            });
            AiPlatformSetting setting = platform.findById(AiPlatformSetting.ID).orElseThrow();
            setting.changeCoachEnabled(true);
            platform.save(setting);
        });
    }

    /** Getestet und aktiv, ohne über die Administration zu gehen. */
    public static AiModelConfig activate(TransactionTemplate tx, jakarta.persistence.EntityManager entityManager, AiModelConfigRepository configs, AiPurpose purpose, AiModelConfig.Settings settings) {
        return tx.execute(status -> {
            configs.findByPurposeAndActiveTrue(purpose).ifPresent(previous -> {
                previous.deactivate();
                configs.save(previous);
                entityManager.flush();
            });
            AiModelConfig config = new AiModelConfig(UUID.randomUUID(), purpose, settings);
            config.markTested(Instant.now());
            config.activate();
            return configs.save(config);
        });
    }
}
