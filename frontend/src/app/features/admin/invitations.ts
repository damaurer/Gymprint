import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { DatePipe } from '../../core/format/format.pipes';
import {
  INVITATION_STATUSES,
  Invitation,
  InvitationStatus,
  canChange,
  errorKeyOf,
} from '../../core/invitations/invitation';
import { InviteSheet } from '../../shared/invitations/invite-sheet';
import { InvitationStatusBadge } from '../../shared/invitations/invitation-status';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { DataCell, DataTable } from '../../shared/ui/data-table/data-table';
import { Field, Input } from '../../shared/ui/form/field';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { AdminApi } from './admin-api';
import { AdminPage } from './admin-page';

type Filter = 'ALL' | InvitationStatus;

interface InvitationRow {
  readonly invitation: Invitation;
  readonly email: string;
  readonly status: InvitationStatus;
  readonly invitedBy: string;
  readonly sentAt: string;
  readonly expiresAt: string;
}

/**
 * Einladungen (FA-AUTH-02, FA-AUTH-09, #46, Benutzerhandbuch 12.6): einladen, Liste mit Status und Filter,
 * erneut senden, widerrufen, Kontingent für Einladungen durch Mitglieder (FA-AUTH-10). Alles nur online.
 */
@Component({
  selector: 'gp-admin-invitations',
  imports: [
    AdminPage,
    Button,
    Card,
    DataCell,
    DataTable,
    DatePipe,
    Field,
    Input,
    InvitationStatusBadge,
    TranslatePipe,
  ],
  template: `
    <gp-admin-page
      [title]="'admin.invitations.title' | translate"
      [description]="'admin.invitations.description' | translate"
    >
      <button gpButton type="button" gpAdminActions [disabled]="busy()" (click)="invite()">
        {{ 'admin.invitations.invite' | translate }}
      </button>

      @if (failed()) {
        <p class="error" role="alert">{{ 'admin.loadFailed' | translate }}</p>
      }

      <gp-field class="filter" [label]="'admin.invitations.filter' | translate">
        <select gpInput [value]="filter()" (change)="filter.set($any($event.target).value)">
          @for (option of filters(); track option.value) {
            <option [value]="option.value">{{ option.label }}</option>
          }
        </select>
      </gp-field>

      <gp-data-table
        [caption]="'admin.invitations.list' | translate"
        [columns]="[
          { key: 'email', label: 'admin.invitations.email' | translate },
          { key: 'status', label: 'admin.invitations.status' | translate },
          { key: 'invitedBy', label: 'admin.invitations.invitedBy' | translate },
          { key: 'sentAt', label: 'admin.invitations.sentAt' | translate },
          { key: 'expiresAt', label: 'admin.invitations.expiresAt' | translate },
        ]"
        [rows]="rows()"
        [rowKey]="key"
        selectable
        [selectedKey]="selectedId()"
        (rowSelect)="selectedId.set($event.invitation.id)"
      >
        <ng-template gpCell="status" let-row>
          <gp-invitation-status [status]="row.status" />
        </ng-template>
        <ng-template gpCell="sentAt" let-row>{{ row.sentAt | gpDate: 'year' }}</ng-template>
        <ng-template gpCell="expiresAt" let-row>{{ row.expiresAt | gpDate: 'year' }}</ng-template>
      </gp-data-table>
      @if (loaded() && rows().length === 0) {
        <p class="hint">{{ 'admin.invitations.empty' | translate }}</p>
      }

      @if (selected(); as invitation) {
        <gp-card class="detail">
          <h3 class="detail-title">{{ invitation.email }}</h3>
          <gp-invitation-status [status]="invitation.status" />
          @if (canChange(invitation)) {
            <div class="buttons">
              <button
                gpButton="secondary"
                type="button"
                [disabled]="busy()"
                (click)="resend(invitation)"
              >
                {{ 'invitations.resend' | translate }}
              </button>
              <button
                gpButton="secondary"
                type="button"
                [disabled]="busy()"
                (click)="revoke(invitation)"
              >
                {{ 'invitations.revoke' | translate }}
              </button>
            </div>
          } @else {
            <p class="hint">{{ 'invitations.closed' | translate }}</p>
          }
        </gp-card>
      }

      <gp-card class="detail">
        <h3 class="detail-title">{{ 'admin.invitations.quotaTitle' | translate }}</h3>
        <form class="quota" (submit)="$event.preventDefault(); saveQuota()">
          <gp-field
            [label]="'admin.invitations.quota' | translate"
            [hint]="'admin.invitations.quotaHint' | translate"
          >
            <input
              gpInput
              type="number"
              min="0"
              max="100"
              step="1"
              inputmode="numeric"
              [value]="quota()"
              (input)="quota.set($any($event.target).value)"
            />
          </gp-field>
          <button gpButton="secondary" type="submit" [disabled]="!quotaChanged() || busy()">
            {{ 'admin.invitations.saveQuota' | translate }}
          </button>
        </form>
      </gp-card>
    </gp-admin-page>
  `,
  styleUrl: './admin-common.scss',
  styles: `
    .detail {
      display: grid;
      justify-items: start;
      gap: var(--gp-space-3);
    }

    .filter {
      max-width: 20rem;
    }

    .buttons,
    .quota {
      display: flex;
      flex-wrap: wrap;
      align-items: end;
      gap: var(--gp-space-2);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AdminInvitations {
  private readonly api = inject(AdminApi);
  private readonly sheets = inject(SheetService);
  private readonly confirm = inject(ConfirmService);
  private readonly toasts = inject(ToastService);
  private readonly translate = inject(TranslateService);

  protected readonly invitations = signal<Invitation[]>([]);
  protected readonly loaded = signal(false);
  protected readonly failed = signal(false);
  protected readonly busy = signal(false);
  protected readonly filter = signal<Filter>('ALL');
  protected readonly selectedId = signal<string | null>(null);
  protected readonly quota = signal('0');
  private readonly savedQuota = signal(0);
  protected readonly canChange = canChange;
  protected readonly key = (row: InvitationRow) => row.invitation.id;

  protected readonly filters = computed(() =>
    (['ALL', ...INVITATION_STATUSES] as Filter[]).map((value) => ({
      value,
      label: this.translate.instant(
        value === 'ALL' ? 'admin.invitations.all' : `invitations.status.${value}`,
      ) as string,
    })),
  );

  protected readonly rows = computed<InvitationRow[]>(() =>
    this.invitations()
      .filter((invitation) => this.filter() === 'ALL' || invitation.status === this.filter())
      .map((invitation) => ({
        invitation,
        email: invitation.email,
        status: invitation.status,
        invitedBy: invitation.byAdmin
          ? (this.translate.instant('admin.invitations.byAdmin', {
              name: invitation.invitedByName ?? '–',
            }) as string)
          : (invitation.invitedByName ?? '–'),
        sentAt: invitation.sentAt,
        expiresAt: invitation.expiresAt,
      })),
  );

  protected readonly selected = computed(
    () => this.invitations().find((invitation) => invitation.id === this.selectedId()) ?? null,
  );

  protected readonly quotaChanged = computed(() => {
    // Number('') wäre 0: ein geleertes Feld darf das Kontingent nicht abschalten
    if (this.quota().trim() === '') return false;
    const value = Number(this.quota());
    return Number.isInteger(value) && value >= 0 && value <= 100 && value !== this.savedQuota();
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
      const created = await this.api.invite(email);
      await this.load();
      this.selectedId.set(created.id);
      this.toast('invitations.sent');
    });
  }

  protected async resend(invitation: Invitation): Promise<void> {
    await this.run(async () => {
      this.replace(await this.api.resendInvitation(invitation.id));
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
      this.replace(await this.api.revokeInvitation(invitation.id));
      this.toast('invitations.revoked');
    });
  }

  protected async saveQuota(): Promise<void> {
    if (!this.quotaChanged()) return;
    await this.run(async () => {
      const policy = await this.api.changeInvitationPolicy(Number(this.quota()));
      this.savedQuota.set(policy.memberQuota);
      this.quota.set(String(policy.memberQuota));
      this.toast('admin.invitations.quotaSaved');
    });
  }

  private replace(changed: Invitation): void {
    this.invitations.update((list) =>
      list.map((invitation) => (invitation.id === changed.id ? changed : invitation)),
    );
  }

  private async load(): Promise<void> {
    try {
      const [invitations, policy] = await Promise.all([
        this.api.invitations(),
        this.api.invitationPolicy(),
      ]);
      this.invitations.set(invitations);
      this.savedQuota.set(policy.memberQuota);
      this.quota.set(String(policy.memberQuota));
      this.failed.set(false);
    } catch {
      this.failed.set(true);
    } finally {
      this.loaded.set(true);
    }
  }

  private async run(action: () => Promise<void>): Promise<void> {
    this.busy.set(true);
    try {
      await action();
    } catch (error) {
      this.toast(errorKeyOf(error, 'invitations.failed'));
      await this.load();
    } finally {
      this.busy.set(false);
    }
  }

  private toast(key: string): void {
    this.toasts.show(this.translate.instant(key) as string);
  }
}
