import { HttpErrorResponse } from '@angular/common/http';
import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { DatePipe, RelativeTimePipe } from '../../core/format/format.pipes';
import { FormatService } from '../../core/format/format.service';
import { changedFields, toGymChange } from '../../core/gyms/gym-history';
import { errorKeyOf } from '../../core/invitations/invitation';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { Field, Input } from '../../shared/ui/form/field';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { changeValueText } from '../gyms/gym-change-text';
import {
  AdminApi,
  type AdminGym,
  type ContributionBan,
  type ModerationAnomaly,
  type ModerationChange,
  type ModerationGym,
  type ModerationQueue,
  type ModerationReport,
  type ModerationSubject,
} from './admin-api';
import { AdminOverviewStore } from './admin-overview.store';
import { AdminPage } from './admin-page';
import {
  BanSheet,
  type BanSheetData,
  type BanSheetResult,
  GymPickSheet,
  type GymPickData,
} from './moderation-sheets';

/** Eine Zeile „Feld: vorher → nachher“ einer gemeldeten Änderung. */
export interface ChangeRow {
  readonly field: string;
  readonly before: string;
  readonly after: string;
}

/**
 * Moderation der Gym-Daten (#90, FA-ADM-07, FA-ADM-08, FA-GYM-15, FA-GYM-20, Benutzerhandbuch 12.2, ADR 0063):
 * gemeldete Änderungen mit Vorher und Nachher („Rückgängig machen“, „So lassen“), Auffälligkeiten, Gym sperren und
 * zusammenführen, Ausschlüsse auf Zeit. Personen nur als Pseudonym. Alles nur online.
 */
