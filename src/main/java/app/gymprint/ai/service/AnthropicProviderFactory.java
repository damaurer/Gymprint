package app.gymprint.ai.service;

import app.gymprint.ai.domain.AiModelConfig;
import app.gymprint.ai.domain.AiPurpose;
import app.gymprint.net.OutboundHttp;
import com.anthropic.models.messages.OutputConfig;
import io.micrometer.observation.ObservationRegistry;
import java.net.URI;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import org.springframework.ai.anthropic.AnthropicCacheOptions;
import org.springframework.ai.anthropic.AnthropicCacheStrategy;
import org.springframework.ai.anthropic.AnthropicChatModel;
import org.springframework.ai.anthropic.AnthropicChatOptions;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;

/**
 * Claude von Anthropic (#252, ADR 0108) über {@code spring-ai-anthropic} (offizielles Java-SDK). Der Server meldet sich
 * nur mit einem API-Schlüssel aus dem Geheimnisspeicher an ({@code x-api-key}); Abo- oder OAuth-Token gibt es hier
 * nicht, und Umgebungsvariablen des SDK ({@code ANTHROPIC_API_KEY}, {@code ANTHROPIC_AUTH_TOKEN}) greifen nicht, weil
 * der Schlüssel immer ausdrücklich gesetzt wird.
 *
 * <p>Adresse nur aus {@code gymprint.ai.regions.anthropic}, Verbindung über den ausgehenden Proxy
 * ({@link OutboundHttp#externalProxy(URI)}). Region {@code us} verlangt die Verarbeitung in den USA
 * ({@code inference_geo}), {@code global} überlässt den Ort Anthropic. Denken ist adaptiv mit fester Denktiefe je Zweck;
 * Sprachbefehle laufen bei den Modellen aus {@link AnthropicProperties#voiceThinkingOffModels()} ohne Denken.
 * Systemprompt und Werkzeuge gehen mit Cache-Markierung hinaus. Wiederholungen bei 429, 5xx und Netzfehlern macht das
 * SDK selbst ({@link AiProperties#maxRetries()}), danach übersetzt {@link AnthropicChatModelAdapter} die Fehler.
 */
@Component
class AnthropicProviderFactory implements AiProviderFactory {

    static final String KEY = "anthropic";
    static final String REGION_US = "us";

    private final AiProperties properties;
    private final AnthropicProperties anthropic;
    private final ObjectProvider<ObservationRegistry> observations;

    AnthropicProviderFactory(AiProperties properties, AnthropicProperties anthropic, ObjectProvider<ObservationRegistry> observations) {
        this.properties = properties;
        this.anthropic = anthropic;
        this.observations = observations;
    }

    @Override
    public String key() {
        return KEY;
    }

    @Override
    public boolean needsApiKey() {
        return true;
    }

    @Override
    public Set<String> regions() {
        return properties.regions().getOrDefault(KEY, Map.of()).keySet();
    }

    @Override
    public String defaultModel(AiPurpose purpose) {
        return purpose == AiPurpose.CHAT ? "claude-opus-5-5" : "claude-haiku-5-5";
    }

    @Override
    public ChatModel create(AiModelConfig config, String apiKey) {
        if (!StringUtils.hasText(apiKey)) {
            // Nie auf Umgebungsvariablen des SDK ausweichen (dort könnte ein Abo-Token stehen)
            throw new IllegalStateException("Anthropic needs an API key");
        }
        String baseUrl = properties.baseUrl(KEY, config.getRegion());
        if (baseUrl == null) {
            throw new IllegalStateException("No address for region " + config.getRegion());
        }
        boolean thinking = thinking(config);
        AnthropicChatOptions.Builder options = AnthropicChatOptions.builder()
            .baseUrl(baseUrl)
            .apiKey(apiKey)
            .proxy(OutboundHttp.externalProxy(URI.create(baseUrl)))
            .timeout(properties.readTimeout())
            .maxRetries(properties.maxRetries())
            .model(config.getModel())
            .maxTokens(Math.max(anthropic.maxTokens(), thinking ? anthropic.minMaxTokens() : 0))
            .effort(effort(config.getPurpose() == AiPurpose.CHAT ? anthropic.chatEffort() : anthropic.voiceEffort()));
        // Die Agentenschleife führt je Antwort genau einen Werkzeugaufruf aus; weitere fielen weg und veränderten den
        // Verlauf, an den Claude spätere Denkblöcke bindet
        options.disableParallelToolUse(true);
        if (thinking) {
            options.thinkingAdaptive();
        } else {
            options.thinkingDisabled();
        }
        if (REGION_US.equals(config.getRegion())) {
            options.inferenceGeo(REGION_US);
        }
        if (anthropic.promptCaching()) {
            options.cacheOptions(AnthropicCacheOptions.builder().strategy(AnthropicCacheStrategy.SYSTEM_AND_TOOLS).build());
        }
        AnthropicChatModel model = AnthropicChatModel.builder()
            .options(options.build())
            .observationRegistry(observations.getIfAvailable(() -> ObservationRegistry.NOOP))
            .build();
        return new AnthropicChatModelAdapter(model, thinking, anthropic.minMaxTokens());
    }

    /**
     * Ohne Denken nur die schnellen Zwecke (Sprachbefehle, Geräteerkennung) auf Modellen, die {@code thinking: disabled}
     * annehmen.
     */
    boolean thinking(AiModelConfig config) {
        return !(config.getPurpose() != AiPurpose.CHAT && anthropic.voiceThinkingOffModels().contains(config.getModel()));
    }

    static OutputConfig.Effort effort(String value) {
        return OutputConfig.Effort.of(value.trim().toLowerCase(Locale.ROOT));
    }
}
