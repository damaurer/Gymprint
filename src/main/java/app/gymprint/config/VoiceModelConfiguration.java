package app.gymprint.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.util.StringUtils;
import org.springframework.web.servlet.config.annotation.ResourceHandlerRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

/**
 * Liefert das Sprachmodell als statische Dateien unter {@code /voice/models/} aus (#73, ADR 0046): nur vom eigenen
 * Server, kein fremdes CDN (docs/03 B4). Der Ressourcen-Handler beantwortet {@code Range}-Anfragen, damit die App einen
 * abgebrochenen Download fortsetzen kann. Die Laufzeit unter {@code /voice/runtime/} kommt mit dem Frontend-Build aus
 * dem Klassenpfad. Ohne {@code gymprint.voice.model-location} antwortet der Pfad mit 404.
 */
@Configuration(proxyBeanMethods = false)
public class VoiceModelConfiguration implements WebMvcConfigurer {

    static final String PATH = "/voice/models/**";

    private final VoiceModelProperties properties;

    public VoiceModelConfiguration(VoiceModelProperties properties) {
        this.properties = properties;
    }

    @Override
    public void addResourceHandlers(ResourceHandlerRegistry registry) {
        String location = properties.modelLocation();
        if (!StringUtils.hasText(location)) {
            return;
        }
        registry.addResourceHandler(PATH).addResourceLocations(location.endsWith("/") ? location : location + "/");
    }
}