@Component({
  selector: 'gp-admin-moderation',
  imports: [AdminPage, Button, Card, DatePipe, Field, Input, RelativeTimePipe, TranslatePipe],
  template: `
    <gp-admin-page
      [title]="'admin.moderation.title' | translate"
      [description]="'admin.moderation.description' | translate"
    >
      <button gpButton="secondary" type="button" gpAdminActions (click)="load()">
        {{ 'admin.refresh' | translate }}
      </button>

      @if (failed()) {
        <p class="error" role="alert">{{ 'admin.loadFailed' | translate }}</p>
      }

      <section class="section" aria-labelledby="moderation-reports">
        <h3 id="moderation-reports" class="section-title">
          {{ 'admin.moderation.reports' | translate }}
        </h3>
        <ul class="list" role="list">
          @for (report of queue().reports; track report.id) {
            <li>
              <gp-card class="entry" data-testid="moderation-report">
                <div class="head">
                  <h4 class="name">{{ gymName(report.gym) }}</h4>
                  @if (report.gym.status === 'blocked') {
                    <span class="badge">{{ 'admin.moderation.blocked' | translate }}</span>
                  }
                </div>
                <p class="meta">
                  {{ 'gyms.report.reason.' + report.reason | translate }} ·
                  {{ report.createdAt | gpRelative }}
                </p>
                @if (report.text) {
                  <blockquote class="quote">{{ report.text }}</blockquote>
                }
                @if (report.change; as change) {
                  <p class="what">{{ changeTitle(change) }}</p>
                  @if (rows(change); as rows) {
                    @if (rows.length > 0) {
                      <table class="diff">
                        <caption class="visually-hidden">
                          {{
                            'admin.moderation.diff' | translate
                          }}
                        </caption>
                        <thead>
                          <tr>
                            <th scope="col">{{ 'admin.moderation.field' | translate }}</th>
                            <th scope="col">{{ 'admin.moderation.before' | translate }}</th>
                            <th scope="col">{{ 'admin.moderation.after' | translate }}</th>
                          </tr>
                        </thead>
                        <tbody>
                          @for (row of rows; track row.field) {
                            <tr>
                              <th scope="row">{{ row.field }}</th>
                              <td>{{ row.before }}</td>
                              <td>{{ row.after }}</td>
                            </tr>
                          }
                        </tbody>
                      </table>
                    }
                  }
                  @if (change.undone) {
                    <p class="meta">{{ 'admin.moderation.undone' | translate }}</p>
                  }
                } @else {
                  <p class="what">{{ 'admin.moderation.gymReported' | translate }}</p>
                }
                @if (report.subject; as subject) {
                  <p class="meta">{{ subjectText(subject) }}</p>
                }
                <div class="buttons">
                  @if (report.change; as change) {
                    @if (!change.undone && change.revertible) {
                      <button gpButton type="button" [disabled]="busy()" (click)="revert(report)">
                        {{ 'admin.moderation.revert' | translate }}
                      </button>
                    }
                  }
                  <button
                    gpButton="secondary"
                    type="button"
                    [disabled]="busy()"
                    (click)="keep(report)"
                  >
                    {{ 'admin.moderation.keep' | translate }}
                  </button>
                  @if (report.gym.status === 'active') {
                    <button
                      gpButton="secondary"
                      type="button"
                      [disabled]="busy()"
                      (click)="block(report.gym, true, report.id)"
                    >
                      {{ 'admin.moderation.block' | translate }}
                    </button>
                  }
                  @if (report.subject; as subject) {
                    @if (!subject.banned) {
                      <button
                        gpButton="danger"
                        type="button"
                        [disabled]="busy()"
                        (click)="ban(subject)"
                      >
                        {{ 'admin.moderation.banPerson' | translate }}
                      </button>
                    }
                  }
                </div>
              </gp-card>
            </li>
          }
        </ul>
        @if (loaded() && queue().reports.length === 0) {
          <p class="hint" role="status">{{ 'admin.moderation.noReports' | translate }}</p>
        }
      </section>

      <section class="section" aria-labelledby="moderation-anomalies">
        <h3 id="moderation-anomalies" class="section-title">
          {{ 'admin.moderation.anomalies' | translate }}
        </h3>
        <ul class="list" role="list">
          @for (anomaly of queue().anomalies; track anomaly.id) {
            <li>
              <gp-card class="entry" data-testid="moderation-anomaly">
                <h4 class="name">{{ anomalyText(anomaly) }}</h4>
                <p class="meta">
                  @if (anomaly.gym; as gym) {
                    {{ gymName(gym) }}
                    @if (anomaly.equipmentName) {
                      · {{ anomaly.equipmentName }}
                    }
                    ·
                  }
                  {{ anomaly.createdAt | gpRelative }}
                </p>
                @if (anomaly.subject; as subject) {
                  <p class="meta">{{ subjectText(subject) }}</p>
                }
                <div class="buttons">
                  <button
                    gpButton
                    type="button"
                    [disabled]="busy()"
                    (click)="closeAnomaly(anomaly, false)"
                  >
                    {{ 'admin.moderation.done' | translate }}
                  </button>
                  <button
                    gpButton="secondary"
                    type="button"
                    [disabled]="busy()"
                    (click)="closeAnomaly(anomaly, true)"
                  >
                    {{ 'admin.moderation.dismiss' | translate }}
                  </button>
                  @if (anomaly.subject; as subject) {
                    @if (!subject.banned) {
                      <button
                        gpButton="danger"
                        type="button"
                        [disabled]="busy()"
                        (click)="ban(subject)"
                      >
                        {{ 'admin.moderation.banPerson' | translate }}
                      </button>
                    }
                  }
                </div>
              </gp-card>
            </li>
          }
        </ul>
        @if (loaded() && queue().anomalies.length === 0) {
          <p class="hint" role="status">{{ 'admin.moderation.noAnomalies' | translate }}</p>
        }
      </section>

      <section class="section" aria-labelledby="moderation-gyms">
        <h3 id="moderation-gyms" class="section-title">
          {{ 'admin.moderation.gyms' | translate }}
        </h3>
        <div class="toolbar">
          <gp-field [label]="'admin.moderation.gymSearch' | translate">
            <input
              gpInput
              type="search"
              autocomplete="off"
              data-testid="moderation-gym-search"
              [value]="gymQuery()"
              (input)="searchGyms($any($event.target).value)"
            />
          </gp-field>
        </div>
        <ul class="list" role="list">
          @for (gym of gyms(); track gym.id) {
            <li class="row" data-testid="moderation-gym">
              <span class="row-name">
                {{ gymName(gym) }}
                @if (gym.status !== 'active') {
                  <span class="badge">{{
                    'admin.moderation.status.' + gym.status | translate
                  }}</span>
                }
              </span>
              @if (gym.status === 'active') {
                <button
                  gpButton="secondary"
                  type="button"
                  [disabled]="busy()"
                  (click)="block(gym, true)"
                >
                  {{ 'admin.moderation.block' | translate }}
                </button>
                <button gpButton="secondary" type="button" [disabled]="busy()" (click)="merge(gym)">
                  {{ 'admin.moderation.merge.action' | translate }}
                </button>
              } @else if (gym.status === 'blocked') {
                <button
                  gpButton="secondary"
                  type="button"
                  [disabled]="busy()"
                  (click)="block(gym, false)"
                >
                  {{ 'admin.moderation.unblock' | translate }}
                </button>
                <button gpButton="secondary" type="button" [disabled]="busy()" (click)="merge(gym)">
                  {{ 'admin.moderation.merge.action' | translate }}
                </button>
              }
            </li>
          }
        </ul>
      </section>

      <section class="section" aria-labelledby="moderation-bans">
        <h3 id="moderation-bans" class="section-title">
          {{ 'admin.moderation.bans' | translate }}
        </h3>
        <ul class="list" role="list">
          @for (entry of bans(); track entry.id) {
            <li class="row" data-testid="moderation-ban">
              <span class="row-name">
                {{ entry.pseudonym }}
                <span class="meta">
                  ·
                  @if (entry.until) {
                    {{
                      'admin.moderation.until' | translate: { date: (entry.until | gpDate: 'long') }
                    }}
                  } @else {
                    {{ 'admin.moderation.permanent' | translate }}
                  }
                  · {{ entry.reason }}
                </span>
              </span>
              <button gpButton="secondary" type="button" [disabled]="busy()" (click)="lift(entry)">
                {{ 'admin.moderation.lift' | translate }}
              </button>
            </li>
          }
        </ul>
        @if (loaded() && bans().length === 0) {
          <p class="hint" role="status">{{ 'admin.moderation.noBans' | translate }}</p>
        }
      </section>
    </gp-admin-page>
  `,
  styleUrl: './admin-common.scss',
  styles: `
    .section {
      display: grid;
      gap: var(--gp-space-3);
    }

    .section-title {
      font: var(--gp-text-title-m);
    }

    .list {
      display: grid;
      gap: var(--gp-space-3);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .entry {
      display: grid;
      gap: var(--gp-space-2);
    }

    .head,
    .row {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: var(--gp-space-2);
    }

    .row-name {
      flex: 1;
      min-width: 10rem;
    }

    .name {
      font: var(--gp-text-title-s);
    }

    .meta {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .badge {
      color: var(--gp-color-notice-text);
      font: var(--gp-text-label);
    }

    .quote {
      margin: 0;
      padding-left: var(--gp-space-3);
      border-left: 2px solid var(--gp-color-outline);
    }

    .diff {
      width: 100%;
      border-collapse: collapse;
      font: var(--gp-text-body-s);
    }

    .diff th,
    .diff td {
      padding: var(--gp-space-1) var(--gp-space-2);
      border-bottom: 1px solid var(--gp-color-outline);
      text-align: start;
      overflow-wrap: anywhere;
    }

    .visually-hidden {
      position: absolute;
      width: 1px;
      height: 1px;
      overflow: hidden;
      clip-path: inset(50%);
      white-space: nowrap;
    }

    .buttons {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
      margin-top: var(--gp-space-2);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AdminModeration {
  private readonly api = inject(AdminApi);
  private readonly overview = inject(AdminOverviewStore);
  private readonly sheets = inject(SheetService);
  private readonly confirm = inject(ConfirmService);
  private readonly toasts = inject(ToastService);
  private readonly translate = inject(TranslateService);
  private readonly format = inject(FormatService);

  protected readonly queue = signal<ModerationQueue>({ reports: [], anomalies: [] });
  protected readonly bans = signal<ContributionBan[]>([]);
  protected readonly gyms = signal<AdminGym[]>([]);
  protected readonly gymQuery = signal('');
  protected readonly loaded = signal(false);
  protected readonly failed = signal(false);
  protected readonly busy = signal(false);
  private gymRequest = 0;

  constructor() {
    void this.load();
  }

  protected gymName(gym: Pick<ModerationGym, 'name' | 'city'>): string {
    return gym.city ? `${gym.name} · ${gym.city}` : gym.name;
  }

  /** Art der Änderung und Gegenstand, z. B. „Gerät geändert: Beinpresse“. */
  protected changeTitle(change: ModerationChange): string {
    const kind = this.text(`gyms.history.kind.${change.kind}`);
    return change.equipmentName ? `${kind}: ${change.equipmentName}` : kind;
  }

  /** Vorher und Nachher je geändertem Feld (wie im Verlauf, `changedFields`). */
  protected rows(change: ModerationChange): ChangeRow[] {
    const parsed = toGymChange(change as unknown as Record<string, unknown>);
    return changedFields(parsed).map((field) => ({
      field: this.text(`gyms.history.field.${field}`),
      before: this.value(field, change.oldValue?.[field]),
      after: this.value(field, change.newValue?.[field]),
    }));
  }

  protected subjectText(subject: ModerationSubject): string {
    const parts = [
      this.text('admin.moderation.by', { pseudonym: subject.pseudonym }),
      this.text('admin.moderation.otherChanges', { count: subject.otherChanges }),
    ];
    if (subject.banned) {
      parts.push(
        subject.bannedUntil
          ? this.text('admin.moderation.bannedUntil', {
              date: this.format.date(subject.bannedUntil, 'long'),
            })
          : this.text('admin.moderation.bannedPermanent'),
      );
    }
    return parts.join(' · ');
  }

  protected anomalyText(anomaly: ModerationAnomaly): string {
    return this.text(`admin.moderation.anomaly.${anomaly.kind}`, anomaly.detail);
  }

  /** „Rückgängig machen“; hat sich der Wert seither geändert, nach Rückfrage mit `force`. */
  protected async revert(report: ModerationReport): Promise<void> {
    await this.run(async () => {
      try {
        await this.api.revertReport(report.id);
      } catch (error) {
        if (!(error instanceof HttpErrorResponse) || error.status !== 409) throw error;
        if ((error.error as { errorKey?: string } | null)?.errorKey !== 'error.gym.changeConflict')
          throw error;
        const ok = await this.confirm.confirm({
          title: this.text('admin.moderation.conflictTitle'),
          message: this.text('admin.moderation.conflictMessage'),
          confirmLabel: this.text('admin.moderation.revertAnyway'),
          danger: true,
        });
        if (!ok) return;
        await this.api.revertReport(report.id, true);
      }
      this.toast('admin.moderation.reverted');
    });
  }

  protected async keep(report: ModerationReport): Promise<void> {
    await this.run(async () => {
      await this.api.keepReport(report.id);
      this.toast('admin.moderation.kept');
    });
  }

  protected async closeAnomaly(anomaly: ModerationAnomaly, dismissed: boolean): Promise<void> {
    await this.run(async () => {
      await this.api.closeAnomaly(anomaly.id, dismissed);
      this.toast(dismissed ? 'admin.moderation.dismissed' : 'admin.moderation.closed');
    });
  }

  protected async block(gym: ModerationGym | AdminGym, blocked: boolean, reportId?: string) {
    if (blocked) {
      const ok = await this.confirm.confirm({
        title: this.text('admin.moderation.blockTitle'),
        message: this.text('admin.moderation.blockMessage', { name: gym.name }),
        confirmLabel: this.text('admin.moderation.block'),
        danger: true,
      });
      if (!ok) return;
    }
    await this.run(async () => {
      await this.api.blockGym(gym.id, blocked, reportId);
      this.toast(blocked ? 'admin.moderation.blockedDone' : 'admin.moderation.unblockedDone');
    });
  }

  protected async merge(source: AdminGym): Promise<void> {
    const target = await this.sheets.open<AdminGym, GymPickData>(GymPickSheet, {
      label: this.text('admin.moderation.merge.title'),
      data: { source },
    }).result;
    if (!target) return;
    const ok = await this.confirm.confirm({
      title: this.text('admin.moderation.merge.confirmTitle'),
      message: this.text('admin.moderation.merge.confirm', {
        source: source.name,
        target: target.name,
      }),
      confirmLabel: this.text('admin.moderation.merge.action'),
      danger: true,
    });
    if (!ok) return;
    await this.run(async () => {
      const result = await this.api.mergeGyms(source.id, target.id);
      this.toasts.show(
        this.text('admin.moderation.merge.done', {
          equipment: result.movedEquipment + result.combinedEquipment,
          references: result.reassigned,
        }),
      );
    });
  }

  protected async ban(subject: ModerationSubject): Promise<void> {
    const result = await this.sheets.open<BanSheetResult, BanSheetData>(BanSheet, {
      label: this.text('admin.moderation.ban.title'),
      data: { pseudonym: subject.pseudonym },
    }).result;
    if (!result) return;
    await this.run(async () => {
      await this.api.ban(subject.pseudonym, result.reason, result.until);
      this.toast('admin.moderation.ban.done');
    });
  }

  protected async lift(entry: ContributionBan): Promise<void> {
    await this.run(async () => {
      await this.api.liftBan(entry.id);
      this.toast('admin.moderation.lifted');
    });
  }

  protected async searchGyms(query: string): Promise<void> {
    this.gymQuery.set(query);
    const request = ++this.gymRequest;
    if (!query.trim()) {
      this.gyms.set([]);
      return;
    }
    const page = await this.api.searchGyms(query.trim()).catch(() => ({ items: [] }));
    if (request === this.gymRequest) this.gyms.set(page.items);
  }

  protected async load(): Promise<void> {
    try {
      const [queue, bans] = await Promise.all([this.api.moderation(), this.api.bans()]);
      this.queue.set(queue);
      this.bans.set(bans);
      this.failed.set(false);
    } catch {
      this.failed.set(true);
    } finally {
      this.loaded.set(true);
    }
  }

  /** Nach jeder Aktion: Liste, Gym-Suche und Zähler neu. */
  private async run(action: () => Promise<void>): Promise<void> {
    this.busy.set(true);
    try {
      await action();
    } catch (error) {
      this.toast(errorKeyOf(error, 'admin.moderation.failed'));
    } finally {
      await this.load();
      if (this.gymQuery().trim()) await this.searchGyms(this.gymQuery());
      void this.overview.load();
      this.busy.set(false);
    }
  }

  private value(field: string, raw: unknown): string {
    return changeValueText(field, raw, (key, params) => this.text(key, params), this.format);
  }

  private text(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }

  private toast(key: string): void {
    this.toasts.show(this.text(key));
  }
}
