package app.gymprint.account.service;

import app.gymprint.account.domain.UserProfile;
import app.gymprint.account.repository.AccountDeletionRepository;
import app.gymprint.account.repository.UserProfileRepository;
import app.gymprint.web.rest.errors.NotFoundException;
import java.time.ZoneId;
import java.util.Locale;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.security.oauth2.core.oidc.user.OidcUser;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** Profil anlegen und aus Keycloak abgleichen (docs/02 §3.5 „Benutzerabgleich“), Zeitzone ändern. */
@Service
@Transactional(readOnly = true)
public class UserProfileService {

    private static final Logger LOG = LoggerFactory.getLogger(UserProfileService.class);

    private final UserProfileRepository profiles;
    private final ApplicationEventPublisher events;
    private final AccountDeletionRepository deletions;

    public UserProfileService(UserProfileRepository profiles, ApplicationEventPublisher events, AccountDeletionRepository deletions) {
        this.profiles = profiles;
        this.events = events;
        this.deletions = deletions;
    }

    /**
     * Legt das Profil bei der ersten Anmeldung an und übernimmt Name, E-Mail und Sprache aus dem ID-Token
     * (FA-AUTH-04). Läuft bei jeder Anmeldung; ein zweiter Aufruf ohne Änderung schreibt nichts. Danach folgt
     * {@link ProfileSignedInEvent}, z. B. für die Einladung (#46). Während einer Kontolöschung (#52)
     * {@link AccountDeletionPendingException}.
     */
    @Transactional
    public UserProfile syncFromIdToken(OidcUser user) {
        requireNotBeingDeleted(user.getSubject());
        UserProfile profile = ensureProfile(user.getSubject());
        if (profile.applyIdentity(limit(user.getFullName(), UserProfile.DISPLAY_NAME_LENGTH), user.getEmail(), language(user.getLocale()))) {
            profile = profiles.saveAndFlush(profile);
            // Nur die ID, nie Name oder E-Mail (TNFA-05)
            LOG.info("Profil {} aus Keycloak abgeglichen", profile.getId());
        }
        events.publishEvent(new ProfileSignedInEvent(profile.getId(), user.getSubject()));
        return profile;
    }

    /** Profil-ID zum Keycloak-Subject; legt das Profil an, falls die Anmeldung älter ist als das Profil. */
    @Transactional
    public UUID profileIdFor(OidcUser user) {
        requireNotBeingDeleted(user.getSubject());
        return profiles.findIdByKeycloakSubject(user.getSubject()).orElseGet(() -> syncFromIdToken(user).getId());
    }

    /** Ob es zu diesem Keycloak-Subject schon ein Profil gibt (legt keines an). */
    public boolean exists(String keycloakSubject) {
        return profiles.findIdByKeycloakSubject(keycloakSubject).isPresent();
    }

    /** Zeitzone des Profils; {@code null}, solange kein Gerät eine gemeldet hat. */
    public ZoneId timeZone(UUID ownerId) {
        return profiles
            .findById(ownerId)
            .map(UserProfile::getTimeZone)
            .map(id -> {
                try {
                    return ZoneId.of(id);
                } catch (java.time.DateTimeException e) {
                    // Regeln einer älteren JDK-Version: Zone gibt es nicht mehr
                    return null;
                }
            })
            .orElse(null);
    }

    public UserProfile get(UUID ownerId) {
        return profiles.findById(ownerId).orElseThrow(NotFoundException::new);
    }

    @Transactional
    public UserProfile changeTimeZone(UUID ownerId, ZoneId zone) {
        UserProfile profile = get(ownerId);
        profile.changeTimeZone(zone);
        UserProfile saved = profiles.saveAndFlush(profile);
        // Z. B. für den nächsten Erinnerungszeitpunkt (#92)
        events.publishEvent(new TimeZoneChangedEvent(ownerId));
        return saved;
    }

    private void requireNotBeingDeleted(String subject) {
        if (deletions.existsByKeycloakUserId(subject)) {
            throw new AccountDeletionPendingException();
        }
    }

    private UserProfile ensureProfile(String subject) {
        return profiles
            .findByKeycloakSubject(subject)
            .orElseGet(() -> {
                profiles.insertIfAbsent(UUID.randomUUID(), subject);
                return profiles.findByKeycloakSubject(subject).orElseThrow();
            });
    }

    /**
     * Sprache als BCP-47-Kürzel ({@code de}, {@code en}); Keycloak liefert sie im Claim {@code locale}. Unlesbare oder
     * zu lange Angaben gelten als „keine gewählt“, damit die Anmeldung nicht an der Spaltenlänge scheitert.
     */
    private static String language(String locale) {
        if (locale == null || locale.isBlank()) {
            return null;
        }
        String tag = Locale.forLanguageTag(locale.replace('_', '-')).toLanguageTag();
        return "und".equals(tag) || tag.length() > UserProfile.LANGUAGE_LENGTH ? null : tag;
    }

    /**
     * Keycloak erlaubt Vor- und Nachname mit je 255 Zeichen, der Claim {@code name} kann also länger sein als die
     * Spalte. Gekürzt wird an einer Zeichengrenze, damit die Anmeldung nicht scheitert.
     */
    private static String limit(String value, int maxLength) {
        if (value == null || value.length() <= maxLength) {
            return value;
        }
        int end = Character.isHighSurrogate(value.charAt(maxLength - 1)) ? maxLength - 1 : maxLength;
        return value.substring(0, end);
    }
}
