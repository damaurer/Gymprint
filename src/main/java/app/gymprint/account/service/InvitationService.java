package app.gymprint.account.service;

import app.gymprint.account.domain.Invitation;
import app.gymprint.account.domain.InvitationPolicy;
import app.gymprint.account.domain.InvitationStatus;
import app.gymprint.account.keycloak.KeycloakAdminClient;
import app.gymprint.account.keycloak.KeycloakUser;
import app.gymprint.account.keycloak.KeycloakUserExistsException;
import app.gymprint.account.repository.InvitationPolicyRepository;
import app.gymprint.account.repository.InvitationRepository;
import app.gymprint.account.repository.UserProfileRepository;
import app.gymprint.web.rest.errors.NotFoundException;
import java.time.Clock;
import java.time.Instant;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.stream.Collectors;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.event.EventListener;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Einladungen über die Admin-API von Keycloak (#46, docs/02 §3.5, ADR 0021): Gymprint legt einen aktiven Benutzer
 * ohne Zugangsdaten an, Keycloak verschickt den Link zum Passwort setzen (7 Tage, einmal verwendbar). Mit der
 * ersten Anmeldung oder dem eingelösten Link ist die Einladung angenommen; abgelaufene und widerrufene Einladungen
 * hinterlassen keinen Benutzer.
 *
 * <p>Der Parameter {@code invitedBy} begrenzt auf die Einladungen eines Mitglieds; {@code null} heißt Administration.
 * In Logs stehen nur IDs, nie E-Mail-Adressen (TNFA-05).
 */
@Service
@Transactional(readOnly = true)
public class InvitationService {

    private static final Logger LOG = LoggerFactory.getLogger(InvitationService.class);

    /** Zählen auf das Kontingent eines Mitglieds. */
    private static final Set<InvitationStatus> COUNTING = Set.of(InvitationStatus.OPEN, InvitationStatus.ACCEPTED);

    private final InvitationRepository invitations;
    private final InvitationPolicyRepository policies;
    private final UserProfileRepository profiles;
    private final KeycloakAdminClient keycloak;
    private final InvitationProperties properties;
    private final Clock clock;

    public InvitationService(
        InvitationRepository invitations,
        InvitationPolicyRepository policies,
        UserProfileRepository profiles,
        KeycloakAdminClient keycloak,
        InvitationProperties properties,
        Clock clock
    ) {
        this.invitations = invitations;
        this.policies = policies;
        this.profiles = profiles;
        this.keycloak = keycloak;
        this.properties = properties;
        this.clock = clock;
    }

    /** Alle Einladungen, neueste zuerst (Administration). */
    public List<InvitationDto> list() {
        return toDtos(invitations.findAllByOrderBySentAtDesc());
    }

    /** Eigene Einladungen und Kontingent eines Mitglieds (FA-AUTH-10). */
    public MemberInvitationsDto listOwn(UUID ownerId) {
        int quota = memberQuota();
        List<InvitationDto> own = quota > 0 ? toDtos(invitations.findAllByInvitedByAndByAdminFalseOrderBySentAtDesc(ownerId)) : List.of();
        return new MemberInvitationsDto(quota, usedQuota(ownerId), own);
    }

    public int memberQuota() {
        return policies.findById(InvitationPolicy.ID).map(InvitationPolicy::getMemberQuota).orElse(properties.memberQuota());
    }

    @Transactional
    public int changeMemberQuota(int quota) {
        InvitationPolicy policy = policies.findById(InvitationPolicy.ID).orElseGet(() -> new InvitationPolicy(quota));
        policy.changeMemberQuota(quota);
        return policies.saveAndFlush(policy).getMemberQuota();
    }

    /**
     * Lädt durch die Administration ein. Ein schon eingelöster, überfälliger Link wird dabei als angenommen
     * gespeichert, auch wenn danach 409 „Konto vorhanden“ folgt.
     */
    @Transactional(noRollbackFor = KeycloakUserExistsException.class)
    public InvitationDto inviteAsAdmin(UUID adminId, String email) {
        return invite(adminId, true, email);
    }

    /** Lädt als Mitglied ein, solange das Kontingent reicht. */
    @Transactional(noRollbackFor = KeycloakUserExistsException.class)
    public InvitationDto inviteAsMember(UUID ownerId, String email) {
        requireQuota(ownerId);
        return invite(ownerId, false, email);
    }

    /**
     * Neuer Link mit neuer Frist; nach Ablauf wird der Benutzer neu angelegt. Ist die Frist verstrichen und der Link
     * schon eingelöst, ist die Einladung angenommen (gespeichert, dann 409 wie bei jeder abgeschlossenen).
     */
    @Transactional(noRollbackFor = InvitationClosedException.class)
    public InvitationDto resend(UUID id, UUID invitedBy) {
        Invitation invitation = find(id, invitedBy);
        Instant now = clock.instant();
        if (invitation.isOverdue(now)) {
            closeOverdue(invitation, now);
        }
        if (invitation.getStatus() != InvitationStatus.OPEN && invitation.getStatus() != InvitationStatus.EXPIRED) {
            throw new InvitationClosedException();
        }
        if (invitation.getStatus() == InvitationStatus.EXPIRED) {
            // Inzwischen neu eingeladen: die offene Einladung erneut senden, nicht diese
            if (invitations.findFirstByEmailAndStatus(invitation.getEmail(), InvitationStatus.OPEN).isPresent()) {
                throw new InvitationPendingException();
            }
            if (invitedBy != null) {
                requireQuota(invitedBy);
            }
        }
        Optional<String> existing = Optional.ofNullable(invitation.getKeycloakUserId()).filter(user -> keycloak.findUser(user).isPresent());
        String userId = existing.orElseGet(() -> createUser(invitation.getEmail()));
        try {
            keycloak.sendInvitationEmail(userId, properties.clientId(), properties.redirectUri(), properties.validity());
        } catch (RuntimeException failed) {
            // Einen eben angelegten Benutzer nicht ohne Link zurücklassen
            if (existing.isEmpty()) {
                cleanUp(userId, failed);
            }
            throw failed;
        }
        invitation.linkKeycloakUser(userId);
        invitation.resent(now, now.plus(properties.validity()));
        LOG.info("Einladung {} erneut gesendet", invitation.getId());
        return toDto(invitations.saveAndFlush(invitation));
    }

    /** Zieht die Einladung zurück und löscht den Keycloak-Benutzer sofort; der Link führt danach ins Leere. */
    @Transactional
    public InvitationDto revoke(UUID id, UUID invitedBy) {
        Invitation invitation = find(id, invitedBy);
        InvitationStatus status = invitation.statusAt(clock.instant());
        if (status != InvitationStatus.OPEN && status != InvitationStatus.EXPIRED) {
            throw new InvitationClosedException();
        }
        deleteUser(invitation);
        invitation.revoke(clock.instant());
        LOG.info("Einladung {} widerrufen", invitation.getId());
        return toDto(invitations.saveAndFlush(invitation));
    }

    /**
     * Setzt Einladungen nach Fristende auf abgelaufen und löscht den unbestätigten Benutzer (täglich, ADR 0021). Wer
     * den Link eingelöst, sich aber noch nicht in Gymprint angemeldet hat, behält das Konto: Die Einladung gilt als
     * angenommen.
     *
     * @return Zahl der abgelaufenen Einladungen
     */
    @Transactional
    public int expireOverdue() {
        Instant now = clock.instant();
        int expired = 0;
        for (Invitation invitation : invitations.findAllByStatusAndExpiresAtLessThanEqual(InvitationStatus.OPEN, now)) {
            if (closeOverdue(invitation, now) == InvitationStatus.EXPIRED) {
                expired++;
            }
        }
        return expired;
    }

    /**
     * Schließt eine überfällige offene Einladung: eingelöster Link → angenommen, sonst Benutzer löschen und
     * abgelaufen. Gilt für den täglichen Lauf und für Einladen oder erneut Senden vor dem Lauf, damit ein schon
     * eingerichtetes Konto nie gelöscht oder erneut angeschrieben wird.
     */
    private InvitationStatus closeOverdue(Invitation invitation, Instant now) {
        Optional<KeycloakUser> user = Optional.ofNullable(invitation.getKeycloakUserId()).flatMap(keycloak::findUser);
        if (user.isPresent() && user.get().completedInvitation()) {
            invitation.accept(now);
            LOG.info("Einladung {} angenommen", invitation.getId());
        } else {
            user.ifPresent(found -> keycloak.deleteUser(found.id()));
            invitation.expire(now);
        }
        invitations.saveAndFlush(invitation);
        return invitation.getStatus();
    }

    /** Erste (oder jede weitere) Anmeldung nimmt eine offene Einladung an (FA-AUTH-09). */
    @EventListener
    @Transactional
    public void onSignedIn(ProfileSignedInEvent event) {
        Instant now = clock.instant();
        for (Invitation invitation : invitations.findAllByKeycloakUserIdAndStatusIn(
            event.keycloakSubject(),
            Set.of(InvitationStatus.OPEN, InvitationStatus.EXPIRED)
        )) {
            invitation.accept(now);
            invitations.saveAndFlush(invitation);
            LOG.info("Einladung {} angenommen", invitation.getId());
        }
    }

    private InvitationDto invite(UUID invitedBy, boolean byAdmin, String rawEmail) {
        String email = normalize(rawEmail);
        Instant now = clock.instant();
        Optional<Invitation> open = invitations.findFirstByEmailAndStatus(email, InvitationStatus.OPEN);
        if (open.isPresent()) {
            if (!open.get().isOverdue(now)) {
                throw new InvitationPendingException();
            }
            // Frist verstrichen, aber der tägliche Lauf war noch nicht da: jetzt aufräumen; ein eingelöster Link
            // behält sein Konto, createUser meldet es dann als vorhanden
            closeOverdue(open.get(), now);
        }
        String userId = createUser(email);
        try {
            keycloak.sendInvitationEmail(userId, properties.clientId(), properties.redirectUri(), properties.validity());
            Invitation invitation = new Invitation(UUID.randomUUID(), email, invitedBy, byAdmin, now, now.plus(properties.validity()));
            invitation.linkKeycloakUser(userId);
            Invitation saved = invitations.saveAndFlush(invitation);
            LOG.info("Einladung {} verschickt", saved.getId());
            return toDto(saved);
        } catch (DataIntegrityViolationException concurrent) {
            // Gleichzeitige zweite Einladung derselben E-Mail (ux_invitation_email_open)
            keycloak.deleteUser(userId);
            throw new InvitationPendingException();
        } catch (RuntimeException failed) {
            // Kein Benutzer ohne Einladung zurücklassen
            cleanUp(userId, failed);
            throw failed;
        }
    }

    /**
     * Räumt einen eben angelegten Benutzer nach einem Fehler weg. Scheitert auch das, bleibt der erste Fehler die Antwort
     * (er nennt den Grund, z. B. den E-Mail-Versand); ein übrig gebliebener Benutzer ohne Passwort kann sich nicht
     * anmelden und wird bei der nächsten Einladung derselben Adresse als vorhanden gemeldet.
     */
    private void cleanUp(String userId, RuntimeException failed) {
        try {
            keycloak.deleteUser(userId);
        } catch (RuntimeException alsoFailed) {
            failed.addSuppressed(alsoFailed);
            LOG.warn("Keycloak-Benutzer nach gescheiterter Einladung nicht gelöscht");
        }
    }

    private String createUser(String email) {
        if (keycloak.findUserIdByEmail(email).isPresent()) {
            throw new KeycloakUserExistsException();
        }
        return keycloak.createInvitedUser(email);
    }

    private void deleteUser(Invitation invitation) {
        if (invitation.getKeycloakUserId() != null) {
            keycloak.deleteUser(invitation.getKeycloakUserId());
        }
    }

    private void requireQuota(UUID ownerId) {
        if (usedQuota(ownerId) >= memberQuota()) {
            throw new InvitationQuotaExceededException();
        }
    }

    private long usedQuota(UUID ownerId) {
        return invitations.countByInvitedByAndByAdminFalseAndStatusIn(ownerId, COUNTING);
    }

    private Invitation find(UUID id, UUID invitedBy) {
        return (invitedBy == null ? invitations.findById(id) : invitations.findByIdAndInvitedBy(id, invitedBy)).orElseThrow(NotFoundException::new);
    }

    static String normalize(String email) {
        return Objects.requireNonNull(email, "email").trim().toLowerCase(Locale.ROOT);
    }

    private InvitationDto toDto(Invitation invitation) {
        return toDtos(List.of(invitation)).getFirst();
    }

    private List<InvitationDto> toDtos(List<Invitation> list) {
        Set<UUID> inviters = list.stream().map(Invitation::getInvitedBy).filter(Objects::nonNull).collect(Collectors.toSet());
        Map<UUID, String> names = inviters.isEmpty()
            ? Map.of()
            : profiles
                .findNamesByIdIn(inviters)
                .stream()
                .filter(name -> name.getDisplayName() != null)
                .collect(Collectors.toMap(UserProfileRepository.ProfileName::getId, UserProfileRepository.ProfileName::getDisplayName));
        Instant now = clock.instant();
        return list
            .stream()
            .map(invitation ->
                new InvitationDto(
                    invitation.getId(),
                    invitation.getEmail(),
                    invitation.statusAt(now),
                    invitation.isByAdmin(),
                    names.get(invitation.getInvitedBy()),
                    invitation.getSentAt(),
                    invitation.getExpiresAt(),
                    invitation.getClosedAt()
                )
            )
            .toList();
    }
}
