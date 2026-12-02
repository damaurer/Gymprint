package app.gymprint.vitals.web.rest;

import app.gymprint.vitals.service.WebVitalsService;
import app.gymprint.web.ratelimit.RateLimitKey;
import app.gymprint.web.ratelimit.RateLimited;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

/**
 * Web Vitals eines Seitenaufrufs (#126, ADR 0099). Auch vor der Anmeldung (Willkommensseite); die Anfrage wird keiner
 * Person zugeordnet, der Server liest weder Sitzung noch Profil. Begrenzung je Client-Adresse.
 */
@RestController
@RequestMapping("/api/public/vitals")
public class WebVitalsResource {

    private final WebVitalsService vitals;

    public WebVitalsResource(WebVitalsService vitals) {
        this.vitals = vitals;
    }

    /**
     * @param route Routen-Vorlage, z. B. {@code /gyms/:id} (nie die tatsächliche Adresse)
     * @param device {@code phone}, {@code tablet} oder {@code desktop}
     * @param lcp Largest Contentful Paint in Millisekunden (nur beim ersten Aufruf der App)
     * @param inp längste Interaktion in Millisekunden (Näherung für INP)
     * @param cls Cumulative Layout Shift
     */
    public record VitalsRequest(@NotBlank @Size(max = 200) String route, @Size(max = 16) String device, Double lcp, Double inp, Double cls) {}

    @PostMapping
    @RateLimited(name = "web-vitals", key = RateLimitKey.IP)
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void report(@Valid @RequestBody VitalsRequest request) {
        vitals.record(request.route(), request.device(), request.lcp(), request.inp(), request.cls());
    }
}
