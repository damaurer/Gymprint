package app.gymprint.rival.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.rival.service.RivalEventService;
import app.gymprint.rival.service.RivalEventService.FeedEntryDto;
import app.gymprint.rival.service.RivalProfileService;
import app.gymprint.rival.service.RivalReactionService;
import app.gymprint.rival.service.RivalReactionService.OptionsDto;
import app.gymprint.rival.service.RivalReactionService.ReactionDto;
import app.gymprint.rival.service.RivalProfileService.OverviewDto;
import app.gymprint.rival.service.RivalProfileService.PreviewDto;
import app.gymprint.rival.service.RivalProfileService.RivalProfileDto;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import java.util.List;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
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
    private final RivalReactionService reactions;

    public RivalResource(CurrentUserService currentUser, RivalProfileService rivals, RivalEventService events, RivalReactionService reactions) {
        this.reactions = reactions;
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

    /**
     * Reaktionen zur Auswahl (#119): fertige Texte in Sprache und Form der Person, die die Reaktion erhält; die Mitteilung
     * in der Sprache der Oberfläche. Nur für Mitteilungen im eigenen Verlauf eines verbundenen Kontrahenten, sonst 404.
     */
    @GetMapping("/events/{id}/reaction-options")
    public OptionsDto reactionOptions(@PathVariable UUID id, @RequestParam(defaultValue = "de") String language) {
        return reactions.options(currentUser.ownerId(), id, language);
    }

    /** Vorlage der Reaktion. */
    public record ReactionRequest(@NotNull UUID templateId) {}

    /** Reaktion setzen oder ändern (höchstens 30 je Stunde, sonst 429). */
    @PutMapping("/events/{id}/reaction")
    public ReactionDto react(@PathVariable UUID id, @Valid @RequestBody ReactionRequest request) {
        return reactions.react(currentUser.ownerId(), id, request.templateId());
    }

    /** Reaktion zurücknehmen; ohne Reaktion ohne Wirkung. */
    @DeleteMapping("/events/{id}/reaction")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void withdraw(@PathVariable UUID id) {
        reactions.withdraw(currentUser.ownerId(), id);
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
