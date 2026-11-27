package app.gymprint.gym.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.gym.service.GymDetectionMetrics;
import app.gymprint.gym.service.GymDtos.DuplicateCheckDto;
import app.gymprint.gym.service.GymDtos.GymDto;
import app.gymprint.gym.service.GymDtos.GymPageDto;
import app.gymprint.gym.service.GymDtos.MirrorDto;
import app.gymprint.gym.service.GymDtos.NearbyDto;
import app.gymprint.gym.service.GymInput;
import app.gymprint.gym.service.GymMirror;
import app.gymprint.gym.service.GymService;
import app.gymprint.web.ratelimit.RateLimitKey;
import app.gymprint.web.ratelimit.RateLimited;
import jakarta.validation.Valid;
import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

/**
 * Gyms (#80, docs/02 §3.4 „Gyms“ und „Gym-Pflege“, ADR 0053): Suche, Detail, Dublettenprüfung, Anlegen und Umkreis.
 * Festes Gym, Anbieter und Favoriten laufen offline über die Synchronisation ({@code gym-preference}), ebenso das
 * Anlegen ohne Netz ({@code op: community} auf {@code gym}).
 */
@RestController
@RequestMapping("/api/gyms")
public class GymResource {

    private final GymService gyms;
    private final GymMirror mirror;
    private final CurrentUserService currentUser;
    private final GymDetectionMetrics detections;

    public GymResource(GymService gyms, GymMirror mirror, CurrentUserService currentUser, GymDetectionMetrics detections) {
        this.gyms = gyms;
        this.mirror = mirror;
        this.currentUser = currentUser;
        this.detections = detections;
    }

    /** Ausgang einer Gym-Bestimmung auf dem Gerät (#86); nur Art des Ausgangs, kein Standort, kein Gym. */
    public record DetectionRequest(
        @NotNull @Pattern(regexp = "known|other|choice|none|timeout|denied|unavailable") String outcome,
        @NotNull @Pattern(regexp = "local|server|none") String via
    ) {}

    /** Angaben zum Anlegen und für die Dublettenprüfung; Längen prüft der Dienst nach dem Bereinigen erneut. */
    public record GymRequest(
        @Size(max = 300) String name,
        UUID providerId,
        @Size(max = 400) String address,
        @Size(max = 40) String postalCode,
        @Size(max = 200) String city,
        @Size(max = 10) String country,
        @DecimalMin("-90") @DecimalMax("90") Double latitude,
        @DecimalMin("-180") @DecimalMax("180") Double longitude,
        @Size(max = 64) String timeZone,
        Boolean createDespiteDuplicates
    ) {
        GymInput input() {
            return new GymInput(name, providerId, address, postalCode, city, country, latitude, longitude, timeZone, Boolean.TRUE.equals(createDespiteDuplicates));
        }
    }

    /**
     * Standort für die Umkreisabfrage, im Body statt in der URL (FR-21). Wird nur für diese Abfrage verwendet, nicht
     * gespeichert und nicht protokolliert; das Anfrageprotokoll schreibt nie Inhalte.
     *
     * @param accuracyMeters Ortungsgenauigkeit; vergrößert den Umkreis
     * @param radiusMeters gewünschter Umkreis (Standard 1000 m)
     */
    public record NearbyRequest(
        @NotNull @DecimalMin("-90") @DecimalMax("90") Double latitude,
        @NotNull @DecimalMin("-180") @DecimalMax("180") Double longitude,
        @DecimalMin("0") @DecimalMax("10000") Double accuracyMeters,
        @Min(1) @Max(5000) Integer radiusMeters,
        @Min(1) @Max(100) Integer limit
    ) {}

    /**
     * Suche über Name, Anbieter und Ort ({@code q}), gefiltert nach Anbieter und Ort; gesperrte Gyms mit
     * {@code status: blocked}, zusammengeführte nicht (ihr Ziel steht schon drin), Homegyms anderer nie.
     */
    @GetMapping
    @RateLimited(name = "gym-search", key = RateLimitKey.USER)
    public GymPageDto search(
        @RequestParam(required = false) @Size(max = 100) String q,
        @RequestParam(required = false) UUID providerId,
        @RequestParam(required = false) @Size(max = 120) String city,
        @RequestParam(defaultValue = "0") @Min(0) @Max(10_000) int page,
        @RequestParam(defaultValue = "" + GymService.DEFAULT_PAGE_SIZE) @Min(1) @Max(GymService.MAX_PAGE_SIZE) int size
    ) {
        return gyms.search(currentUser.ownerId(), q, providerId, city, page, size);
    }

    /**
     * Stand aller gespiegelten Gyms (festes Gym, Standorte des Anbieters, Favoriten, zuletzt genutzte; ADR 0053). Das
     * Gerät lädt ihn einmal nach, wenn sich der Umfang geändert hat (#82); spätere Änderungen kommen über
     * {@code scopeSince}.
     */
    @GetMapping("/mirror")
    @RateLimited(name = "gym-search", key = RateLimitKey.USER)
    public MirrorDto mirror() {
        java.util.UUID viewer = currentUser.ownerId();
        return new MirrorDto(gyms.readableAll(viewer, mirror.gymIds(viewer)));
    }

    /** Ein Gym; für ein zusammengeführtes kommt das Ziel (andere {@code id}). */
    @GetMapping("/{id}")
    public GymDto get(@PathVariable UUID id) {
        return gyms.get(currentUser.ownerId(), id);
    }

    /** Mögliche Dubletten vor dem Anlegen (FA-GYM-02), jeweils mit Begründung. */
    @PostMapping("/duplicate-check")
    @RateLimited(name = "gym-search", key = RateLimitKey.USER)
    public DuplicateCheckDto duplicateCheck(@Valid @RequestBody GymRequest request) {
        return new DuplicateCheckDto(gyms.duplicateCheck(currentUser.ownerId(), request.input()));
    }

    /**
     * Legt ein öffentliches Gym an (FA-GYM-01). Mögliche Dubletten ohne {@code createDespiteDuplicates} ergeben 409
     * mit {@code candidates}; Ausschluss von der Gym-Pflege 403, Tageslimit 429 mit {@code Retry-After}.
     */
    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public GymDto create(@Valid @RequestBody GymRequest request) {
        return gyms.create(currentUser.ownerId(), request.input());
    }

    /** Gyms im Umkreis, nächstes zuerst (E-22: nur, wenn der Abgleich mit den gespiegelten Gyms nichts findet). */
    @PostMapping("/nearby")
    @RateLimited(name = "gym-nearby", key = RateLimitKey.USER)
    public NearbyDto nearby(@Valid @RequestBody NearbyRequest request) {
        return new NearbyDto(
            gyms.nearby(currentUser.ownerId(), request.latitude(), request.longitude(), request.accuracyMeters(), request.radiusMeters(), request.limit())
        );
    }

    /** Zählt den Ausgang einer Gym-Bestimmung ohne Personenbezug (FR-21: an den Server gehen nur anonyme Zähler). */
    @PostMapping("/detections")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    @RateLimited(name = "gym-detection", key = RateLimitKey.USER)
    public void detection(@Valid @RequestBody DetectionRequest request) {
        detections.record(
            GymDetectionMetrics.Outcome.valueOf(request.outcome().toUpperCase(java.util.Locale.ROOT)),
            GymDetectionMetrics.Via.valueOf(request.via().toUpperCase(java.util.Locale.ROOT))
        );
    }
}
