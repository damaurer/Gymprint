package app.gymprint.ai.service;

import java.time.Duration;
import java.util.List;
import java.util.Map;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.bind.DefaultValue;

/**
 * KI-Plattform (#96, docs/03 B4 „KI“, ADR 0069).
 *
 * @param allowedProviders Anbieter, die Konfigurationen verwenden dürfen; seit der Anonymisierung (#97) {@code replay}
 *     {@code anthropic} (#252) und {@code mistral}. Eine Umgebung kann echte Anbieter sperren, indem sie nur {@code replay} setzt.
 * @param regions Adressen je Anbieter und Region (Freigabeliste der ausgehenden Verbindungen): Konfigurationen wählen
 *     nur eine Region, nie eine Adresse
 * @param connectTimeout Zeitlimit für den Verbindungsaufbau
 * @param readTimeout Zeitlimit für eine Antwort des Anbieters
 * @param maxRetries Wiederholungen bei 429, 5xx und Netzfehlern
 * @param initialRetryDelay erster Abstand, verdoppelt sich je Wiederholung
 * @param maxRetryDelay längster Abstand
 * @param failureThreshold Fehlschläge in Folge, nach denen der Ausfallschutz je Zweck öffnet
 * @param openDuration so lange lehnt der offene Ausfallschutz sofort ab, dann eine Probeanfrage
 * @param replayFixtures Aufzeichnungen für {@code ReplayChatModel} (Ressourcenmuster)
 * @param recordDir nur lokal: schreibt jede Antwort eines echten Anbieters als Aufzeichnung in diesen Ordner (leer =
 *     aus)
 */
@ConfigurationProperties(prefix = "gymprint.ai")
public record AiProperties(
    @DefaultValue({ "replay", "anthropic", "mistral" }) List<String> allowedProviders,
    Map<String, Map<String, String>> regions,
    @DefaultValue("5s") Duration connectTimeout,
    @DefaultValue("60s") Duration readTimeout,
    @DefaultValue("3") int maxRetries,
    @DefaultValue("1s") Duration initialRetryDelay,
    @DefaultValue("10s") Duration maxRetryDelay,
    @DefaultValue("5") int failureThreshold,
    @DefaultValue("30s") Duration openDuration,
    @DefaultValue("classpath*:ai/replay/*.json") String replayFixtures,
    String recordDir
) {
    public AiProperties {
        allowedProviders = allowedProviders == null ? List.of() : List.copyOf(allowedProviders);
        regions = regions == null ? Map.of() : Map.copyOf(regions);
    }

    /** Adresse des Anbieters in der Region oder {@code null}, wenn die Freigabeliste sie nicht kennt. */
    public String baseUrl(String provider, String region) {
        Map<String, String> byRegion = regions.get(provider);
        return byRegion == null ? null : byRegion.get(region);
    }
}
