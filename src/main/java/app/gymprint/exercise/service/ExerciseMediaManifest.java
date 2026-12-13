package app.gymprint.exercise.service;

import app.gymprint.config.ExerciseMediaProperties;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.core.io.Resource;
import org.springframework.core.io.ResourceLoader;
import org.springframework.stereotype.Service;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.node.ObjectNode;

/**
 * Manifest der Animationen (ADR 0118, Format {@code docs/formate/uebungsmedien.schema.json}): die App bringt Musterclips
 * je Bewegungsmuster, Gerätevarianten und Kernübungen mit ({@code static/exercise-media/manifest.json}); Clips je Übung
 * liegen auf dem Volume ({@code gymprint.exercise-media.location}) mit eigenem Manifest und ergänzen oder ersetzen
 * Einträge unter {@code clips}. Muster und Geräteklassen kommen immer aus der App. Das Ergebnis bleibt im Speicher,
 * bis sich das Manifest auf dem Volume ändert.
 */
@Service
public class ExerciseMediaManifest {

    static final String BUILT_IN = "classpath:/static/exercise-media/manifest.json";
    private static final Logger LOG = LoggerFactory.getLogger(ExerciseMediaManifest.class);

    /** Zusammengeführtes Manifest als JSON und sein ETag (Prüfsumme). */
    public record Manifest(String json, String etag) {}

    private final ExerciseMediaProperties properties;
    private final ResourceLoader resources;
    private final JsonMapper json;
    private volatile Cached cached;

    private record Cached(long volumeModified, Manifest manifest) {}

    public ExerciseMediaManifest(ExerciseMediaProperties properties, ResourceLoader resources, JsonMapper json) {
        this.properties = properties;
        this.resources = resources;
        this.json = json;
    }

    public Manifest current() {
        Resource volume = volumeManifest();
        long modified = lastModified(volume);
        Cached current = cached;
        if (current != null && current.volumeModified() == modified) {
            return current.manifest();
        }
        Manifest manifest = merge(read(resources.getResource(BUILT_IN)), volume == null ? null : read(volume));
        cached = new Cached(modified, manifest);
        return manifest;
    }

    Manifest merge(JsonNode builtIn, JsonNode volume) {
        ObjectNode result = json.createObjectNode();
        result.put("version", 2);
        ObjectNode clips = result.putObject("clips");
        if (builtIn != null && builtIn.path("clips").isObject()) {
            clips.setAll((ObjectNode) builtIn.get("clips"));
        }
        if (volume != null && volume.path("clips").isObject()) {
            clips.setAll((ObjectNode) volume.get("clips"));
        }
        result.set("patterns", builtIn != null && builtIn.path("patterns").isObject()
                ? builtIn.get("patterns") : json.createObjectNode());
        result.set("equipmentClasses", builtIn != null && builtIn.path("equipmentClasses").isObject()
                ? builtIn.get("equipmentClasses") : json.createObjectNode());
        String text = json.writeValueAsString(result);
        return new Manifest(text, sha256(text));
    }

    private Resource volumeManifest() {
        String folder = properties.folder();
        return folder == null ? null : resources.getResource(folder + "manifest.json");
    }

    private static long lastModified(Resource resource) {
        if (resource == null || !resource.exists()) {
            return -1;
        }
        try {
            return resource.lastModified();
        } catch (IOException e) {
            return 0;
        }
    }

    private JsonNode read(Resource resource) {
        if (!resource.exists()) {
            return null;
        }
        try (InputStream in = resource.getInputStream()) {
            JsonNode node = json.readTree(in);
            return node != null && node.isObject() && node.path("version").asInt() == 2 ? node : null;
        } catch (IOException | RuntimeException e) {
            LOG.warn("Manifest der Animationen nicht lesbar: {}", e.getClass().getSimpleName());
            return null;
        }
    }

    private static String sha256(String text) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256").digest(text.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest, 0, 12);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }
}
