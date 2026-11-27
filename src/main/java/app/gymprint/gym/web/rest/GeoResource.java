package app.gymprint.gym.web.rest;

import app.gymprint.gym.service.GeoAddress;
import app.gymprint.gym.service.GeocodingService;
import app.gymprint.web.ratelimit.RateLimitKey;
import app.gymprint.web.ratelimit.RateLimited;
import jakarta.validation.Valid;
import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.util.List;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * Geokodierung beim Anlegen eines Gyms (#81, FA-GYM-25, E-23, docs/02 §3.7.11): Adressvorschläge und Rückwärtssuche
 * über den selbst betriebenen Photon-Dienst. Suchtext und Koordinaten stehen im Body, damit sie in keinem
 * Zugriffsprotokoll landen; sie werden weder protokolliert noch gespeichert. Ist Photon nicht erreichbar, antworten
 * beide mit 503 {@code geo-unavailable}, und der Client bleibt bei der Eingabe von Hand.
 */
@RestController
@RequestMapping("/api/geo")
@RateLimited(name = "geo", key = RateLimitKey.USER)
public class GeoResource {

    private final GeocodingService geocoding;

    public GeoResource(GeocodingService geocoding) {
        this.geocoding = geocoding;
    }

    /**
     * Suchtext und, wenn der Standort freigegeben ist, gerundete Koordinaten für die Sortierung nach Nähe (der Server
     * rundet noch einmal).
     */
    public record SuggestRequest(
        @NotNull @Size(max = GeocodingService.MAX_QUERY_LENGTH) String query,
        @DecimalMin("-90") @DecimalMax("90") Double latitude,
        @DecimalMin("-180") @DecimalMax("180") Double longitude
    ) {}

    public record ReverseRequest(
        @NotNull @DecimalMin("-90") @DecimalMax("90") Double latitude,
        @NotNull @DecimalMin("-180") @DecimalMax("180") Double longitude
    ) {}

    /** Höchstens fünf Vorschläge, nur aus Deutschland, Österreich und der Schweiz; unter drei Zeichen keine. */
    public record SuggestionsDto(List<GeoAddress> suggestions) {}

    /** Nächste bekannte Adresse; leer, wenn dort keine ist. */
    public record ReverseDto(GeoAddress address) {}

    @PostMapping("/suggest")
    public SuggestionsDto suggest(@Valid @RequestBody SuggestRequest request) {
        return new SuggestionsDto(geocoding.suggest(request.query(), request.latitude(), request.longitude()));
    }

    @PostMapping("/reverse")
    public ReverseDto reverse(@Valid @RequestBody ReverseRequest request) {
        return new ReverseDto(geocoding.reverse(request.latitude(), request.longitude()).orElse(null));
    }
}
