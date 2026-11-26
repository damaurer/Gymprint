package app.gymprint.account.service;

import app.gymprint.account.data.ImportMode;
import app.gymprint.account.data.ImportResult;
import app.gymprint.account.data.UserDataContributor;
import app.gymprint.account.data.UserDataOrder;
import app.gymprint.account.data.UserDataReader;
import app.gymprint.account.data.UserDataWriter;
import app.gymprint.account.domain.Invitation;
import app.gymprint.account.domain.InvitationStatus;
import app.gymprint.account.repository.InvitationRepository;
import app.gymprint.account.repository.UserProfileRepository;
import java.time.Instant;
import java.util.Set;
import java.util.UUID;
import org.springframework.stereotype.Component;

/**
 * Einladungen im Datenvertrag (#52). Exportiert werden die Einladungen, die die Person verschickt hat. Beim Löschen
 * verschwindet die Einladung, mit der sie selbst gekommen ist, weil sie ihre E-Mail enthält (Abnahmekriterium 7);
 * verschickte Einladungen bleiben für die Administration ohne Verweis auf die Person (Fremdschlüssel
 * {@code fk_invitation_user_profile} mit {@code on delete set null}). Ein Import legt keine Einladungen an.
 */
@Component
class InvitationDataContributor implements UserDataContributor {

    static final String SECTION = "invitations";
    static final String TYPE = "invitation";

    private final InvitationRepository invitations;
    private final UserProfileRepository profiles;

    InvitationDataContributor(InvitationRepository invitations, UserProfileRepository profiles) {
        this.invitations = invitations;
        this.profiles = profiles;
    }

    /** Gespeicherter Status ohne Umrechnung nach Fristende, damit der Export nicht von der Uhr abhängt. */
    record InvitationRecord(UUID id, String email, InvitationStatus status, Instant sentAt, Instant expiresAt, Instant closedAt) {
        static InvitationRecord of(Invitation invitation) {
            return new InvitationRecord(
                invitation.getId(),
                invitation.getEmail(),
                invitation.getStatus(),
                invitation.getSentAt(),
                invitation.getExpiresAt(),
                invitation.getClosedAt()
            );
        }
    }

    @Override
    public int getOrder() {
        return UserDataOrder.INVITATIONS;
    }

    @Override
    public String section() {
        return SECTION;
    }

    @Override
    public Set<Class<?>> entities() {
        return Set.of(Invitation.class);
    }

    @Override
    public void export(UUID ownerId, UserDataWriter writer) {
        invitations.findAllByInvitedByOrderBySentAtAsc(ownerId).stream().map(InvitationRecord::of).forEach(record -> writer.write(TYPE, record));
    }

    @Override
    public ImportResult importData(UUID ownerId, UserDataReader reader, ImportMode mode) {
        // Einladungen verschicken nur Personen selbst; die Datei zählt nur mit
        long records = reader.read(TYPE, InvitationRecord.class).size();
        return new ImportResult(SECTION, 0, records, 0);
    }

    @Override
    public void deleteAll(UUID ownerId) {
        profiles.findById(ownerId).ifPresent(profile -> invitations.deleteAllByKeycloakUserId(profile.getKeycloakSubject()));
    }

    @Override
    public long count(UUID ownerId) {
        return invitations.countByInvitedBy(ownerId);
    }
}
