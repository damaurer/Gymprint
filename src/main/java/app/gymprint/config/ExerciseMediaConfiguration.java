package app.gymprint.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.ResourceHandlerRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

/**
 * Liefert die Animationen der Übungen unter {@code /exercise-media/} aus (ADR 0118): zuerst vom Volume aus
 * {@code gymprint.exercise-media.location} (Clips je Übung), sonst aus der App (Musterclips und Kernübungen). Das
 * zusammengeführte Manifest liefert {@code ExerciseMediaResource}. Ohne Volume bleibt es bei den statischen Dateien der
 * App. Der Ressourcen-Handler beantwortet {@code Range}-Anfragen (Safari lädt Videos nur so).
 */
@Configuration(proxyBeanMethods = false)
public class ExerciseMediaConfiguration implements WebMvcConfigurer {

    static final String PATH = "/exercise-media/**";
    static final String BUILT_IN = "classpath:/static/exercise-media/";

    private final ExerciseMediaProperties properties;

    public ExerciseMediaConfiguration(ExerciseMediaProperties properties) {
        this.properties = properties;
    }

    @Override
    public void addResourceHandlers(ResourceHandlerRegistry registry) {
        String folder = properties.folder();
        if (folder == null) {
            return;
        }
        registry.addResourceHandler(PATH).addResourceLocations(folder, BUILT_IN);
    }
}
