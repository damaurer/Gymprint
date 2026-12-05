package app.gymprint.account.service;

import app.gymprint.account.domain.InvitationStatus;
import java.time.Instant;
import java.util.UUID;

/**
 * Eine Einladung in der Liste (#46).
 *
 * @param status Status zum Zeitpunkt der Abfrage; offene Einladungen nach Fristende sind {@code EXPIRED}
 * @param invitedByName Anzeigename der einladenden Person, leer bei gelöschtem Konto
 * @param closedAt wann sie angenommen, abgelaufen oder widerrufen wurde
 */
public record InvitationDto(
    UUID id,
    String email,
    InvitationStatus status,
    boolean byAdmin,
    String invitedByName,
    Instant sentAt,
    Instant expiresAt,
    Instant closedAt
) {}
