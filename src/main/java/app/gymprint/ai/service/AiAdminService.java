package app.gymprint.ai.service;

import app.gymprint.admin.service.AdminAuditService;
import app.gymprint.admin.service.AdminAuditService.AuditEventDto;
import app.gymprint.ai.domain.AiModelConfig;
import app.gymprint.ai.domain.AiPlatformSetting;
import app.gymprint.ai.domain.AiPurpose;
import app.gymprint.ai.repository.AiModelConfigRepository;
import app.gymprint.ai.repository.AiPlatformSettingRepository;
import app.gymprint.exercise.domain.WireValue;
import app.gymprint.web.rest.errors.NotFoundException;
import jakarta.persistence.EntityManager;
import java.math.BigDecimal;
import java.time.Clock;
import java.util.List;
import java.util.Set;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.orm.ObjectOptimisticLockingFailureException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.util.StringUtils;

/**
 * KI-Konfiguration in der Administration (#96, FA-ADM-02, docs/03 A13): Konfigurationen je Zweck anlegen und ändern,
 * „Verbindung testen“, aktivieren (nur nach bestandenem Test für genau diesen Stand, je Zweck eine), der globale
 * Schalter „Trainer für alle aus“ und das Änderungsprotokoll. Jede Aktion protokolliert {@link AdminAuditService}, nur
 * mit Anbieter, Modell und Zweck.
 */
@Service
public class AiAdminService {

    static final String TARGET_CONFIG = "ai_model_config";
    static final String TARGET_PLATFORM = "ai_platform";
    static final int LOG_LIMIT = 50;

    private final AiModelConfigRepository configs;
    private final AiPlatformSettingRepository platform;
    private final ChatModelRegistry registry;
    private final AiConnectionTest connectionTest;
    private final AiSecrets secrets;
    private final AiUsage usage;
    private final AdminAuditService audit;
    private final Clock clock;
    private final TransactionTemplate tx;
    private final EntityManager entityManager;

    AiAdminService(
        AiModelConfigRepository configs,
        AiPlatformSettingRepository platform,
        ChatModelRegistry registry,
        AiConnectionTest connectionTest,
        AiSecrets secrets,
        AiUsage usage,
        AdminAuditService audit,
        Clock clock,
        TransactionTemplate tx,
        EntityManager entityManager
    ) {
        this.configs = configs;
        this.platform = platform;
        this.registry = registry;
        this.connectionTest = connectionTest;
        this.secrets = secrets;
        this.usage = usage;
        this.audit = audit;
        this.clock = clock;
        this.tx = tx;
        this.entityManager = entityManager;
    }

    @Transactional(readOnly = true)
    public Overview overview() {
        List<AiModelConfigDto> list = configs.findAllByOrderByPurposeAscCreatedAtAsc().stream().map(this::dto).toList();
        List<ProviderDto> providers = registry
            .factories()
            .stream()
            .map(factory ->
                new ProviderDto(
                    factory.key(),
                    registry.allowed(factory.key()),
                    factory.needsApiKey(),
                    factory.regions().stream().sorted().toList(),
                    factory.defaultModel(AiPurpose.CHAT),
                    factory.defaultModel(AiPurpose.VOICE),
                    factory.defaultModel(AiPurpose.EQUIPMENT_PHOTO)
                )
            )
            .toList();
        List<UsageDto> today = java.util.Arrays.stream(AiPurpose.values())
            .map(purpose -> {
                AiUsage.Today counts = usage.today(purpose);
                return new UsageDto(purpose.wire(), counts.calls(), counts.failures(), registry.failing(purpose));
            })
            .toList();
        return new Overview(list, providers, platformSetting().isCoachEnabled(), today, audit.listByTargetTypes(Set.of(TARGET_CONFIG, TARGET_PLATFORM), LOG_LIMIT));
    }

    @Transactional
    public AiModelConfigDto create(UUID actorId, String purpose, AiModelConfig.Settings settings) {
        AiPurpose parsed = parsePurpose(purpose);
        validate(settings);
        AiModelConfig config = flushed(new AiModelConfig(UUID.randomUUID(), parsed, normalize(settings)));
        audit.record(actorId, "ai.config.create", TARGET_CONFIG, config.getId(), detail(config));
        return dto(config);
    }

