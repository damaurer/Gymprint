import { DOCUMENT } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { LOCAL_NOW } from '../../core/offline/local-store.service';
import {
  SHARE_EXPIRY_DAYS,
  SHARE_NOTE_MAX,
  type ShareExpiry,
  type SharedPlanLink,
  linkState,
  shareUrl,
} from '../../core/plans/shared-plan';
import { SharedPlanService } from '../../core/plans/shared-plan.service';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { Field, Input } from '../../shared/ui/form/field';
import { Segmented, type SegmentOption } from '../../shared/ui/form/segmented';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { SHEET_DATA } from '../../shared/ui/sheet/sheet-ref';

export interface ShareSheetData {
  readonly planId: string;
  readonly name: string;
}

/**
 * Plan teilen (#62, FA-PLAN-08) aus dem `PlanMenue`: Ablauf (nie, 7 oder 30 Tage) und optionaler Hinweis, dann der
 * Link über das Teilen-Menü des Geräts (Web Share API) oder „Link kopieren“. Geht auch offline; der Link funktioniert
 * für andere nach dem Abgleich. Darunter die eigenen Links des Plans mit Zustand und „Widerrufen“.
 */
@Component({
  selector: 'gp-share-sheet',
  imports: [Button, Field, Icon, Input, Segmented, TranslatePipe],
  template: `
    <h2 class="title">{{ 'plans.share.title' | translate }}</h2>
    <p class="lead">{{ 'plans.share.lead' | translate: { name: data.name } }}</p>

    @if (created(); as link) {
      <section class="created" aria-labelledby="share-created">
        <h3 id="share-created" class="subtitle">{{ 'plans.share.createdTitle' | translate }}</h3>
        <gp-field [label]="'plans.share.link' | translate">
          <input
            gpInput
            type="url"
            readonly
            data-testid="share-link"
            [value]="link"
            (focus)="$any($event.target).select()"
          />
        </gp-field>
        <div class="buttons">
          @if (canShare) {
            <button gpButton type="button" data-testid="share-native" (click)="shareNative(link)">
              <gp-icon name="share" />
              {{ 'plans.share.native' | translate }}
            </button>
          }
          <button
            [gpButton]="canShare ? 'secondary' : 'primary'"
            type="button"
            data-testid="share-copy"
            (click)="copy(link)"
          >
            <gp-icon name="copy" />
            {{ 'plans.share.copy' | translate }}
          </button>
        </div>
        <p class="hint" role="status">
          {{ (offline() ? 'plans.share.offlineHint' : 'plans.share.onceHint') | translate }}
        </p>
      </section>
    } @else {
      <form class="form" (submit)="$event.preventDefault(); create()">
        <gp-segmented
          data-testid="share-expiry"
          [label]="'plans.share.expiry' | translate"
          [options]="expiryOptions()"
          [value]="expiry()"
          (valueChange)="expiry.set($event ?? 'never')"
        />
        <gp-field
          [label]="'plans.share.note' | translate"
          [hint]="'plans.share.noteHint' | translate"
        >
          <textarea
            gpInput
            rows="2"
            data-testid="share-note"
            [attr.maxlength]="noteMax"
            [value]="note()"
            (input)="note.set($any($event.target).value)"
          ></textarea>
        </gp-field>
        <button gpButton type="submit" data-testid="share-create" [disabled]="busy()">
          <gp-icon name="share" />
          {{ 'plans.share.create' | translate }}
        </button>
      </form>
    }

    @if (links().length > 0) {
      <section class="links" aria-labelledby="share-links">
        <h3 id="share-links" class="subtitle">{{ 'plans.share.linksTitle' | translate }}</h3>
        <ul role="list" class="list">
          @for (link of links(); track link.id) {
            <li class="item" data-testid="share-item" [attr.data-state]="state(link)">
              <span class="text">
                <span class="state">{{ 'plans.share.state.' + state(link) | translate }}</span>
                <span class="meta">{{ meta(link) }}</span>
                @if (link.note) {
                  <span class="meta note">„{{ link.note }}“</span>
                }
              </span>
              @if (state(link) === 'active' || state(link) === 'pending') {
                <button
                  gpButton="text"
                  type="button"
                  data-testid="share-revoke"
                  (click)="revoke(link)"
                >
                  {{ 'plans.share.revoke' | translate }}
                </button>
              }
            </li>
          }
        </ul>
      </section>
    }
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-3);
    }

    .title {
      font: var(--gp-text-title-l);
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

    .note {
      overflow-wrap: anywhere;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ShareSheet {
  protected readonly data = inject<ShareSheetData>(SHEET_DATA);
  private readonly shares = inject(SharedPlanService);
  private readonly translate = inject(TranslateService);
  private readonly format = inject(FormatService);
  private readonly toasts = inject(ToastService);
  private readonly confirmService = inject(ConfirmService);
  private readonly now = inject(LOCAL_NOW);
  private readonly view = inject(DOCUMENT).defaultView;
  protected readonly offline = inject(ConnectivityService).offline;

  protected readonly noteMax = SHARE_NOTE_MAX;
  protected readonly expiry = signal<string>('never');
  protected readonly note = signal('');
  protected readonly busy = signal(false);
  protected readonly created = signal<string | null>(null);
  protected readonly canShare = typeof this.view?.navigator.share === 'function';

  protected readonly expiryOptions = computed<SegmentOption[]>(() =>
    SHARE_EXPIRY_DAYS.map((days) => ({
      value: days === null ? 'never' : String(days),
      label:
        days === null
          ? this.text('plans.share.expiryNever')
          : this.text('plans.share.expiryDays', { days }),
    })),
  );

  protected readonly links = computed(() =>
    (this.shares.links() ?? []).filter((link) => link.planId === this.data.planId),
  );

  protected state(link: SharedPlanLink): string {
    return linkState(link, this.now());
  }

  protected meta(link: SharedPlanLink): string {
    const parts: string[] = [];
    if (link.createdAt)
      parts.push(
        this.text('plans.share.createdAt', { date: this.format.date(link.createdAt, 'year') }),
      );
    parts.push(
      link.expiresAt
        ? this.text('plans.share.expiresAt', { date: this.format.date(link.expiresAt, 'year') })
        : this.text('plans.share.noExpiry'),
    );
    return parts.join(' · ');
  }

  protected async create(): Promise<void> {
    if (this.busy()) return;
    this.busy.set(true);
    try {
      const value = this.expiry();
      const expiry = (value === 'never' ? null : Number(value)) as ShareExpiry;
      const { token } = await this.shares.create(this.data.planId, { expiry, note: this.note() });
      const link = shareUrl(this.view?.location.origin ?? '', token);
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
        text: this.text('plans.share.shareText', { name: this.data.name }),
        url: link,
      });
    } catch {
      // Abgebrochen oder nicht erlaubt: Der Link steht weiter zum Kopieren da
    }
  }

  protected async copy(link: string): Promise<void> {
    try {
      await this.view?.navigator.clipboard.writeText(link);
      this.toasts.show(this.text('plans.share.copied'));
    } catch {
      this.toasts.show(this.text('plans.share.copyFailed'));
    }
  }

  protected async revoke(link: SharedPlanLink): Promise<void> {
    const confirmed = await this.confirmService.confirm({
      title: this.text('plans.share.revokeTitle'),
      message: this.text('plans.share.revokeMessage'),
      confirmLabel: this.text('plans.share.revokeConfirm'),
      danger: true,
    });
    if (!confirmed) return;
    await this.shares.revoke(link.id);
    this.toasts.show(this.text('plans.share.revoked'));
  }

  private text(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
