import { DOCUMENT } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  OnInit,
  computed,
  inject,
  signal,
} from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import {
  GYM_SHARE_PERMISSIONS,
  type GymShareLink,
  type GymSharePermission,
  gymLinkState,
  gymShareUrl,
} from '../../core/gyms/homegym';
import { HomegymShareService } from '../../core/gyms/homegym.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { LOCAL_NOW } from '../../core/offline/local-store.service';
import { SHARE_EXPIRY_DAYS, type ShareExpiry } from '../../core/plans/shared-plan';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { Field, Input } from '../../shared/ui/form/field';
import { Segmented, type SegmentOption } from '../../shared/ui/form/segmented';
import { OnlineOnly } from '../../shared/ui/online-only/online-only';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { SHEET_DATA } from '../../shared/ui/sheet/sheet-ref';

export interface HomegymShareData {
  readonly gymId: string;
  readonly name: string;
}

/**
 * Sheet `HomegymTeilen` (#89, FA-GYM-18b, docs/04 §5.18): Berechtigung „Nur ansehen“ (Standard) oder „Mitpflegen“,
 * optionaler Ablauf, dann „Link teilen“ über das Teilen-Menü des Geräts (Web Share API) oder „Link kopieren“. Geht
 * auch offline; der Link funktioniert für andere nach dem Abgleich. Darunter „N Personen nutzen mit“ (nur die Anzahl,
 * online), die eigenen Links mit „Widerrufen“ und „Zugriff für alle beenden“ (online, mit Rückfrage).
 */
