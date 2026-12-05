import { HttpErrorResponse } from '@angular/common/http';
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  signal,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { map } from 'rxjs';

import { DatePipe, RelativeTimePipe } from '../../core/format/format.pipes';
import { FormatService } from '../../core/format/format.service';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { Field, Input } from '../../shared/ui/form/field';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { AdminApi, type KpiSection } from './admin-api';
import { AdminOverviewStore } from './admin-overview.store';
import { AdminPage } from './admin-page';
import {
  RivalCloseSheet,
  RivalExcludeSheet,
  type RivalExcludeData,
  type RivalExcludeResult,
} from './rival-report-sheets';
import {
  RivalAdminApi,
  type RivalExclusion,
  type RivalReport,
  type RivalReports,
  type RivalSettings,
} from './rival-admin-api';

type Translate = (key: string, params?: Record<string, unknown>) => string;

/** Überschrift einer Meldung: Anlass aus dem Melden (`rivals.report.reason.*`) oder die erkannte Auffälligkeit. */
export function reportTitle(report: Pick<RivalReport, 'reason' | 'source'>, t: Translate): string {
  return report.source === 'auto' || report.reason.startsWith('many_')
    ? t('admin.rivalReports.reason.' + report.reason)
    : t('rivals.report.reason.' + report.reason);
}

/**
 * Herkunft einer Meldung: „gemeldet von Mitglied 4 812“ oder die automatisch erkannte Zählung. Reaktionen zählt der
 * Nachtlauf über 24 Stunden gegen die Grenze je Stunde, Verbindungen gegen die Höchstzahl im Zeitraum.
 */
export function reportOrigin(
  report: Pick<RivalReport, 'reason' | 'source' | 'reporter' | 'count' | 'limit' | 'days'>,
  t: Translate,
  formatNumber: (value: number) => string,
): string {
  if (report.source === 'auto') {
    const params = {
      count: formatNumber(report.count ?? 0),
      limit: formatNumber(report.limit ?? 0),
      days: report.days,
    };
    if (report.reason === 'many_reactions') return t('admin.rivalReports.autoReactions', params);
    return t(
      report.days === 1 ? 'admin.rivalReports.autoOneDay' : 'admin.rivalReports.auto',
      params,
    );
  }
  return report.reporter == null
    ? t('admin.rivalReports.byDeleted')
    : t('admin.rivalReports.by', { number: formatNumber(report.reporter) });
}

/**
 * Kontrahenten-Meldungen (#121, FA-RIVAL-22, Benutzerhandbuch 12.5) ohne eigenes Artboard nach den Mustern der
 * Admin-Seiten (Klärung #23 Punkt 7, wie die Moderation): offene Meldungen mit Art, Herkunft und Zeitpunkt, Personen nur
 * als Nummer, nie mit Verlauf; Ausschließen (befristet oder dauerhaft) und Schließen mit Ergebnis; laufende
 * Ausschlüsse mit „Aufheben“; zuletzt geschlossene; darunter die Kennzahlen des Modus und die Höchstzahl der
 * Kontrahenten je Person. Alles nur online.
 */
