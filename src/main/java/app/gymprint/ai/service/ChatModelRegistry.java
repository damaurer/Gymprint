package app.gymprint.ai.service;

import app.gymprint.ai.anonymization.AnonymizationAdvisor;
import app.gymprint.ai.domain.AiModelConfig;
import app.gymprint.ai.domain.AiPurpose;
import io.micrometer.observation.ObservationRegistry;
import java.nio.file.Path;
import java.time.Clock;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.Function;
import java.util.stream.Collectors;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.api.Advisor;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;
import tools.jackson.databind.json.JsonMapper;

/**
 * Baut den {@code ChatClient} einer Modellkonfiguration (#96, FA-ADM-02, ADR 0069) und hält ihn je Zweck vor. Der
 * Schlüssel ist ID und Version der aktiven Konfiguration: Nach einer Änderung oder einem Wechsel baut der nächste
 * Aufruf neu, ohne Neuauslieferung und auf allen Instanzen; laufende Agentenläufe behalten ihren Client und enden mit
 * der alten Konfiguration.
 *
 * <p>Jeder Client hat dieselbe Kette: Werkzeug-Advisor von Spring AI, {@link AiResilienceAdvisor} (Ausfallschutz,
 * Parallelität, Metriken), dann alle {@link AiRequestAdvisor} (Pflicht: {@link AnonymizationAdvisor}, #97), dann das Modell.
 */
@Component
public class ChatModelRegistry {

    private final Map<String, AiProviderFactory> factories;
    private final AiProperties properties;
    private final AiSecrets secrets;
    private final AiUsage usage;
    private final AiCostRecorder costs;
    private final Clock clock;
    private final JsonMapper json;
    private final ObjectProvider<ObservationRegistry> observations;
    private final List<AiRequestAdvisor> requestAdvisors;
    private final Map<AiPurpose, AiCircuitBreaker> breakers = new EnumMap<>(AiPurpose.class);
    private final Map<AiPurpose, Cached> cache = new ConcurrentHashMap<>();

    ChatModelRegistry(
        List<AiProviderFactory> factories,
        AiProperties properties,
        AiSecrets secrets,
        AiUsage usage,
        AiCostRecorder costs,
        Clock clock,
        JsonMapper json,
        ObjectProvider<ObservationRegistry> observations,
        List<AiRequestAdvisor> requestAdvisors
    ) {
        this.factories = factories.stream().collect(Collectors.toUnmodifiableMap(AiProviderFactory::key, Function.identity()));
        this.properties = properties;
        this.secrets = secrets;
        this.usage = usage;
        this.costs = costs;
        this.clock = clock;
        this.json = json;
        this.observations = observations;
        for (AiRequestAdvisor advisor : requestAdvisors) {
            // Innerhalb der Werkzeugschleife und nach dem Ausfallschutz: sonst gingen z. B. Werkzeugergebnisse an der
            // Anonymisierung (#97) vorbei zum Anbieter
            if (advisor.getOrder() <= AiResilienceAdvisor.ORDER) {
                throw new IllegalStateException("AiRequestAdvisor " + advisor.getName() + " must have an order after " + AiResilienceAdvisor.ORDER);
            }
        }
        this.requestAdvisors = List.copyOf(requestAdvisors);
        for (AiPurpose purpose : AiPurpose.values()) {
            breakers.put(purpose, newBreaker());
        }
    }

    /** Anbieter nach Schlüssel. */
    public Optional<AiProviderFactory> factory(String provider) {
        return Optional.ofNullable(factories.get(provider));
    }

    public List<AiProviderFactory> factories() {
        return factories.values().stream().sorted(java.util.Comparator.comparing(AiProviderFactory::key)).toList();
    }

    /** Ob Konfigurationen den Anbieter verwenden dürfen ({@code gymprint.ai.allowed-providers}). */
    public boolean allowed(String provider) {
        return properties.allowedProviders().contains(provider) && factories.containsKey(provider);
    }

    /** Client der aktiven Konfiguration; nur über {@link AiAccessGuard} bzw. {@link AiGateway}. */
    synchronized ChatClient active(AiModelConfig config) {
        Cached cached = cache.get(config.getPurpose());
        if (cached != null && cached.id().equals(config.getId()) && cached.version() == config.getVersion()) {
            return cached.client();
        }
        if (cached != null && !cached.id().equals(config.getId())) {
            // Andere Konfiguration (Anbieter- oder Modellwechsel, #98): ihr Ausfallschutz beginnt geschlossen
            breakers.put(config.getPurpose(), newBreaker());
        }
        ChatClient client = build(config, breakers.get(config.getPurpose()));
        cache.put(config.getPurpose(), new Cached(config.getId(), config.getVersion(), client));
        return client;
    }

    /** Eigener Client für „Verbindung testen“: eigener Ausfallschutz, der den laufenden Betrieb nicht berührt. */
    ChatClient forTest(AiModelConfig config) {
        return build(config, newBreaker());
    }

    /** Ausfallschutz des Zwecks offen (für die Administration). */
    public synchronized boolean failing(AiPurpose purpose) {
        return breakers.get(purpose).open();
    }

    private ChatClient build(AiModelConfig config, AiCircuitBreaker breaker) {
        if (!allowed(config.getProvider())) {
            throw new AiUnavailableException(AiUnavailableException.Reason.PROVIDER_BLOCKED);
        }
        // Ohne Anonymisierung in der Kette verlässt keine Anfrage den Server (#97)
        if (requestAdvisors.stream().noneMatch(AnonymizationAdvisor.class::isInstance)) {
            throw new AiUnavailableException(AiUnavailableException.Reason.NOT_ANONYMIZED);
        }
        AiProviderFactory factory = factories.get(config.getProvider());
        if (!factory.regions().contains(config.getRegion())) {
            throw new AiConfigurationException(HttpStatus.CONFLICT, "error.ai.regionUnknown");
        }
        String apiKey = "";
        if (factory.needsApiKey()) {
            apiKey = secrets.resolve(config.getApiKeyRef()).orElseThrow(() -> new AiConfigurationException(HttpStatus.CONFLICT, "error.ai.keyMissing"));
        }
        ChatModel model = factory.create(config, apiKey);
        if (StringUtils.hasText(properties.recordDir()) && !ReplayProviderFactory.KEY.equals(factory.key())) {
            model = new RecordingChatModel(model, Path.of(properties.recordDir()), json);
        }
        List<Advisor> advisors = new ArrayList<>();
        advisors.add(new AiResilienceAdvisor(config.getPurpose(), config.getModel(), breaker, config.getConcurrency(), usage, costs));
        advisors.addAll(requestAdvisors);
        return ChatClient.builder(model, observations.getIfAvailable(() -> ObservationRegistry.NOOP), null, null).defaultAdvisors(advisors).build();
    }

    private AiCircuitBreaker newBreaker() {
        return new AiCircuitBreaker(properties.failureThreshold(), properties.openDuration(), clock);
    }

    private record Cached(UUID id, long version, ChatClient client) {}
}