    /** Ändern; eine aktive Konfiguration bleibt nur aktiv, wenn der getestete Stand gleich bleibt. */
    @Transactional
    public AiModelConfigDto change(UUID actorId, UUID id, long version, AiModelConfig.Settings settings) {
        AiModelConfig config = load(id, version);
        validate(settings);
        config.apply(normalize(settings));
        if (config.isActive() && !config.tested()) {
            throw new AiConfigurationException(HttpStatus.CONFLICT, "error.ai.activeNeedsTest");
        }
        audit.record(actorId, "ai.config.change", TARGET_CONFIG, config.getId(), detail(config));
        return dto(flushed(config));
    }

    @Transactional
    public void delete(UUID actorId, UUID id, long version) {
        AiModelConfig config = load(id, version);
        if (config.isActive()) {
            throw new AiConfigurationException(HttpStatus.CONFLICT, "error.ai.activeNotDeletable");
        }
        configs.delete(config);
        audit.record(actorId, "ai.config.delete", TARGET_CONFIG, id, detail(config));
    }

    /**
     * „Verbindung testen“; bestanden merkt sich den Stand, ab dem aktiviert werden darf. Die Aufrufe beim Anbieter
     * laufen außerhalb einer Transaktion; wurde die Konfiguration inzwischen geändert, gilt der Test nicht.
     */
    public TestResult test(UUID actorId, UUID id) {
        AiModelConfig snapshot = tx.execute(status -> configs.findById(id).orElseThrow(NotFoundException::new));
        List<AiConnectionTest.CheckResult> results = connectionTest.run(snapshot);
        boolean passed = AiConnectionTest.passed(results);
        String fingerprint = snapshot.fingerprint();
        AiModelConfig saved = tx.execute(status -> {
            AiModelConfig config = configs.findById(id).orElseThrow(NotFoundException::new);
            boolean current = config.fingerprint().equals(fingerprint);
            if (passed && current) {
                config.markTested(clock.instant());
            }
            audit.record(actorId, passed && current ? "ai.config.test.passed" : "ai.config.test.failed", TARGET_CONFIG, id, detail(config));
            return flushed(config);
        });
        return new TestResult(passed && saved.tested(), results.stream().map(CheckDto::of).toList(), dto(saved));
    }

    /** Aktiviert für ihren Zweck und löst die bisher aktive ab; der nächste Aufruf nutzt die neue. */
    @Transactional
    public AiModelConfigDto activate(UUID actorId, UUID id, long version) {
        AiModelConfig config = load(id, version);
        if (!registry.allowed(config.getProvider())) {
            throw new AiConfigurationException(HttpStatus.CONFLICT, "error.ai.providerBlocked");
        }
        if (!config.tested()) {
            throw new AiConfigurationException(HttpStatus.CONFLICT, "error.ai.notTested");
        }
        if (!config.isActive()) {
            configs
                .findByPurposeAndActiveTrue(config.getPurpose())
                .ifPresent(previous -> {
                    previous.deactivate();
                    configs.save(previous);
                    // Erst die alte ablösen: je Zweck höchstens eine aktive (ux_ai_model_config_purpose)
                    entityManager.flush();
                });
            config.activate();
            audit.record(actorId, "ai.config.activate", TARGET_CONFIG, id, detail(config));
        }
        return dto(flushed(config));
    }

    /** Ohne aktive Konfiguration ist der Zweck aus. */
    @Transactional
    public AiModelConfigDto deactivate(UUID actorId, UUID id, long version) {
        AiModelConfig config = load(id, version);
        if (config.isActive()) {
            config.deactivate();
            audit.record(actorId, "ai.config.deactivate", TARGET_CONFIG, id, detail(config));
        }
        return dto(flushed(config));
    }

    /** „Trainer für alle aus“ ({@code false}) bzw. wieder an. */
    @Transactional
    public boolean changeCoachEnabled(UUID actorId, boolean enabled) {
        AiPlatformSetting setting = platformSetting();
        if (setting.isCoachEnabled() != enabled) {
            setting.changeCoachEnabled(enabled);
            platform.save(setting);
            audit.record(actorId, enabled ? "ai.coach.enable" : "ai.coach.disable", TARGET_PLATFORM, AiPlatformSetting.ID, null);
        }
        return setting.isCoachEnabled();
    }

