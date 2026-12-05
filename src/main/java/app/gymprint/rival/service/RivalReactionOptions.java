package app.gymprint.rival.service;

import app.gymprint.profile.service.ProfileService;
import app.gymprint.rival.repository.RivalEventStore.EventRow;
import app.gymprint.rival.repository.RivalReactionStore;
import app.gymprint.settings.service.UserSettingsService;
import java.util.List;
import java.util.Locale;
import java.util.UUID;
import org.springframework.stereotype.Component;

/**
 * Texte der Reaktionen für die Person, an die sie sich richtet (#119, FA-RIVAL-15, FR-35): Fassung nur über
 * {@link ProfileService#textVariant} (ohne Angabe, „keine Angabe“ und jede andere Angabe neutral), Sprache aus ihrer
 * Einstellung, sonst Deutsch. Gemeinsam für das Reaktionsblatt, die Aktionen der Benachrichtigung und den Push der
 * Reaktion, damit überall derselbe Text steht.
 */
@Component
public class RivalReactionOptions {

    private final RivalReactionStore reactions;
    private final ProfileService fitnessProfiles;
    private final UserSettingsService settings;

    RivalReactionOptions(RivalReactionStore reactions, ProfileService fitnessProfiles, UserSettingsService settings) {
        this.reactions = reactions;
        this.fitnessProfiles = fitnessProfiles;
        this.settings = settings;
    }

    /** Eine Reaktion zur Auswahl: genau der Text, der ankommt. */
    public record OptionDto(UUID templateId, String emoji, String text) {}

    /** Die ersten {@code limit} aktiven Vorlagen zum Anlass der Mitteilung, mit dem Text für ihren Absender. */
    public List<OptionDto> forEvent(EventRow event, int limit) {
        String language = language(event.ownerId());
        String variant = variant(event.ownerId());
        return reactions
            .activeTemplates(event.kind())
            .stream()
            .limit(limit)
            .map(template -> new OptionDto(template.id(), template.emoji(), template.text(language, variant)))
            .toList();
    }

    /** {@code neutral}, {@code female} oder {@code male}; verlässt den Server nie als Wert. */
    String variant(UUID person) {
        return fitnessProfiles.textVariant(person).name().toLowerCase(Locale.ROOT);
    }

    /** Sprache, in der die Person Reaktionen bekommt: ihre Einstellung, sonst Deutsch. */
    String language(UUID person) {
        return "en".equals(settings.language(person)) ? "en" : "de";
    }
}
