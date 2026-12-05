package app.gymprint.rival.service;

import app.gymprint.account.service.UserProfileService;
import app.gymprint.profile.domain.TextVariant;
import app.gymprint.profile.service.ProfileService;
import app.gymprint.rival.domain.RivalProfile;
import app.gymprint.rival.repository.RivalConnectionStore;
import app.gymprint.rival.repository.RivalProfileRepository;
import app.gymprint.sync.service.FieldClocks;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import java.time.Clock;
import java.time.Instant;
import java.util.Locale;
import java.util.Set;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.MessageSource;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Einschalten des Kontrahenten-Modus (#115, FA-RIVAL-01, FA-RIVAL-02, docs/04 §5.23): Vorschau für die drei Schritte und
 * die Einwilligung. Die Einwilligung geht nur online, damit der Server die Fassung des gezeigten Texts prüft; die
 * Einstellungen danach laufen über die Warteschlange ({@link RivalProfileSyncHandler}), der Widerruf über den
 * {@link RivalDataEraser}.
 */
@Service
public class RivalProfileService {

    private static final Logger LOG = LoggerFactory.getLogger(RivalProfileService.class);
    private static final Set<String> LANGUAGES = Set.of("de", "en");

    private final RivalProfileRepository profiles;
    private final RivalAccessPolicy access;
    private final RivalDataEraser eraser;
    private final UserProfileService accounts;
    private final ProfileService fitnessProfiles;
    private final SyncChangeRecorder changes;
    private final MessageSource messages;
    private final Clock clock;
    private final RivalConnectionStore connections;

    RivalProfileService(
        RivalProfileRepository profiles,
        RivalAccessPolicy access,
        RivalDataEraser eraser,
        UserProfileService accounts,
        ProfileService fitnessProfiles,
        SyncChangeRecorder changes,
        MessageSource messages,
        Clock clock,
        RivalConnectionStore connections
    ) {
        this.connections = connections;
        this.profiles = profiles;
        this.access = access;
        this.eraser = eraser;
        this.accounts = accounts;
        this.fitnessProfiles = fitnessProfiles;
        this.changes = changes;
        this.messages = messages;
        this.clock = clock;
    }

    /** Stand nach der Einwilligung; dieselben Felder wie im Sync-Protokoll. */
    public record RivalProfileDto(
        UUID id,
        long version,
        String status,
        int currentConsentVersion,
        boolean active,
        boolean shareValues,
        boolean hideDetails,
        String quietFrom,
        String quietTo,
        Integer consentVersion,
        Instant consentedAt,
        boolean excluded,
        Instant excludedUntil
    ) {}

    /**
     * Vorschau der Schritte 2 und 3 (docs/07 11.5, 11.6): der echte Name aus dem Konto und eine Beispielreaktion in der
     * eigenen Form mit erklärender Zeile, beides als fertiger Text. Das Geschlecht steht nie in der Antwort (NFA-14).
     */
    public record PreviewDto(String name, String sender, String reaction, String form) {}

    /**
     * Zustand und Zahlen für Einstellungen und Übersicht: Kontrahenten (bestätigte Verbindungen, #116) und blockierte
     * Personen (#120).
     */
    public record OverviewDto(String status, long rivals, long blocked) {}

    @Transactional(readOnly = true)
    public PreviewDto preview(UUID ownerId, String language) {
        if (!LANGUAGES.contains(language)) {
            throw new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.VALIDATION, "error.validation");
        }
        Locale locale = Locale.forLanguageTag(language);
        TextVariant variant = fitnessProfiles.textVariant(ownerId);
        return new PreviewDto(
            accounts.get(ownerId).getDisplayName(),
            messages.getMessage("preview.sender", null, locale),
            messages.getMessage("preview.reaction." + variant.name(), null, locale),
            messages.getMessage("preview.form." + variant.name(), null, locale)
        );
    }

    /**
     * „Zustimmen und einschalten“ (FA-RIVAL-02): Einwilligung in der Fassung, die die Person gesehen hat, und der Schalter
     * „Wert bei Bestleistungen mitteilen“ aus Schritt 2. Eine ältere Fassung ergibt 409 {@code rival-consent-outdated},
     * ein Ausschluss 403 {@code rival-excluded}. Danach ist der Modus an.
     */
    @Transactional
    public RivalProfileDto consent(UUID ownerId, int version, boolean shareValues) {
        if (version != access.consentVersion()) {
            throw RivalErrors.consentOutdated();
        }
        RivalProfile existing = profiles.findByIdAndOwnerId(ownerId, ownerId).orElse(null);
        if (existing != null && existing.isExcluded(clock.instant())) {
            throw RivalErrors.excluded();
        }
        RivalProfile profile = existing == null ? new RivalProfile(ownerId) : existing;
        Instant now = clock.instant();
        profile.consent(version, now);
        profile.changeShareValues(shareValues);
        // Ältere Änderungen aus der Warteschlange eines anderen Geräts dürfen den Modus nicht gleich wieder ausschalten
        profile.changeFieldClock(FieldClocks.parse(profile.getFieldClock()).with("active", now).with("shareValues", now).format());
        RivalProfile saved = profiles.saveAndFlush(profile);
        changes.record(ownerId, RivalProfileSyncHandler.ENTITY, saved.getId(), existing == null ? SyncChangeKind.CREATED : SyncChangeKind.UPDATED, saved.getVersion());
        LOG.info("Einwilligung in den Kontrahenten-Modus erteilt (Fassung {})", version);
        return dto(saved);
    }

    /** Widerruf (E-71); Folgen siehe {@link RivalDataEraser#revokeConsent}. */
    @Transactional
    public void revoke(UUID ownerId) {
        eraser.revokeConsent(ownerId);
    }

    @Transactional(readOnly = true)
    public OverviewDto overview(UUID ownerId) {
        access.requireConsent(ownerId);
        return new OverviewDto(access.status(ownerId).wire(), connections.countConnected(ownerId), connections.countBlockedBy(ownerId));
    }

    private RivalProfileDto dto(RivalProfile profile) {
        return new RivalProfileDto(
            profile.getId(),
            profile.getVersion(),
            access.status(profile).wire(),
            access.consentVersion(),
            profile.isActive(),
            profile.isShareValues(),
            profile.isHideDetails(),
            profile.getQuietFrom(),
            profile.getQuietTo(),
            profile.getConsentVersion(),
            profile.getConsentedAt(),
            profile.isExcluded(clock.instant()),
            profile.isExcluded(clock.instant()) ? profile.getExcludedUntil() : null
        );
    }
}
