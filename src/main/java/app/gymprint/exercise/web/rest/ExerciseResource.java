package app.gymprint.exercise.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.exercise.service.ExerciseDto;
import app.gymprint.exercise.service.ExerciseLibraryService;
import app.gymprint.exercise.service.ExerciseLibraryService.ExercisePageDto;
import app.gymprint.exercise.service.ExerciseLibraryService.ExerciseSourceDto;
import app.gymprint.exercise.service.ExerciseLibraryService.LibraryVersionDto;
import app.gymprint.exercise.service.ExerciseLibraryService.SearchQuery;
import app.gymprint.exercise.service.ExerciseLibraryService.Snapshot;
import app.gymprint.exercise.service.ExerciseService;
import app.gymprint.exercise.service.ExerciseSummaryDto;
import app.gymprint.web.ratelimit.RateLimitKey;
import app.gymprint.web.ratelimit.RateLimited;
import app.gymprint.web.rest.errors.NotFoundException;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import java.util.List;
import java.util.Locale;
import java.util.UUID;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/**
 * Gemeinsame Übungsbibliothek (#54, ADR 0029) und Vorschläge eigener Übungen (#56, ADR 0031). Eigene Übungen legt der
 * Client über {@code /api/sync} an (Entität {@code exercise}); hier gibt es nur, was Verbindung braucht. Die Pflege
 * folgt mit #57.
 * Normierte Werte in Filtern und Antworten sind die technischen Werte aus docs/01 §5 ({@code chest}, {@code reps_weight}).
 */
@RestController
@RequestMapping("/api/exercises")
public class ExerciseResource {

    private final ExerciseLibraryService library;
    private final ExerciseService exercises;
    private final CurrentUserService currentUser;

    public ExerciseResource(ExerciseLibraryService library, ExerciseService exercises, CurrentUserService currentUser) {
        this.library = library;
        this.exercises = exercises;
        this.currentUser = currentUser;
    }

    /** {@code ignoreSimilar}: Die Person hat die ähnlichen Übungen gesehen und schlägt trotzdem vor. */
    public record ProposalRequest(Boolean ignoreSimilar) {}

    /**
     * Suche nach Freitext (Namen beider Sprachen und Aliasnamen, ohne Rücksicht auf Umlaute und Akzente) und Filtern.
     * Mehrere Werte eines Filters sind oder-verknüpft (z. B. alle feinen Muskelgruppen einer groben Gruppe), Filter
     * untereinander und-verknüpft. Mit Freitext sortiert nach Treffergüte, sonst nach Name in {@code lang}. Eigene,
     * nicht vorgeschlagene Übungen findet nur ihr Eigentümer.
     */
    @GetMapping
    public ExercisePageDto search(
        @RequestParam(required = false) @Size(max = 100) String q,
        @RequestParam(name = "muscle", required = false) @Size(max = 30) List<String> muscleGroups,
        @RequestParam(required = false) @Size(max = 30) List<String> equipment,
        @RequestParam(name = "difficulty", required = false) @Size(max = 10) List<String> difficulties,
        @RequestParam(name = "category", required = false) @Size(max = 20) List<String> categories,
        @RequestParam(name = "trackingType", required = false) @Size(max = 10) List<String> trackingTypes,
        @RequestParam(defaultValue = "de") @Pattern(regexp = "de|en") String lang,
        @RequestParam(defaultValue = "0") @Min(0) @Max(10_000) int page,
        @RequestParam(defaultValue = "" + ExerciseLibraryService.DEFAULT_PAGE_SIZE) @Min(1) @Max(ExerciseLibraryService.MAX_PAGE_SIZE) int size
    ) {
        return library.search(new SearchQuery(q, muscleGroups, equipment, difficulties, categories, trackingTypes, lang, page, size, currentUser.ownerId()));
    }

    /** Version der Bibliothek; der Client spiegelt nur neu, wenn sie sich geändert hat (docs/02 §3.10). */
    @GetMapping("/library-version")
    public ResponseEntity<LibraryVersionDto> version() {
        return ResponseEntity.ok().cacheControl(CacheControl.noStore()).body(library.version());
    }

