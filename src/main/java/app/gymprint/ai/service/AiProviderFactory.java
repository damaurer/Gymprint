package app.gymprint.ai.service;

import app.gymprint.ai.domain.AiModelConfig;
import java.util.Set;
import org.springframework.ai.chat.model.ChatModel;

/**
 * Ein Anbieter für Modellkonfigurationen (#96, ADR 0069). Jede Implementierung ist eine Bean; der Schlüssel steht in
 * {@link AiModelConfig#getProvider()}. Neue Anbieter brauchen ihr Spring-AI-Modul, eine Implementierung hier und
 * Adressen je Region unter {@code gymprint.ai.regions}.
 */
public interface AiProviderFactory {
    /** z. B. {@code mistral}, {@code replay}. */
    String key();

    /** Braucht einen API-Schlüssel aus dem Geheimnisspeicher. */
    boolean needsApiKey();

    /** Regionen, für die eine Adresse in der Freigabeliste steht. */
    Set<String> regions();

    /** Vorgeschlagenes Modell je Zweck für neue Konfigurationen. */
    String defaultModel(app.gymprint.ai.domain.AiPurpose purpose);

    /**
     * Baut das Modell für die Konfiguration.
     *
     * @param apiKey Schlüssel aus dem Geheimnisspeicher, leer bei {@link #needsApiKey()} {@code false}
     */
    ChatModel create(AiModelConfig config, String apiKey);
}