    /** Speichern und sofort schreiben, damit die Antwort die neue Version trägt. */
    private AiModelConfig flushed(AiModelConfig config) {
        AiModelConfig saved = configs.save(config);
        entityManager.flush();
        return saved;
    }

    private AiPlatformSetting platformSetting() {
        return platform.findById(AiPlatformSetting.ID).orElseThrow(() -> new IllegalStateException("ai_platform_setting missing"));
    }

    private AiModelConfig load(UUID id, long version) {
        AiModelConfig config = configs.findById(id).orElseThrow(NotFoundException::new);
        if (config.getVersion() != version) {
            throw new ObjectOptimisticLockingFailureException(AiModelConfig.class, id);
        }
        return config;
    }

    private void validate(AiModelConfig.Settings settings) {
        AiProviderFactory factory = registry
            .factory(settings.provider())
            .orElseThrow(() -> new AiConfigurationException(HttpStatus.BAD_REQUEST, "error.ai.providerUnknown"));
        if (!factory.regions().contains(settings.region())) {
            throw new AiConfigurationException(HttpStatus.BAD_REQUEST, "error.ai.regionUnknown");
        }
        if (factory.needsApiKey() && !AiSecrets.validReference(settings.apiKeyRef())) {
            throw new AiConfigurationException(HttpStatus.BAD_REQUEST, "error.ai.keyReferenceInvalid");
        }
        if (!factory.needsApiKey() && StringUtils.hasText(settings.apiKeyRef()) && !AiSecrets.validReference(settings.apiKeyRef())) {
            throw new AiConfigurationException(HttpStatus.BAD_REQUEST, "error.ai.keyReferenceInvalid");
        }
    }

    private static AiModelConfig.Settings normalize(AiModelConfig.Settings settings) {
        String reference = StringUtils.hasText(settings.apiKeyRef()) ? settings.apiKeyRef().trim() : null;
        BigDecimal temperature = settings.temperature().setScale(2, java.math.RoundingMode.HALF_UP);
        return new AiModelConfig.Settings(
            settings.provider(),
            settings.model().trim(),
            reference,
            settings.region(),
            settings.contextWindow(),
            temperature,
            settings.maxIterations(),
            settings.dailyQuota(),
            settings.concurrency(),
            settings.debugAllowed()
        );
    }

    private static AiPurpose parsePurpose(String purpose) {
        try {
            return WireValue.parse(AiPurpose.class, purpose);
        } catch (IllegalArgumentException e) {
            throw new AiConfigurationException(HttpStatus.BAD_REQUEST, "error.ai.purposeUnknown");
        }
    }

    /** Nur Zweck, Anbieter, Region und Modell; nie der Schlüssel oder seine Referenz. */
    private static String detail(AiModelConfig config) {
        return "purpose=" + config.getPurpose().wire() + " provider=" + config.getProvider() + " region=" + config.getRegion() + " model=" + config.getModel();
    }

    private AiModelConfigDto dto(AiModelConfig config) {
        AiProviderFactory factory = registry.factory(config.getProvider()).orElse(null);
        boolean keyPresent = factory != null && (!factory.needsApiKey() || secrets.present(config.getApiKeyRef()));
        return AiModelConfigDto.of(config, keyPresent, registry.allowed(config.getProvider()));
    }

    /** Seite „KI-Konfiguration“ auf einen Blick. */
    public record Overview(
        List<AiModelConfigDto> configs,
        List<ProviderDto> providers,
        boolean coachEnabled,
        List<UsageDto> today,
        List<AuditEventDto> log
    ) {}

    /**
     * Anbieter, wie die Administration ihn anbietet.
     *
     * @param allowed in dieser Umgebung freigegeben
     */
    public record ProviderDto(String key, boolean allowed, boolean needsApiKey, List<String> regions, String defaultChatModel, String defaultVoiceModel, String defaultPhotoModel) {}

    /** Aufrufe und Fehler heute auf dieser Instanz, {@code failing} = Ausfallschutz offen. */
    public record UsageDto(String purpose, long calls, long failures, boolean failing) {}

    public record TestResult(boolean passed, List<CheckDto> checks, AiModelConfigDto config) {}

    public record CheckDto(String check, String status, long durationMs, String errorKey) {
        static CheckDto of(AiConnectionTest.CheckResult result) {
            return new CheckDto(result.check().wire(), result.status().wire(), result.durationMs(), result.errorKey());
        }
    }

}
