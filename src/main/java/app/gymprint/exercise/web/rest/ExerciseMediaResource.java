package app.gymprint.exercise.web.rest;

import app.gymprint.exercise.service.ExerciseMediaManifest;
import app.gymprint.exercise.service.ExerciseMediaManifest.Manifest;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;

/**
 * Manifest der Animationen (ADR 0118): Musterclips aus der App plus Clips je Übung vom Volume. Öffentlich wie die
 * übrigen statischen Dateien; der Client fragt bei jedem Start nach (ETag), der Service Worker hält es offline bereit.
 */
@RestController
public class ExerciseMediaResource {

    private final ExerciseMediaManifest manifests;

    public ExerciseMediaResource(ExerciseMediaManifest manifests) {
        this.manifests = manifests;
    }

    @GetMapping(path = "/exercise-media/manifest.json", produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<String> manifest(
            @RequestHeader(name = HttpHeaders.IF_NONE_MATCH, required = false) String ifNoneMatch) {
        Manifest manifest = manifests.current();
        String etag = "\"" + manifest.etag() + "\"";
        if (etag.equals(ifNoneMatch)) {
            return ResponseEntity.status(HttpStatus.NOT_MODIFIED).eTag(etag).build();
        }
        return ResponseEntity.ok().eTag(etag).cacheControl(CacheControl.noCache()).body(manifest.json());
    }
}
