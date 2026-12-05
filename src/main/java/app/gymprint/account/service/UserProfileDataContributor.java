package app.gymprint.account.service;

import app.gymprint.account.data.ImportMode;
import app.gymprint.account.data.ImportResult;
import app.gymprint.account.data.UserDataContributor;
import app.gymprint.account.data.UserDataOrder;
import app.gymprint.account.data.UserDataReader;
import app.gymprint.account.data.UserDataWriter;
import app.gymprint.account.domain.UserProfile;
import app.gymprint.account.repository.UserProfileRepository;
import java.time.Instant;
import java.util.Set;
import java.util.UUID;
import org.springframework.stereotype.Component;

/**
 * Erster Beitrag zum Datenvertrag (#43): das Profil selbst. Beim Import wird nichts übernommen, weil Name, E-Mail
 * und Sprache aus Keycloak kommen und die Zeitzone vom Gerät; ein vorhandenes Profil zählt als „schon vorhanden“.
 */
@Component
class UserProfileDataContributor implements UserDataContributor {

    static final String SECTION = "profile";
    static final String TYPE = "profile";

    private final UserProfileRepository profiles;

    UserProfileDataContributor(UserProfileRepository profiles) {
        this.profiles = profiles;
    }

    /** Exportierte Angaben; das Keycloak-Subject bleibt intern. */
    record ProfileRecord(UUID id, String displayName, String email, String language, String timeZone, Instant createdAt, java.time.LocalDate lastSeenOn) {
        static ProfileRecord of(UserProfile profile) {
            return new ProfileRecord(
                profile.getId(),
                profile.getDisplayName(),
                profile.getEmail(),
                profile.getLanguage(),
                profile.getTimeZone(),
                profile.getCreatedAt(),
                profile.getLastSeenOn()
            );
        }
    }

    @Override
    public int getOrder() {
        return UserDataOrder.PROFILE;
    }

    @Override
    public String section() {
        return SECTION;
    }

    @Override
    public Set<Class<?>> entities() {
        return Set.of(UserProfile.class);
    }

    @Override
    public void export(UUID ownerId, UserDataWriter writer) {
        profiles.findById(ownerId).map(ProfileRecord::of).ifPresent(record -> writer.write(TYPE, record));
    }

    @Override
    public ImportResult importData(UUID ownerId, UserDataReader reader, ImportMode mode) {
        long records = reader.read(TYPE, ProfileRecord.class).size();
        return new ImportResult(SECTION, 0, records, 0);
    }

    @Override
    public void deleteAll(UUID ownerId) {
        profiles.deleteById(ownerId);
    }

    @Override
    public long count(UUID ownerId) {
        return profiles.findById(ownerId).isPresent() ? 1 : 0;
    }
}
