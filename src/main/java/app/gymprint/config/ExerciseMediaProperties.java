package app.gymprint.config;

import org.springframework.boot.context.properties.ConfigurationProperties;

/**
 * Animationen der Übungen auf einem Volume (ADR 0118).
 *
 * @param location Ordner mit {@code manifest.json} und Clips je Übung, z. B. {@code file:/srv/exercise-media/}; leer =
 *     nur die Clips, die mit der App kommen (Musterclips je Bewegungsmuster und Kernübungen)
 * @param queueLocation Ordner im Dateisystem, in den der Server die Aufträge für den Render-Dienst schreibt
 *     ({@code requests.json}), z. B. {@code /srv/exercise-media-queue}; leer = kein Render-Dienst
 */
@ConfigurationProperties(prefix = "gymprint.exercise-media")
public record ExerciseMediaProperties(String location, String queueLocation) {

    /** Ordner mit abschließendem Schrägstrich oder {@code null}, wenn keiner eingestellt ist. */
    public String folder() {
        if (location == null || location.isBlank()) {
            return null;
        }
        return location.endsWith("/") ? location : location + "/";
    }
}
