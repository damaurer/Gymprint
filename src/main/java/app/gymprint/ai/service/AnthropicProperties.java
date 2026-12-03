package app.gymprint.ai.service;

import java.util.List;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.bind.DefaultValue;

/**
 * Anbieter Claude (#252, ADR 0108). Modell, Region und Schlüssel stehen in der Modellkonfiguration; hier nur, was für
 * alle Konfigurationen des Anbieters gilt.
 *
 * @param chatEffort Denktiefe ({@code output_config.effort}) für Trainer, Pläne und Erstgespräch: {@code low},
 *     {@code medium}, {@code high}, {@code xhigh} oder {@code max}
 * @param voiceEffort Denktiefe für die schnellen Zwecke: Sprachbefehle (E-31) und Geräteerkennung (#253)
 * @param voiceThinkingOffModels Modelle, bei denen Sprachbefehle und Geräteerkennung ohne Denken laufen (nur Modelle, die
 *     {@code thinking: disabled} annehmen, etwa Haiku 5.5; Opus 5.5 und Sonnet 5.5 lehnen es ab)
 * @param maxTokens Obergrenze der Antwort, wenn der Aufruf keine eigene setzt
 * @param minMaxTokens mit Denken mindestens so viel: das Denken zählt zur Ausgabe, kleinere Grenzen der Aufrufe (etwa
 *     160 Tokens für Sprachbefehle) schnitten die Antwort sonst ab
 * @param promptCaching Systemprompt und Werkzeugliste zwischenspeichern lassen (Prompt-Caching)
 */
@ConfigurationProperties(prefix = "gymprint.ai.anthropic")
public record AnthropicProperties(
    @DefaultValue("medium") String chatEffort,
    @DefaultValue("low") String voiceEffort,
    @DefaultValue("claude-haiku-5-5") List<String> voiceThinkingOffModels,
    @DefaultValue("16000") int maxTokens,
    @DefaultValue("8000") int minMaxTokens,
    @DefaultValue("true") boolean promptCaching
) {
    public AnthropicProperties {
        voiceThinkingOffModels = voiceThinkingOffModels == null ? List.of() : List.copyOf(voiceThinkingOffModels);
    }
}
