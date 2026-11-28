package app.gymprint.rival.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.rival.service.RivalContactService;
import app.gymprint.rival.service.RivalContactService.BlockedDto;
import app.gymprint.rival.service.RivalContactService.ContactsDto;
import app.gymprint.rival.service.RivalContactService.DetailDto;
import app.gymprint.rival.service.RivalContactService.HistoryDto;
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
import jakarta.validation.constraints.Size;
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
    private final RivalContactService contacts;
    private final RivalReactionService reactions;

    public RivalResource(CurrentUserService currentUser, RivalProfileService rivals, RivalContactService contacts, RivalReactionService reactions) {
        this.reactions = reactions;
        this.currentUser = currentUser;
        this.rivals = rivals;
        this.contacts = contacts;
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
     * Kontrahenten mit Zustand, sortiert nach letzter Aktivität, und die Zeitpunkte der jüngsten eingegangenen
     * Mitteilungen und Reaktionen für „ungelesen“ (#120).
     */
    @GetMapping("/contacts")
    public ContactsDto contacts() {
        return contacts.contacts(currentUser.ownerId());
    }

    /** Ein Kontrahent mit Wochenvergleich; ohne Verbindung 404. */
    @GetMapping("/contacts/{id}")
    public DetailDto contact(@PathVariable UUID id) {
        return contacts.detail(currentUser.ownerId(), id);
    }

    /**
     * Verlauf der letzten 90 Tage (#120), neueste zuerst, mit fertigem Text in der Sprache der Oberfläche; mit
     * {@code rival} nur mit dieser Person. Blättern über {@code before} (Cursor aus {@code next}).
     */
    @GetMapping("/history")
    public HistoryDto history(
        @RequestParam(defaultValue = "de") String language,
        @RequestParam(required = false) UUID rival,
        @RequestParam(required = false) @Size(max = 100) String before,
        @RequestParam(defaultValue = "50") int limit
    ) {
        return contacts.history(currentUser.ownerId(), language, rival, before, limit);
    }

    /** Verbindung beenden (FA-RIVAL-18); die andere Seite erfährt nichts. */
    @DeleteMapping("/contacts/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void end(@PathVariable UUID id) {
        contacts.end(currentUser.ownerId(), id);
    }

    /** Blockieren: beendet die Verbindung, erneutes Verbinden ist nicht möglich. */
    @PostMapping("/contacts/{id}/block")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void block(@PathVariable UUID id) {
        contacts.block(currentUser.ownerId(), id);
    }

    /** Anlass, optionale Beschreibung und ob die Verbindung danach endet (Artboard {@code KontrahentMelden}). */
    public record ReportRequest(@NotNull @Size(max = 32) String reason, @Size(max = 500) String note, Boolean end) {}

    /** Melden (FA-RIVAL-22): geht an die Administration, die gemeldete Person erfährt nicht, wer gemeldet hat. */
    @PostMapping("/contacts/{id}/report")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void report(@PathVariable UUID id, @Valid @RequestBody ReportRequest request) {
        contacts.report(currentUser.ownerId(), id, request.reason(), request.note(), Boolean.TRUE.equals(request.end()));
    }

    /** Von der Person blockierte (Einstellungen → Blockierte Personen). */
    @GetMapping("/blocked")
    public List<BlockedDto> blocked() {
        return contacts.blocked(currentUser.ownerId());
    }

    /** Sperre aufheben; nur eigene, sonst 404. */
    @DeleteMapping("/blocked/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void unblock(@PathVariable UUID id) {
        contacts.unblock(currentUser.ownerId(), id);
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
