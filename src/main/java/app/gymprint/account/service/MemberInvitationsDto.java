package app.gymprint.account.service;

import java.util.List;

/**
 * Eigene Einladungen eines Mitglieds (FA-AUTH-10).
 *
 * @param quota Kontingent; 0 heißt, Mitglieder laden nicht ein
 * @param used offene und angenommene Einladungen, die auf das Kontingent zählen
 */
public record MemberInvitationsDto(int quota, long used, List<InvitationDto> invitations) {}