@Component({
  selector: 'gp-admin-rival-reports',
  imports: [AdminPage, Button, Card, DatePipe, Field, Input, RelativeTimePipe, TranslatePipe],
  template: `
    <gp-admin-page
      [title]="'admin.rivalReports.title' | translate"
      [description]="'admin.rivalReports.description' | translate"
    >
      <button gpButton="secondary" type="button" gpAdminActions (click)="load()">
        {{ 'admin.refresh' | translate }}
      </button>

      @if (failed()) {
        <p class="error" role="alert">{{ 'admin.loadFailed' | translate }}</p>
      }

      <section class="section" aria-labelledby="rival-reports-open">
        <h3 id="rival-reports-open" class="section-title">
          {{ 'admin.rivalReports.openTitle' | translate: { count: reports().openCount } }}
        </h3>
        <ul class="list" role="list">
          @for (report of reports().open; track report.id) {
            <li>
              <gp-card
                class="entry"
                data-testid="rival-report"
                [class.focus]="focusId() === report.id"
                [attr.id]="'rival-report-' + report.id"
                [attr.tabindex]="focusId() === report.id ? -1 : null"
              >
                <h4 class="name">{{ title(report) }}</h4>
                <p class="meta">{{ origin(report) }} · {{ report.createdAt | gpRelative }}</p>
                @if (report.note) {
                  <blockquote class="quote">{{ report.note }}</blockquote>
                }
                <p class="meta" data-testid="rival-report-subject">{{ subjectText(report) }}</p>
                @if (report.ended) {
                  <p class="meta">{{ 'admin.rivalReports.ended' | translate }}</p>
                }
                <div class="buttons">
                  @if (!report.reported.excluded && report.reported.number !== null) {
                    <button
                      gpButton="danger"
                      type="button"
                      data-testid="rival-report-exclude"
                      [disabled]="busy()"
                      (click)="exclude(report)"
                    >
                      {{ 'admin.rivalReports.excludeAction' | translate }}
                    </button>
                  }
                  <button
                    gpButton="secondary"
                    type="button"
                    data-testid="rival-report-close"
                    [disabled]="busy()"
                    (click)="close(report)"
                  >
                    {{ 'admin.rivalReports.closeAction' | translate }}
                  </button>
                </div>
              </gp-card>
            </li>
          }
        </ul>
        @if (loaded() && reports().open.length === 0) {
          <p class="hint" role="status">{{ 'admin.rivalReports.none' | translate }}</p>
        }
      </section>

      <section class="section" aria-labelledby="rival-exclusions">
        <h3 id="rival-exclusions" class="section-title">
          {{ 'admin.rivalReports.exclusions' | translate }}
        </h3>
        <ul class="list" role="list">
          @for (entry of exclusions(); track entry.number) {
            <li class="row" data-testid="rival-exclusion">
              <span class="row-name">
                {{ member(entry.number) }}
                <span class="meta"> · {{ untilText(entry) }} · {{ entry.reason }} </span>
              </span>
              <button gpButton="secondary" type="button" [disabled]="busy()" (click)="lift(entry)">
                {{ 'admin.rivalReports.lift' | translate }}
              </button>
            </li>
          }
        </ul>
        @if (loaded() && exclusions().length === 0) {
          <p class="hint" role="status">{{ 'admin.rivalReports.noExclusions' | translate }}</p>
        }
      </section>

      @if (reports().done.length > 0) {
        <details class="section done">
          <summary class="section-title">{{ 'admin.rivalReports.doneTitle' | translate }}</summary>
          <ul class="list" role="list">
            @for (report of reports().done; track report.id) {
              <li class="row" data-testid="rival-report-done">
                <span class="row-name">
                  {{ title(report) }} · {{ member(report.reported.number) }}
                  <span class="meta">
                    · {{ report.resolvedAt ?? report.createdAt | gpDate: 'short' }} ·
                    {{ resultText(report) }}
                  </span>
                </span>
              </li>
            }
          </ul>
        </details>
      }

      <section class="section" aria-labelledby="rival-kpis">
        <h3 id="rival-kpis" class="section-title">{{ 'admin.rivalReports.kpis' | translate }}</h3>
        <p class="hint">{{ 'admin.rivalReports.kpisHint' | translate }}</p>
        @if (kpis(); as section) {
          <ul class="tiles" role="list">
            @for (tile of section.tiles; track tile.key) {
              <li>
                <gp-card class="tile">
                  <span class="label">{{ 'admin.kpis.tile.rivals.' + tile.key | translate }}</span>
                  <span class="value gp-num">{{
                    tile.value === null ? '–' : number(tile.value)
                  }}</span>
                </gp-card>
              </li>
            }
          </ul>
        }
        @if (settings(); as current) {
          <form class="max" novalidate (submit)="$event.preventDefault(); saveMax()">
            <gp-field
              [label]="'admin.rivalReports.maxRivals' | translate"
              [hint]="
                'admin.rivalReports.maxHint' | translate: { standard: current.defaultMaxRivals }
              "
              [error]="maxInvalid() ? ('admin.rivalReports.maxInvalid' | translate) : null"
            >
              <input
                gpInput
                type="number"
                inputmode="numeric"
                min="1"
                max="1000"
                data-testid="rival-max"
                [value]="maxDraft()"
                (input)="maxDraft.set($any($event.target).value)"
              />
            </gp-field>
            <button
              gpButton="primary"
              type="submit"
              data-testid="rival-max-save"
              [disabled]="busy() || Number(maxDraft()) === current.maxRivals"
            >
              {{ 'admin.rivalReports.maxSave' | translate }}
            </button>
          </form>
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

    .done summary {
      cursor: pointer;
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

    .entry.focus {
      box-shadow: 0 0 0 2px var(--gp-color-action);
    }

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
      font: var(--gp-text-title-m);
    }

    .meta {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .quote {
      margin: 0;
      padding-left: var(--gp-space-3);
      border-left: 2px solid var(--gp-color-outline);
      overflow-wrap: anywhere;
    }

    .buttons {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
      margin-top: var(--gp-space-2);
    }

    .tiles {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(10rem, 1fr));
      gap: var(--gp-space-3);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .tile {
      display: grid;
      gap: var(--gp-space-1);
    }

    .value {
      font: var(--gp-text-metric-m);
    }

    .max {
      display: flex;
      flex-wrap: wrap;
      align-items: end;
      gap: var(--gp-space-3);
      max-width: 520px;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AdminRivalReports {
  private readonly api = inject(RivalAdminApi);
  private readonly adminApi = inject(AdminApi);
  private readonly overview = inject(AdminOverviewStore);
  private readonly sheets = inject(SheetService);
  private readonly confirm = inject(ConfirmService);
  private readonly toasts = inject(ToastService);
  private readonly translate = inject(TranslateService);
  private readonly format = inject(FormatService);

  protected readonly Number = Number;
  protected readonly reports = signal<RivalReports>({ open: [], done: [], openCount: 0 });
  protected readonly exclusions = signal<RivalExclusion[]>([]);
  protected readonly settings = signal<RivalSettings | null>(null);
  protected readonly kpis = signal<KpiSection | null>(null);
  protected readonly maxDraft = signal('');
  protected readonly maxInvalid = signal(false);
  protected readonly loaded = signal(false);
  protected readonly failed = signal(false);
  protected readonly busy = signal(false);

  /** `?report=` aus „Ansehen“ in `AdminReaktionen`: die Meldung hervorheben und fokussieren. */
  protected readonly focusId = toSignal(
    inject(ActivatedRoute).queryParamMap.pipe(map((params) => params.get('report'))),
    { initialValue: null },
  );

  private readonly focusOpen = computed(() => {
    const id = this.focusId();
    return id && this.reports().open.some((report) => report.id === id) ? id : null;
  });

  constructor() {
    void this.load();
    effect(() => {
      const id = this.focusOpen();
      if (id) queueMicrotask(() => document.getElementById('rival-report-' + id)?.focus());
    });
  }

  protected async load(): Promise<void> {
    try {
      const [reports, exclusions, settings] = await Promise.all([
        this.api.reports(),
        this.api.exclusions(),
        this.api.settings(),
      ]);
      this.reports.set(reports);
      this.exclusions.set(exclusions);
      this.applySettings(settings);
      this.failed.set(false);
    } catch {
      this.failed.set(true);
    } finally {
      this.loaded.set(true);
    }
    try {
      this.kpis.set((await this.adminApi.kpis()).sections.find((s) => s.key === 'rivals') ?? null);
    } catch {
      this.kpis.set(null);
    }
  }

  protected title(report: RivalReport): string {
    return reportTitle(report, (key, params) => this.t(key, params));
  }

  /** „Mitglied 4.812“; nach der Kontolöschung der Person „Gelöschtes Konto“ (#122). */
  protected member(number: number | null): string {
    if (number === null) return this.t('admin.rivalReports.deletedMember');
    return this.t('admin.rivalReports.member', { number: this.format.number(number) });
  }

  protected number(value: number): string {
    return this.format.number(value);
  }

  protected origin(report: RivalReport): string {
    return reportOrigin(
      report,
      (key, params) => this.t(key, params),
      (value) => this.format.number(value),
    );
  }

  /** „Gemeldet: Mitglied 4.812 · 2 offene Meldungen · ausgeschlossen bis …“ */
  protected subjectText(report: RivalReport): string {
    const subject = report.reported;
    const parts = [
      this.t('admin.rivalReports.reported', { member: this.member(subject.number) }),
      subject.openReports === 1
        ? this.t('admin.rivalReports.openAboutOne')
        : this.t('admin.rivalReports.openAbout', { count: subject.openReports }),
    ];
    if (subject.excluded)
      parts.push(
        subject.excludedUntil
          ? this.t('admin.rivalReports.excludedUntil', {
              date: this.format.date(subject.excludedUntil, 'long'),
            })
          : this.t('admin.rivalReports.excludedPermanent'),
      );
    return parts.join(' · ');
  }

  /** Ergebnis der Administration oder, wenn die Kontolöschung die Meldung geschlossen hat, der Hinweis darauf. */
  protected resultText(report: RivalReport): string {
    if (report.closure === 'account_deleted')
      return this.t('admin.rivalReports.closedAccountDeleted');
    return report.result ?? '';
  }

  protected untilText(entry: RivalExclusion): string {
    return entry.until
      ? this.t('admin.moderation.until', { date: this.format.date(entry.until, 'long') })
      : this.t('admin.moderation.permanent');
  }

  protected async exclude(report: RivalReport): Promise<void> {
    if (report.reported.number === null) return;
    const result = await this.sheets.open<RivalExcludeResult, RivalExcludeData>(RivalExcludeSheet, {
      label: this.t('admin.rivalReports.exclude.title'),
      data: { number: this.format.number(report.reported.number) },
    }).result;
    if (!result) return;
    await this.run(async () => {
      await this.api.excludeReported(report.id, result.reason, result.until);
      this.toast('admin.rivalReports.exclude.done');
    });
  }

  protected async close(report: RivalReport): Promise<void> {
    const result = await this.sheets.open<string>(RivalCloseSheet, {
      label: this.t('admin.rivalReports.close.title'),
    }).result;
    if (!result) return;
    await this.run(async () => {
      await this.api.closeReport(report.id, result);
      this.toast('admin.rivalReports.close.done');
    });
  }

  protected async lift(entry: RivalExclusion): Promise<void> {
    const ok = await this.confirm.confirm({
      title: this.t('admin.rivalReports.liftTitle'),
      message: this.t('admin.rivalReports.liftMessage', { member: this.member(entry.number) }),
      confirmLabel: this.t('admin.rivalReports.lift'),
    });
    if (!ok) return;
    await this.run(async () => {
      await this.api.lift(entry.number);
      this.toast('admin.rivalReports.lifted');
    });
  }

  protected async saveMax(): Promise<void> {
    const current = this.settings();
    const value = Number(this.maxDraft());
    if (!current) return;
    if (!Number.isInteger(value) || value < 1 || value > 1000) {
      this.maxInvalid.set(true);
      return;
    }
    this.maxInvalid.set(false);
    this.busy.set(true);
    try {
      this.applySettings(await this.api.changeSettings(current.version, value));
      this.toast('admin.rivalReports.maxSaved');
    } catch (error) {
      if (error instanceof HttpErrorResponse && error.status === 400) this.maxInvalid.set(true);
      else this.toast('admin.rivalReports.failed');
      try {
        this.applySettings(await this.api.settings());
      } catch {
        // bleibt
      }
    } finally {
      this.busy.set(false);
    }
  }

  private applySettings(settings: RivalSettings): void {
    this.settings.set(settings);
    this.maxDraft.set(String(settings.maxRivals));
  }

  private async run(action: () => Promise<void>): Promise<void> {
    if (this.busy()) return;
    this.busy.set(true);
    try {
      await action();
    } catch (error) {
      const key =
        error instanceof HttpErrorResponse
          ? (error.error as { errorKey?: string } | null)?.errorKey
          : undefined;
      this.toasts.show(
        key?.startsWith('error.rival.') ? this.t(key) : this.t('admin.rivalReports.failed'),
      );
    } finally {
      this.busy.set(false);
    }
    await this.load();
    void this.overview.load();
  }

  private toast(key: string): void {
    this.toasts.show(this.t(key));
  }

  private t(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
