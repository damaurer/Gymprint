import { HttpErrorResponse } from '@angular/common/http';
import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import { Button } from '../../shared/ui/button/button';
import { DataCell, DataTable } from '../../shared/ui/data-table/data-table';
import { Field, Input } from '../../shared/ui/form/field';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { ToastService } from '../../shared/ui/toast/toast.service';
import {
  AdminApi,
  type BillingMember,
  type BillingOverview,
  type BillingPassThroughChange,
} from './admin-api';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

interface BillingRow {
  readonly member: BillingMember;
  readonly person: string;
  readonly email: string;
  readonly costs: string;
  readonly status: string;
  readonly lastPaid: string;
  readonly open: string;
}

export interface BillingPassThroughData {
  readonly person: string;
  /** Zielzustand: `true` = weitergeben, `false` = Betreiber trägt. */
  readonly passThrough: boolean;
  /** Heute (`YYYY-MM-DD`) als Vorgabe. */
  readonly today: string;
}

/**
 * Kostenweitergabe für eine Person aussetzen oder wieder einschalten (#255, ADR 0112): ab welchem Tag und beim
 * Aussetzen, ob noch nicht gemeldeter Verbrauch davor verworfen wird.
 */
@Component({
  selector: 'gp-billing-pass-through-sheet',
  imports: [Button, Field, Input, TranslatePipe],
  template: `
    <form class="sheet" (submit)="$event.preventDefault(); save()">
      <h2 class="title">
        {{
          (data.passThrough ? 'admin.billing.resume.title' : 'admin.billing.suspend.title')
            | translate
        }}
      </h2>
      <p class="hint">
        {{
          (data.passThrough ? 'admin.billing.resume.hint' : 'admin.billing.suspend.hint')
            | translate: { person: data.person }
        }}
      </p>
      <gp-field [label]="'admin.billing.from' | translate">
        <input
          gpInput
          type="date"
          data-testid="billing-from"
          [value]="from()"
          (input)="from.set($any($event.target).value)"
        />
      </gp-field>
      @if (!data.passThrough) {
        <label class="check">
          <input
            type="checkbox"
            data-testid="billing-discard"
            [checked]="discard()"
            (change)="discard.set($any($event.target).checked)"
          />
          <span>{{ 'admin.billing.suspend.discard' | translate }}</span>
        </label>
      }
      <div class="buttons">
        <button gpButton type="submit" data-testid="billing-save">
          {{ 'admin.billing.save' | translate }}
        </button>
        <button gpButton="secondary" type="button" (click)="ref.close()">
          {{ 'admin.moderation.cancel' | translate }}
        </button>
      </div>
    </form>
  `,
  styleUrl: './admin-sheet.scss',
  styles: `
    .check {
      display: flex;
      gap: var(--gp-space-2);
      align-items: start;
      min-height: var(--gp-touch-min);
    }

    .check input {
      width: 1.25rem;
      height: 1.25rem;
      accent-color: var(--gp-color-action);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class BillingPassThroughSheet {
  protected readonly ref = inject<SheetRef<BillingPassThroughChange>>(SheetRef);
  protected readonly data = inject<BillingPassThroughData>(SHEET_DATA);
  protected readonly from = signal(this.data.today);
  protected readonly discard = signal(false);

  protected save(): void {
    this.ref.close({
      passThrough: this.data.passThrough,
      effectiveFrom: this.from() || null,
      discardPending: !this.data.passThrough && this.discard(),
    });
  }
}

/**
 * Abrechnung der KI-Kosten in der Administration (#255, ADR 0112): Stand der Abrechnung, je Mitglied ob die Kosten
 * weitergegeben werden oder der Betreiber sie trägt, Zahlungsstand (offene Rechnungen zuerst). Keine
 * Zahlungsmitteldaten; Änderungen stehen im Protokoll.
 */
@Component({
  selector: 'gp-admin-billing',
  imports: [Button, DataCell, DataTable, TranslatePipe],
  template: `
    <h3 id="billing-admin-title" class="detail-title">
      {{ 'admin.billing.title' | translate }}
    </h3>
    @if (failed()) {
      <p class="error" role="alert">{{ 'admin.loadFailed' | translate }}</p>
    } @else if (overview(); as current) {
      <p class="hint" data-testid="billing-admin-state">
        {{
          (!current.enabled
            ? 'admin.billing.disabled'
            : current.configured
              ? 'admin.billing.enabled'
              : 'admin.billing.notConfigured'
          ) | translate
        }}
        {{
          (current.passThroughDefault ? 'admin.billing.defaultOn' : 'admin.billing.defaultOff')
            | translate
        }}
      </p>
      @if (rows().length === 0) {
        <p class="hint">{{ 'admin.billing.empty' | translate }}</p>
      } @else {
        <gp-data-table
          [caption]="'admin.billing.title' | translate"
          [columns]="[
            { key: 'person', label: 'admin.billing.person' | translate },
            { key: 'email', label: 'admin.billing.email' | translate },
            { key: 'costs', label: 'admin.billing.costs' | translate },
            { key: 'status', label: 'admin.billing.status' | translate },
            { key: 'lastPaid', label: 'admin.billing.lastPaid' | translate },
            { key: 'open', label: 'admin.billing.open' | translate, numeric: true },
            { key: 'action', label: 'admin.billing.action' | translate },
          ]"
          [rows]="rows()"
          [rowKey]="key"
        >
          <ng-template gpCell="action" let-row>
            <button
              gpButton="secondary"
              type="button"
              data-testid="billing-toggle"
              [disabled]="busy()"
              (click)="change(row)"
            >
              {{
                (row.member.passThrough
                  ? 'admin.billing.suspend.action'
                  : 'admin.billing.resume.action'
                ) | translate
              }}
            </button>
          </ng-template>
        </gp-data-table>
      }
    }
  `,
  styleUrl: './admin-common.scss',
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-3);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { role: 'region', 'aria-labelledby': 'billing-admin-title' },
})
export class AdminBilling {
  private readonly api = inject(AdminApi);
  private readonly format = inject(FormatService);
  private readonly sheets = inject(SheetService);
  private readonly toasts = inject(ToastService);
  private readonly translate = inject(TranslateService);

  protected readonly overview = signal<BillingOverview | null>(null);
  protected readonly failed = signal(false);
  protected readonly busy = signal(false);
  protected readonly key = (row: BillingRow) => row.member.id;

  protected readonly rows = computed<BillingRow[]>(() => {
    const current = this.overview();
    if (!current) return [];
    return current.members.map((member) => ({
      member,
      person: member.displayName ?? '–',
      email: member.email ?? '–',
      costs: this.costs(member),
      status: this.t(`admin.billing.statusValue.${member.status}`),
      lastPaid:
        member.lastPaidAt && member.lastPaidCents !== null
          ? `${this.format.cents(member.lastPaidCents, current.currency)}, ${this.format.date(member.lastPaidAt, 'short')}`
          : '–',
      open: member.openCents > 0 ? this.format.cents(member.openCents, current.currency) : '–',
    }));
  });

  constructor() {
    void this.load();
  }

  protected async change(row: BillingRow): Promise<void> {
    const passThrough = !row.member.passThrough;
    const result = await this.sheets.open<BillingPassThroughChange, BillingPassThroughData>(
      BillingPassThroughSheet,
      {
        label: this.t(passThrough ? 'admin.billing.resume.title' : 'admin.billing.suspend.title'),
        data: { person: row.person, passThrough, today: localDay() },
      },
    ).result;
    if (!result || this.busy()) return;
    this.busy.set(true);
    try {
      await this.api.setBillingPassThrough(row.member.id, result);
      this.toasts.show(this.t('admin.billing.saved'));
    } catch (error) {
      const key =
        error instanceof HttpErrorResponse
          ? (error.error as { errorKey?: string } | null)?.errorKey
          : undefined;
      this.toasts.show(this.t(key?.startsWith('error.billing.') ? key : 'admin.billing.failed'));
    } finally {
      this.busy.set(false);
    }
    await this.load();
  }

  private costs(member: BillingMember): string {
    if (member.passThrough) return this.t('admin.billing.passThrough');
    if (member.passThroughFrom) {
      return this.t('admin.billing.operatorUntil', {
        date: this.format.date(member.passThroughFrom, 'short'),
      });
    }
    if (member.exemptSince) {
      return this.t('admin.billing.operatorSince', {
        date: this.format.date(member.exemptSince, 'short'),
      });
    }
    return this.t('admin.billing.operator');
  }

  private async load(): Promise<void> {
    try {
      this.overview.set(await this.api.billing());
      this.failed.set(false);
    } catch {
      this.failed.set(true);
    }
  }

  private t(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}

/** Heute in der Zeitzone des Geräts als `YYYY-MM-DD`. */
function localDay(): string {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`;
}