    /**
     * Gesamtabzug für die Spiegelung im Client (#55) mit {@code ETag} = Version; {@code If-None-Match} mit der
     * aktuellen Version ergibt 304. Komprimiert, wenn der Client gzip annimmt: Der Abzug enthält nur Übungen für alle,
     * keine Geheimnisse und nichts aus der Anfrage, also kein Angriffsziel für BREACH (anders als übrige API-Antworten).
     */
    @RateLimited(name = "exercise-library", key = RateLimitKey.USER)
    @GetMapping("/library")
    public ResponseEntity<byte[]> library(
        @RequestHeader(name = HttpHeaders.IF_NONE_MATCH, required = false) String ifNoneMatch,
        @RequestHeader(name = HttpHeaders.ACCEPT_ENCODING, required = false) String acceptEncoding
    ) {
        String current = library.version().version();
        String etag = "\"" + current + "\"";
        if (ifNoneMatch != null && List.of(ifNoneMatch.split("\\s*,\\s*")).contains(etag)) {
            return ResponseEntity.status(HttpStatus.NOT_MODIFIED).eTag(etag).cacheControl(CacheControl.noCache()).build();
        }
        Snapshot snapshot = library.snapshot();
        boolean gzip = acceptsGzip(acceptEncoding);
        ResponseEntity.BodyBuilder response = ResponseEntity.ok()
            .contentType(MediaType.APPLICATION_JSON)
            .eTag("\"" + snapshot.version() + "\"")
            .cacheControl(CacheControl.noCache())
            .varyBy(HttpHeaders.ACCEPT_ENCODING);
        if (gzip) {
            return response.header(HttpHeaders.CONTENT_ENCODING, "gzip").body(snapshot.gzip());
        }
        return response.body(snapshot.json());
    }

    /**
     * Nimmt der Client gzip an? {@code gzip} oder {@code *} mit einem Gewicht über 0 (RFC 9110 §12.5.3);
     * {@code gzip;q=0} schließt gzip ausdrücklich aus.
     */
    static boolean acceptsGzip(String acceptEncoding) {
        if (acceptEncoding == null) {
            return false;
        }
        Boolean wildcard = null;
        for (String part : acceptEncoding.split(",")) {
            String[] fields = part.split(";");
            String coding = fields[0].strip().toLowerCase(Locale.ROOT);
            boolean accepted = true;
            for (int i = 1; i < fields.length; i++) {
                String parameter = fields[i].strip().toLowerCase(Locale.ROOT);
                if (parameter.startsWith("q=")) {
                    try {
                        accepted = Double.parseDouble(parameter.substring(2).strip()) > 0;
                    } catch (NumberFormatException e) {
                        accepted = false;
                    }
                }
            }
            if (coding.equals("gzip") || coding.equals("x-gzip")) {
                return accepted;
            }
            if (coding.equals("*")) {
                wildcard = accepted;
            }
        }
        return Boolean.TRUE.equals(wildcard);
    }

    /** Quellen und Lizenzen der Übungen für „Über Gymprint“ (E-55). */
    @GetMapping("/sources")
    public List<ExerciseSourceDto> sources() {
        return library.sources();
    }

    /** Übung für alle oder eigene Übung; eine fremde eigene Übung ergibt 404. */
    @GetMapping("/{id}")
    public ExerciseDto get(@PathVariable UUID id) {
        return library.find(id, currentUser.ownerId()).orElseThrow(NotFoundException::new);
    }

    /** Ähnliche Übungen für alle zu einer eigenen Übung, für „Meinst du …?“ vor dem Vorschlag (FA-EXER-14). */
    @GetMapping("/{id}/similar")
    public List<ExerciseSummaryDto> similar(@PathVariable UUID id) {
        return exercises.similar(currentUser.ownerId(), id);
    }

    /**
     * Eigene Übung für alle vorschlagen (FA-EXER-10, E-52): danach sofort für alle auffindbar, ungeprüft und für die
     * Person nicht mehr änderbar. 409 {@code error.exercise.similarExists}, solange es ähnliche gibt und
     * {@code ignoreSimilar} fehlt.
     */
    @RateLimited(name = "exercise-proposal", key = RateLimitKey.USER)
    @PostMapping("/{id}/proposal")
    public ExerciseDto propose(@PathVariable UUID id, @RequestBody(required = false) ProposalRequest request) {
        return exercises.propose(currentUser.ownerId(), id, request != null && Boolean.TRUE.equals(request.ignoreSimilar()));
    }
}
