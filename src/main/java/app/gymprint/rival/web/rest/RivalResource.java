package app.gymprint.rival.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.rival.service.RivalEventService;
import app.gymprint.rival.service.RivalEventService.FeedEntryDto;
import app.gymprint.rival.service.RivalProfileService;
import app.gymprint.rival.service.RivalProfileService.OverviewDto;
import app.gymprint.rival.service.RivalProfileService.PreviewDto;
import app.gymprint.rival.service.RivalProfileService.RivalProfileDto;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import java.util.List;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

/**
 * Kontrahenten-Modus (#115, docs/02 §3.8a). Einstellungen laufen über {@code /api/sync} (Entität
 * {@code rival-profile}); hier nur, was online gehen muss: Vorschau und Einwilligung (Fassung prüft der Server) und der
 * Widerruf, der auch bei den Kontrahenten löscht. Alles andere des Moduls verlangt eine gültige Einwilligung.
 */
@RestController
@RequestMapping("/api/rivals")
public class RivalResource {

    private final CurrentUserService currentUser;
    private final RivalProfileService rivals;
    private final RivalEventService events;

    public RivalResource(CurrentUserService currentUser, RivalProfileService rivals, RivalEventService events) {
        this.currentUser = currentUser;
        this.rivals = rivals;
        this.events = events;
    }

    /** Fassung des gezeigten Texts und der Schalter aus Schritt 2. */
    public record ConsentRequest(@Min(1) @Max(1000) int version, boolean shareValues) {}

    /** Übersicht; ohne gültige Einwilligung 403 bzw. 409. */
    @GetMapping
    public OverviewDto overview() {
        return rivals.overview(currentUser.ownerId());
    }

    /** Vorschau der Schritte 2 und 3 in der Sprache der Oberfläche ({@code de} oder {@code en}); vor der Einwilligung erlaubt. */
    @GetMapping("/preview")
    public PreviewDto preview(@RequestParam(defaultValue = "de") String language) {
        return rivals.preview(currentUser.ownerId(), language);
    }

    /**
     * Mitteilungen der Kontrahenten an die Person (#118), neueste zuerst, mit fertigem Text in der Sprache der
     * Oberfläche; bis zur Übersicht (#120) die Liste unter {@code /rivals}.
     */
    @GetMapping("/events")
    public List<FeedEntryDto> events(@RequestParam(defaultValue = "de") String language) {
        return events.feed(currentUser.ownerId(), language);
    }

    /** „Zustimmen und einschalten“. */
    @PostMapping("/consent")
    public RivalProfileDto consent(@Valid @RequestBody ConsentRequest request) {
        return rivals.consent(currentUser.ownerId(), request.version(), request.shareValues());
    }

    /** „Widerrufen und löschen“ (E-71); ohne Einwilligung ohne Wirkung. */
    @PostMapping("/consent/revoke")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void revoke() {
        rivals.revoke(currentUser.ownerId());
    }
}
