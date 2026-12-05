package app.gymprint.ai.service;

import app.gymprint.ai.domain.AiModelConfig;
import app.gymprint.ai.domain.AiPurpose;
import app.gymprint.net.OutboundHttp;
import io.micrometer.observation.ObservationRegistry;
import java.net.http.HttpClient;
import java.util.Map;
import java.util.Set;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.mistralai.MistralAiChatModel;
import org.springframework.ai.mistralai.MistralAiChatOptions;
import org.springframework.ai.mistralai.api.MistralAiApi;
import org.springframework.ai.retry.TransientAiException;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.core.retry.RetryPolicy;
import org.springframework.core.retry.RetryTemplate;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;

/**
 * Mistral AI (#96, ADR 0069): Sitz in der EU, natives Tool-Calling und strukturierte Ausgabe nach JSON-Schema. Adresse
 * nur aus {@code gymprint.ai.regions.mistral}; Zeitlimits, Wiederholung mit wachsendem Abstand bei 429, 5xx und
 * Netzfehlern aus {@link AiProperties}. Die Beobachtung von Spring AI (Metriken {@code gen_ai.client.*}) läuft mit,
 * Prompt- und Antwortinhalte erfasst sie ohne die Autokonfiguration nicht.
 */
@Component
class MistralProviderFactory implements AiProviderFactory {

    static final String KEY = "mistral";

    private final AiProperties properties;
    private final ObjectProvider<ObservationRegistry> observations;

    MistralProviderFactory(AiProperties properties, ObjectProvider<ObservationRegistry> observations) {
        this.properties = properties;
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
        // Mistral Small nimmt auch Bilder an (Geräteerkennung, #253)
        return purpose == AiPurpose.CHAT ? MistralAiApi.ChatModel.MISTRAL_MEDIUM.getValue() : MistralAiApi.ChatModel.MISTRAL_SMALL.getValue();
    }

    @Override
    public ChatModel create(AiModelConfig config, String apiKey) {
        String baseUrl = properties.baseUrl(KEY, config.getRegion());
        if (baseUrl == null) {
            throw new IllegalStateException("No address for region " + config.getRegion());
        }
        // HTTP/2 nur über TLS (ALPN); ohne TLS (nur Tests gegen WireMock) kein Upgrade-Versuch auf h2c
        HttpClient.Version version = baseUrl.startsWith("https:") ? HttpClient.Version.HTTP_2 : HttpClient.Version.HTTP_1_1;
        HttpClient http = OutboundHttp.external().version(version).connectTimeout(properties.connectTimeout()).build();
        JdkClientHttpRequestFactory requests = new JdkClientHttpRequestFactory(http);
        requests.setReadTimeout(properties.readTimeout());
        MistralAiApi api = MistralAiApi.builder()
            .baseUrl(baseUrl)
            .apiKey(apiKey)
            .restClientBuilder(RestClient.builder().requestFactory(requests))
            // Strom (#98) über denselben JDK-Client: gleicher Proxy, gleiche Zeitlimits, kein Netty
            .webClientBuilder(org.springframework.web.reactive.function.client.WebClient.builder().clientConnector(streaming(http, properties)))
            .responseErrorHandler(AiHttpErrors.INSTANCE)
            .build();
        MistralAiChatOptions options = MistralAiChatOptions.builder()
            .model(config.getModel())
            .temperature(config.getTemperature().doubleValue())
            .build();
        return MistralAiChatModel.builder()
            .mistralAiApi(api)
            .options(options)
            .retryTemplate(retryTemplate(properties))
            .observationRegistry(observations.getIfAvailable(() -> ObservationRegistry.NOOP))
            .build();
    }

    static RetryTemplate retryTemplate(AiProperties properties) {
        RetryPolicy policy = RetryPolicy.builder()
            .maxRetries(properties.maxRetries())
            .includes(TransientAiException.class, ResourceAccessException.class)
            .delay(properties.initialRetryDelay())
            .multiplier(2)
            .maxDelay(properties.maxRetryDelay())
            .build();
        return new RetryTemplate(policy);
    }

    private static org.springframework.http.client.reactive.JdkClientHttpConnector streaming(HttpClient http, AiProperties properties) {
        org.springframework.http.client.reactive.JdkClientHttpConnector connector = new org.springframework.http.client.reactive.JdkClientHttpConnector(http);
        connector.setReadTimeout(properties.readTimeout());
        return connector;
    }
}
