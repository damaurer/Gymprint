package app.gymprint.exercise.service;

import static org.assertj.core.api.Assertions.assertThat;

import app.gymprint.config.ExerciseMediaProperties;
import app.gymprint.exercise.service.ExerciseMediaManifest.Manifest;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.FileTime;
import java.time.Instant;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.core.io.DefaultResourceLoader;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Manifest der Animationen: Musterclips der App plus Clips je Übung vom Volume (ADR 0118). */
class ExerciseMediaManifestTest {

    private static final String CLIP = """
            {"webm": "%1$s-00000000.webm", "video": "%1$s-11111111.mp4", "poster": "%1$s-22222222.webp",
             "bytes": 1, "durationMs": 2000, "size": 480}""";

    private final JsonMapper json = JsonMapper.builder().build();

    @TempDir
    Path volume;

    @Test
    void withoutVolumeTheBuiltInManifestStaysAsItIs() {
        Manifest manifest = manifests(null).current();
        JsonNode node = json.readTree(manifest.json());
        assertThat(node.path("version").asInt()).isEqualTo(2);
        assertThat(node.path("clips").isObject()).isTrue();
        assertThat(manifest.etag()).hasSize(24);
    }

    @Test
    void volumeClipsExtendAndReplaceBuiltInClipsButNotThePatterns() throws IOException {
        JsonNode builtIn = json.readTree("""
                {"version": 2, "clips": {"ex-squat": %s, "pattern-mobility": %s},
                 "patterns": {"mobility": {"default": "pattern-mobility"}}, "equipmentClasses": {"ez_bar": "barbell"}}"""
                .formatted(CLIP.formatted("ex-squat"), CLIP.formatted("pattern-mobility")));
        JsonNode fromVolume = json.readTree("""
                {"version": 2, "clips": {"ex-squat": %s, "ex-goblet-squat": %s}, "patterns": {"squat": {}}}"""
                .formatted(CLIP.formatted("ex-squat").replace("11111111", "33333333"), CLIP.formatted("ex-goblet-squat")));

        JsonNode merged = json.readTree(manifests(null).merge(builtIn, fromVolume).json());

        assertThat(merged.path("clips").propertyNames()).containsExactlyInAnyOrder(
                "ex-squat", "pattern-mobility", "ex-goblet-squat");
        assertThat(merged.path("clips").path("ex-squat").path("video").asString()).isEqualTo("ex-squat-33333333.mp4");
        assertThat(merged.path("patterns").propertyNames()).containsExactly("mobility");
        assertThat(merged.path("equipmentClasses").path("ez_bar").asString()).isEqualTo("barbell");
    }

    @Test
    void readsTheVolumeAgainWhenItsManifestChanges() throws IOException {
        Path file = volume.resolve("manifest.json");
        Files.writeString(file, """
                {"version": 2, "clips": {"ex-goblet-squat": %s}}""".formatted(CLIP.formatted("ex-goblet-squat")));
        ExerciseMediaManifest manifests = manifests(volume.toUri().toString());
        Manifest first = manifests.current();
        assertThat(first.json()).contains("ex-goblet-squat");
        assertThat(manifests.current()).isSameAs(first);

        Files.writeString(file, """
                {"version": 2, "clips": {"ex-front-squat": %s}}""".formatted(CLIP.formatted("ex-front-squat")));
        Files.setLastModifiedTime(file, FileTime.from(Instant.now().plusSeconds(5)));
        Manifest second = manifests.current();
        assertThat(second.json()).contains("ex-front-squat").doesNotContain("ex-goblet-squat");
        assertThat(second.etag()).isNotEqualTo(first.etag());
    }

    @Test
    void ignoresAnUnreadableOrOldManifestOnTheVolume() throws IOException {
        Files.writeString(volume.resolve("manifest.json"), "{\"version\": 1, \"exercises\": {\"ex-x\": {}}}");
        assertThat(manifests(volume.toUri().toString()).current().json()).doesNotContain("ex-x");
        Files.writeString(volume.resolve("manifest.json"), "<html>");
        Files.setLastModifiedTime(volume.resolve("manifest.json"), FileTime.from(Instant.now().plusSeconds(5)));
        assertThat(json.readTree(manifests(volume.toUri().toString()).current().json()).path("version").asInt())
                .isEqualTo(2);
    }

    private ExerciseMediaManifest manifests(String location) {
        return new ExerciseMediaManifest(new ExerciseMediaProperties(location, null), new DefaultResourceLoader(), json);
    }
}