@Component({
  selector: 'gp-homegym-share-sheet',
  imports: [Button, Field, Icon, Input, OnlineOnly, Segmented, TranslatePipe],
  template: `
    <h2 class="title">{{ 'gyms.share.title' | translate }}</h2>
    <p class="lead">{{ 'gyms.share.lead' | translate: { name: data.name } }}</p>

    @if (created(); as link) {
      <section class="created" aria-labelledby="gym-share-created">
        <h3 id="gym-share-created" class="subtitle">
          {{ 'gyms.share.createdTitle' | translate }}
        </h3>
        <gp-field [label]="'gyms.share.link' | translate">
          <input
            gpInput
            type="url"
            readonly
            data-testid="gym-share-link"
            [value]="link"
            (focus)="$any($event.target).select()"
          />
        </gp-field>
        <div class="buttons">
          @if (canShare) {
            <button
              gpButton
              type="button"
              data-testid="gym-share-native"
              (click)="shareNative(link)"
            >
              <gp-icon name="share" />{{ 'gyms.share.native' | translate }}
            </button>
          }
          <button
            [gpButton]="canShare ? 'secondary' : 'primary'"
            type="button"
            data-testid="gym-share-copy"
            (click)="copy(link)"
          >
            <gp-icon name="copy" />{{ 'gyms.share.copy' | translate }}
          </button>
        </div>
        <p class="hint" role="status">
          {{ (offline() ? 'gyms.share.offlineHint' : 'gyms.share.onceHint') | translate }}
        </p>
      </section>
    } @else {
      <form class="form" (submit)="$event.preventDefault(); create()">
        <gp-segmented
          data-testid="gym-share-permission"
          [label]="'gyms.share.permission' | translate"
          [options]="permissionOptions()"
          [value]="permission()"
          (valueChange)="permission.set($event === 'edit' ? 'edit' : 'view')"
        />
        <p class="hint">{{ 'gyms.share.permissionHint.' + permission() | translate }}</p>
        <gp-segmented
          data-testid="gym-share-expiry"
          [label]="'gyms.share.expiry' | translate"
          [options]="expiryOptions()"
          [value]="expiry()"
          (valueChange)="expiry.set($event ?? 'never')"
        />
        <button gpButton type="submit" data-testid="gym-share-create" [disabled]="busy()">
          <gp-icon name="share" />{{ 'gyms.share.create' | translate }}
        </button>
      </form>
    }

    <section class="members" aria-labelledby="gym-share-members">
      <h3 id="gym-share-members" class="subtitle">{{ 'gyms.share.membersTitle' | translate }}</h3>
      <p data-testid="gym-share-members">
        @if (members(); as count) {
          {{ 'gyms.share.members' | translate: { count } }}
        } @else if (members() === 0) {
          {{ 'gyms.share.membersNone' | translate }}
        } @else {
          {{ 'gyms.share.membersOffline' | translate }}
        }
      </p>
    </section>

    @if (links().length > 0) {
      <section class="links" aria-labelledby="gym-share-links">
        <h3 id="gym-share-links" class="subtitle">{{ 'gyms.share.linksTitle' | translate }}</h3>
        <ul role="list" class="list">
          @for (link of links(); track link.id) {
            <li class="item" data-testid="gym-share-item" [attr.data-state]="state(link)">
              <span class="text">
                <span class="state">
                  {{ 'gyms.share.permissionValue.' + link.permission | translate }} ·
                  {{ 'gyms.share.state.' + state(link) | translate }}
                </span>
                <span class="meta">{{ meta(link) }}</span>
              </span>
              @if (state(link) === 'active' || state(link) === 'pending') {
                <button
                  gpButton="text"
                  type="button"
                  data-testid="gym-share-revoke"
                  (click)="revoke(link)"
                >
                  {{ 'gyms.share.revoke' | translate }}
                </button>
              }
            </li>
          }
        </ul>
      </section>
    }

    <button
      gpButton="secondary"
      type="button"
      gpOnlineOnly
      data-testid="gym-share-end"
      [disabled]="busy()"
      (click)="endAll()"
    >
      {{ 'gyms.share.endAll' | translate }}
    </button>
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-3);
    }

    .title {
      font: var(--gp-text-title-l);
      overflow-wrap: anywhere;
    }

    .subtitle {
      font: var(--gp-text-title-m);
    }

    .lead,
    .hint,
    .meta {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .form,
    .created,
    .members,
    .links {
      display: grid;
      gap: var(--gp-space-3);
    }

    .buttons {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
    }

    .list {
      display: grid;
      gap: var(--gp-space-2);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .item {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: var(--gp-space-3);
      min-height: var(--gp-touch-min);
      padding: var(--gp-space-2) var(--gp-space-3);
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface-alt);
    }

    .text {
      display: grid;
      gap: var(--gp-space-1);
      min-width: 0;
    }

    .state {
      font: var(--gp-text-body);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class HomegymShareSheet implements OnInit {
  protected readonly data = inject<HomegymShareData>(SHEET_DATA);
  private readonly shares = inject(HomegymShareService);
  private readonly translate = inject(TranslateService);
  private readonly format = inject(FormatService);
  private readonly toasts = inject(ToastService);
  private readonly confirmService = inject(ConfirmService);
  private readonly now = inject(LOCAL_NOW);
  private readonly view = inject(DOCUMENT).defaultView;
  private readonly connectivity = inject(ConnectivityService);
  protected readonly offline = this.connectivity.offline;

  protected readonly permission = signal<GymSharePermission>('view');
  protected readonly expiry = signal<string>('never');
  protected readonly busy = signal(false);
  protected readonly created = signal<string | null>(null);
  /** Anzahl der Mitnutzenden; `null` ohne Verbindung. */
  protected readonly members = signal<number | null>(null);
  protected readonly canShare = typeof this.view?.navigator.share === 'function';

  protected readonly permissionOptions = computed<SegmentOption[]>(() =>
    GYM_SHARE_PERMISSIONS.map((value) => ({
      value,
      label: this.text(`gyms.share.permissionValue.${value}`),
    })),
  );

  protected readonly expiryOptions = computed<SegmentOption[]>(() =>
    SHARE_EXPIRY_DAYS.map((days) => ({
      value: days === null ? 'never' : String(days),
      label:
        days === null
          ? this.text('gyms.share.expiryNever')
          : this.text('gyms.share.expiryDays', { days }),
    })),
  );

  protected readonly links = computed(() =>
    this.shares.links().filter((link) => link.gymId === this.data.gymId),
  );

  ngOnInit(): void {
    void this.loadMembers();
  }

  protected state(link: GymShareLink): string {
    return gymLinkState(link, this.now());
  }

  protected meta(link: GymShareLink): string {
    const parts: string[] = [];
    if (link.createdAt)
      parts.push(
        this.text('gyms.share.createdAt', { date: this.format.date(link.createdAt, 'year') }),
      );
    parts.push(
      link.expiresAt
        ? this.text('gyms.share.expiresAt', { date: this.format.date(link.expiresAt, 'year') })
        : this.text('gyms.share.noExpiry'),
    );
    return parts.join(' · ');
  }

  protected async create(): Promise<void> {
    if (this.busy()) return;
    this.busy.set(true);
    try {
      const value = this.expiry();
      const expiry = (value === 'never' ? null : Number(value)) as ShareExpiry;
      const { token } = await this.shares.create(this.data.gymId, {
        permission: this.permission(),
        expiry,
      });
      const link = gymShareUrl(this.view?.location.origin ?? '', token);
      this.created.set(link);
      if (this.canShare) await this.shareNative(link);
    } finally {
      this.busy.set(false);
    }
  }

  protected async shareNative(link: string): Promise<void> {
    try {
      await this.view?.navigator.share({
        title: this.data.name,
        text: this.text('gyms.share.shareText', { name: this.data.name }),
        url: link,
      });
    } catch {
      // Abgebrochen oder nicht erlaubt: Der Link steht weiter zum Kopieren da
    }
  }

  protected async copy(link: string): Promise<void> {
    try {
      await this.view?.navigator.clipboard.writeText(link);
      this.toasts.show(this.text('gyms.share.copied'));
    } catch {
      this.toasts.show(this.text('gyms.share.copyFailed'));
    }
  }

  protected async revoke(link: GymShareLink): Promise<void> {
    const confirmed = await this.confirmService.confirm({
      title: this.text('gyms.share.revokeTitle'),
      message: this.text('gyms.share.revokeMessage'),
      confirmLabel: this.text('gyms.share.revokeConfirm'),
      danger: true,
    });
    if (!confirmed) return;
    await this.shares.revoke(link.id);
    this.toasts.show(this.text('gyms.share.revoked'));
  }

  protected async endAll(): Promise<void> {
    const confirmed = await this.confirmService.confirm({
      title: this.text('gyms.share.endTitle'),
      message: this.text('gyms.share.endMessage'),
      confirmLabel: this.text('gyms.share.endConfirm'),
      danger: true,
    });
    if (!confirmed) return;
    this.busy.set(true);
    try {
      await this.shares.endAll(this.data.gymId);
      this.members.set(0);
      this.toasts.show(this.text('gyms.share.ended'));
    } catch {
      this.toasts.show(this.text('gyms.share.endFailed'));
    } finally {
      this.busy.set(false);
    }
  }

  private async loadMembers(): Promise<void> {
    if (this.connectivity.offline()) return;
    try {
      this.members.set(await this.shares.memberCount(this.data.gymId));
    } catch {
      this.members.set(null);
    }
  }

  private text(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
