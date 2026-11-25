import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';

/** Status einer Einladung (FA-AUTH-09); abgelaufen zeigt der Server schon vor dem täglichen Aufräumen. */
export type InvitationStatus = 'OPEN' | 'ACCEPTED' | 'EXPIRED' | 'REVOKED';

export const INVITATION_STATUSES: readonly InvitationStatus[] = [
  'OPEN',
  'ACCEPTED',
  'EXPIRED',
  'REVOKED',
];

/** Einladung per E-Mail (#46). */
export interface Invitation {
  readonly id: string;
  readonly email: string;
  readonly status: InvitationStatus;
  /** Über die Administration statt über das Kontingent eines Mitglieds. */
  readonly byAdmin: boolean;
  /** Anzeigename der einladenden Person; `null` bei gelöschtem Konto. */
  readonly invitedByName: string | null;
  readonly sentAt: string;
  readonly expiresAt: string;
  readonly closedAt: string | null;
}

/** Eigene Einladungen eines Mitglieds (FA-AUTH-10); bei Kontingent 0 gibt es die Ansicht nicht. */
export interface MemberInvitations {
  readonly quota: number;
  readonly used: number;
  readonly invitations: readonly Invitation[];
}

/** Erneut senden und widerrufen gehen nur bei offenen und abgelaufenen Einladungen. */
export function canChange(invitation: Invitation): boolean {
  return invitation.status === 'OPEN' || invitation.status === 'EXPIRED';
}

/** Übersetzungsschlüssel aus einer Fehlerantwort (Problem Details mit `errorKey`). */
export function errorKeyOf(error: unknown, fallback: string): string {
  if (error instanceof HttpErrorResponse) {
    if (error.status === 0) return 'invitations.offline';
    const key = (error.error as { errorKey?: string } | null)?.errorKey;
    if (key) return key;
  }
  return fallback;
}

/** Einladungen durch Mitglieder (GET/POST /api/invitations); nur online (docs/02 §3.6). */
@Injectable({ providedIn: 'root' })
export class InvitationsApi {
  private readonly http = inject(HttpClient);

  own(): Promise<MemberInvitations> {
    return firstValueFrom(this.http.get<MemberInvitations>('/api/invitations'));
  }

  invite(email: string): Promise<Invitation> {
    return firstValueFrom(this.http.post<Invitation>('/api/invitations', { email }));
  }

  resend(id: string): Promise<Invitation> {
    return firstValueFrom(this.http.post<Invitation>(`/api/invitations/${id}/resend`, null));
  }

  revoke(id: string): Promise<Invitation> {
    return firstValueFrom(this.http.post<Invitation>(`/api/invitations/${id}/revoke`, null));
  }
}
