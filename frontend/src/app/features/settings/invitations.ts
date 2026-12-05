import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { DatePipe } from '../../core/format/format.pipes';
import {
  Invitation,
  InvitationsApi,
  MemberInvitations,
  canChange,
  errorKeyOf,
} from '../../core/invitations/invitation';
import { InviteSheet } from '../../shared/invitations/invite-sheet';
import { InvitationStatusBadge } from '../../shared/invitations/invitation-status';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { ToastService } from '../../shared/ui/toast/toast.service';

/**
 * Eigene Einladungen (FA-AUTH-10, #46). Erscheint nur, wenn die Administration ein Kontingent größer 0
 * eingestellt hat; ohne Verbindung bleibt die Karte weg (Einladen geht nur online).
 */
@Component({
  selector: 'gp-invitation-settings',
  imports: [Button, Card, DatePipe, InvitationStatusBadge, TranslatePipe],
  template: `
    @if (state(); as state) {
      @if (state.quota > 0) {
        <gp-card>
          <h2 class="title">{{ 'settings.invitations.title' | translate }}</h2>
          <p>
            {{ 'settings.invitations.quota' | translate: { used: state.used, quota: state.quota } }}
          </p>
          <button gpButton type="button" [disabled]="!canInvite() || busy()" (click)="invite()">
            {{ 'settings.invitations.invite' | translate }}
          </button>
          @if (state.invitations.length > 0) {
            <ul class="list" [attr.aria-label]="'settings.invitations.list' | translate">
              @for (invitation of state.invitations; track invitation.id) {
                <li>
                  <span class="email">{{ invitation.email }}</span>
                  <gp-invitation-status [status]="invitation.status" />
                  <span class="meta">
                    {{
                      'settings.invitations.sentAt'
                        | translate: { date: invitation.sentAt | gpDate: 'year' }
                    }}
                  </span>
                  @if (canChange(invitation)) {
                    <span class="buttons">
                      <button
                        gpButton="secondary"
                        type="button"
                        [disabled]="busy()"
                        [attr.aria-label]="
                          'settings.invitations.resendFor' | translate: { email: invitation.email }
                        "
                        (click)="resend(invitation)"
                      >
                        {{ 'invitations.resend' | translate }}
                      </button>
                      <button
                        gpButton="secondary"
                        type="button"
                        [disabled]="busy()"
                        [attr.aria-label]="
                          'settings.invitations.revokeFor' | translate: { email: invitation.email }
                        "
                        (click)="revoke(invitation)"
                      >
                        {{ 'invitations.revoke' | translate }}
                      </button>
                    </span>
                  }
                </li>
              }
            </ul>
          }
        </gp-card>
      }
    }
  `,
  styles: `
    gp-card {
      display: grid;
      justify-items: start;
      gap: var(--gp-space-3);
    }

    .title {
      font: var(--gp-text-title-m);
    }

    .list {
      display: grid;
      gap: var(--gp-space-3);
      width: 100%;
      padding: 0;
      margin: 0;
      list-style: none;
    }

    li {
      display: grid;
      gap: var(--gp-space-1);
      padding-top: var(--gp-space-3);
      border-top: 1px solid var(--gp-color-outline);
    }

    .email {
      overflow-wrap: anywhere;
      font-weight: 600;
    }

    .meta {
      color: var(--gp-color-text-muted);
      font: var(--gp-text-body-s);
    }

    .buttons {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class InvitationSettings {
  private readonly api = inject(InvitationsApi);
  private readonly sheets = inject(SheetService);
  private readonly confirm = inject(ConfirmService);
  private readonly toasts = inject(ToastService);
  private readonly translate = inject(TranslateService);

  protected readonly state = signal<MemberInvitations | null>(null);
  protected readonly busy = signal(false);
  protected readonly canChange = canChange;
  protected readonly canInvite = computed(() => {
    const state = this.state();
    return state !== null && state.used < state.quota;
  });

  constructor() {
    void this.load();
  }

  protected async invite(): Promise<void> {
    const email = await this.sheets.open<string>(InviteSheet, {
      label: this.translate.instant('invitations.sheet.title') as string,
    }).result;
    if (!email) return;
    await this.run(async () => {
      await this.api.invite(email);
      this.toast('invitations.sent');
    });
  }

  protected async resend(invitation: Invitation): Promise<void> {
    await this.run(async () => {
      await this.api.resend(invitation.id);
      this.toast('invitations.resent');
    });
  }

  protected async revoke(invitation: Invitation): Promise<void> {
    const ok = await this.confirm.confirm({
      title: this.translate.instant('invitations.revokeTitle') as string,
      message: this.translate.instant('invitations.revokeMessage', {
        email: invitation.email,
      }) as string,
      confirmLabel: this.translate.instant('invitations.revoke') as string,
      danger: true,
    });
    if (!ok) return;
    await this.run(async () => {
      await this.api.revoke(invitation.id);
      this.toast('invitations.revoked');
    });
  }

  private async load(): Promise<void> {
    try {
      this.state.set(await this.api.own());
    } catch {
      this.state.set(null);
    }
  }

  private async run(action: () => Promise<void>): Promise<void> {
    this.busy.set(true);
    try {
      await action();
    } catch (error) {
      this.toast(errorKeyOf(error, 'invitations.failed'));
    } finally {
      await this.load();
      this.busy.set(false);
    }
  }

  private toast(key: string): void {
    this.toasts.show(this.translate.instant(key) as string);
  }
}
