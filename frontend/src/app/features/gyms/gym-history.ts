import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  input,
  signal,
  untracked,
} from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { FormatService } from '../../core/format/format.service';
import { canMaintainGym, isHomegym } from '../../core/gyms/gym';
import { GymStore } from '../../core/gyms/gym.service';
import {
  changedFields,
  dayOf,
  exerciseOf,
  type GymChange,
  groupByDay,
} from '../../core/gyms/gym-history';
import { GymHistoryStore, type RevertState } from '../../core/gyms/gym-history.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { PreferencesService } from '../../core/preferences/preferences.service';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { EmptyState } from '../../shared/ui/empty-state/empty-state';
import { Field, Input } from '../../shared/ui/form/field';
import { OnlineOnly } from '../../shared/ui/online-only/online-only';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { ToastService } from '../../shared/ui/toast/toast.service';
import {
  AbuseReportSheet,
  type AbuseReportData,
  type AbuseReportResult,
} from './abuse-report-sheet';

/** Felder mit Gewicht in kg (Text vom Server). */
const WEIGHT_FIELDS = new Set(['weightMin', 'weightMax', 'weightStep']);

/**
 * Bildschirm `GymVerlauf` (#88, FA-GYM-14, docs/04 §5.19): alle Änderungen eines Gyms nach Datum gruppiert, je Zeile
 * Uhrzeit, Art, alter und neuer Wert, „von einem Mitglied“ (nie ein Name), „Rückgängig“ und „Melden“; Filter nach Gerät.
 * Eigene Seite (`/gyms/:id/history`, über „Verlauf“ im Menü der Kopfzeile) oder auf dem Desktop dritte Spalte der
 * Gym-Seite (`embedded`). Offline aus der lokalen Tabelle; „Rückgängig“ geht über die Warteschlange und fragt nach,
 * wenn sich der Wert inzwischen erneut geändert hat.
 */
@Component({
  selector: 'gp-gym-history',
  imports: [Button, EmptyState, Field, Icon, Input, OnlineOnly, TranslatePipe],
  template: `
    <section class="history" data-testid="gym-history" [attr.aria-labelledby]="headingId">
      @if (embedded()) {
        <h3 class="label" [id]="headingId">{{ 'gyms.history.title' | translate }}</h3>
      } @else {
        <p class="eyebrow">{{ eyebrow() }}</p>
        <h2 class="title" [id]="headingId">{{ 'gyms.history.title' | translate }}</h2>
      }
      @if (offline()) {
        <p class="hint" role="note">{{ 'gyms.history.offline' | translate }}</p>
      }
      @if (devices().length > 0) {
        <gp-field [label]="'gyms.history.filter' | translate">
          <select
            gpInput
            data-testid="gym-history-filter"
            [value]="device() ?? ''"
            (change)="device.set($any($event.target).value || null)"
          >
            <option value="">{{ 'gyms.history.allDevices' | translate }}</option>
            @for (option of devices(); track option.id) {
              <option [value]="option.id">{{ option.name }}</option>
            }
          </select>
        </gp-field>
      }

      @for (group of groups(); track group.day) {
        <p class="day" role="heading" [attr.aria-level]="embedded() ? 4 : 3">
          {{ dayLabel(group.day) }}
        </p>
        <ul class="entries" role="list">
          @for (change of group.changes; track change.id) {
            <li class="entry" data-testid="gym-history-entry" [attr.data-kind]="change.kind">
              <p class="meta">
                {{ time(change) }} · {{ 'gyms.history.kind.' + change.kind | translate }}
              </p>
              <p class="what">{{ describe(change) }}</p>
              <p class="by">
                {{ 'gyms.history.byMember' | translate }}
                @if (change.revertsId) {
                  · {{ 'gyms.history.isRevert' | translate }}
                }
              </p>
              @if (change.undone) {
                <p class="state">{{ 'gyms.history.undone' | translate }}</p>
              } @else if (pending(change); as state) {
                @switch (state.kind) {
                  @case ('sending') {
                    <p class="state" role="status">{{ 'gyms.history.sending' | translate }}</p>
                  }
                  @case ('conflict') {
                    <div class="conflict" role="alert" data-testid="gym-history-conflict">
                      <p>{{ 'gyms.history.conflict' | translate }}</p>
                      @if (laterOf(state).length > 0) {
                        <ul class="later" role="list">
                          @for (later of laterOf(state); track later.id) {
                            <li>
                              {{ dayLabel(dayOfChange(later)) }}, {{ time(later) }}:
                              {{ describe(later) }}
                            </li>
                          }
                        </ul>
                      }
                      <div class="buttons">
                        <button
                          gpButton="secondary"
                          type="button"
                          (click)="resolve(state, 'local')"
                        >
                          {{ 'gyms.history.revertAnyway' | translate }}
                        </button>
                        <button gpButton="text" type="button" (click)="resolve(state, 'server')">
                          {{ 'gyms.history.keep' | translate }}
                        </button>
                      </div>
                    </div>
                  }
                  @case ('rejected') {
                    <div class="conflict" role="alert">
                      <p>{{ rejectedText(state) }}</p>
                      <button gpButton="text" type="button" (click)="resolve(state, 'server')">
                        {{ 'gyms.history.dismiss' | translate }}
                      </button>
                    </div>
                  }
                }
              }
              <div class="buttons">
                @if (canRevert(change)) {
                  <button
                    gpButton="secondary"
                    type="button"
                    data-testid="gym-history-revert"
                    (click)="revert(change)"
                  >
                    {{ 'gyms.history.revert' | translate }}
                  </button>
                }
                @if (!homegym()) {
                  <button
                    gpButton="icon"
                    type="button"
                    gpOnlineOnly
                    data-testid="gym-history-report"
                    [attr.aria-label]="
                      'gyms.history.reportOf' | translate: { what: reportName(change) }
                    "
                    (click)="report(change)"
                  >
                    <gp-icon name="flag" />
                  </button>
                }
              </div>
            </li>
          }
        </ul>
      } @empty {
        <gp-empty-state
          icon="swap"
          [title]="'gyms.history.emptyTitle' | translate"
          [text]="'gyms.history.empty' | translate"
        />
      }

      @if (next() && !device()) {
        <button
          gpButton="text"
          type="button"
          gpOnlineOnly
          data-testid="gym-history-more"
          (click)="more()"
        >
          {{ 'gyms.history.more' | translate }}
        </button>
      }
    </section>
  `,
  styles: `
    .history {
      display: grid;
      align-content: start;
      gap: var(--gp-space-3);
    }

    .eyebrow,
    .label {
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      color: var(--gp-color-text-muted);
    }

    .title {
      font: var(--gp-text-title-l);
    }

    .hint {
      color: var(--gp-color-text-secondary);
    }

    .day {
      margin-top: var(--gp-space-2);
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      color: var(--gp-color-text-secondary);
    }

    .entries {
      display: grid;
      gap: var(--gp-space-2);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .entry {
      display: grid;
      gap: var(--gp-space-1);
      padding: var(--gp-space-3);
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface-alt);
    }

    .meta,
    .by {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .what {
      overflow-wrap: anywhere;
    }

    .state {
      color: var(--gp-color-text-muted);
      font: var(--gp-text-body-s);
    }

    .conflict {
      display: grid;
      gap: var(--gp-space-2);
      color: var(--gp-color-notice-text);
    }

    .later {
      margin: 0;
      padding-inline-start: var(--gp-space-4);
      font: var(--gp-text-body-s);
    }

    .buttons {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: flex-end;
      gap: var(--gp-space-2);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class GymHistory {
  private readonly history = inject(GymHistoryStore);
  private readonly gyms = inject(GymStore);
  private readonly format = inject(FormatService);
  private readonly translate = inject(TranslateService);
  private readonly confirmService = inject(ConfirmService);
  private readonly sheets = inject(SheetService);
  private readonly toast = inject(ToastService);
  private readonly library = inject(ExerciseLibraryService);
  private readonly language = inject(PreferencesService).language;
  protected readonly offline = inject(ConnectivityService).offline;

  /** Routenparameter (eigene Seite). */
  readonly id = input<string>();
  /** Gym, wenn eingebettet (Desktop-Spalte der Gym-Seite). */
  readonly gymId = input<string>();
  /** Als Spalte der Gym-Seite: Überschrift `h3`, kein eigener Kopf. */
  readonly embedded = input(false, { transform: (value: boolean | undefined) => value ?? false });
  /** Pflege erlaubt (aktives Gym); sonst kein „Rückgängig“. */
  // Die Routenbindung setzt fehlende Eingaben auf `undefined`: dann gilt die Vorgabe
  readonly editable = input(true, { transform: (value: boolean | undefined) => value ?? true });

  protected readonly headingId = `gym-history-${Math.random().toString(36).slice(2, 8)}`;
  protected readonly device = signal<string | null>(null);
  protected readonly next = signal<string | null>(null);

  protected readonly target = computed(() => this.gymId() ?? this.id() ?? null);

  private readonly gym = computed(() => {
    const id = this.target();
    return id ? this.gyms.mirrored(id) : null;
  });

  /** Homegyms (#89): kein Melden; mit „Nur ansehen“ kein „Rückgängig“, auch auf der eigenen Seite. */
  protected readonly homegym = computed(() => {
    const gym = this.gym();
    return gym !== null && isHomegym(gym);
  });
  private readonly maintainable = computed(() => {
    const gym = this.gym();
    return gym === null || canMaintainGym(gym);
  });

  protected readonly eyebrow = computed(() => {
    const name = this.gym()?.name;
    return name ? this.text('gyms.history.eyebrowOf', { name }) : this.text('gyms.history.eyebrow');
  });

  private readonly all = computed(() => {
    const id = this.target();
    return id ? this.history.inGym(id) : [];
  });

  protected readonly devices = computed(() => {
    const byId = new Map<string, string>();
    for (const change of this.all())
      if (change.equipmentId && change.equipmentName && !byId.has(change.equipmentId))
        byId.set(change.equipmentId, change.equipmentName);
    return [...byId]
      .map(([id, name]) => ({ id, name }))
      .sort((a, b) => a.name.localeCompare(b.name));
  });

  protected readonly groups = computed(() => {
    const device = this.device();
    return groupByDay(
      device ? this.all().filter((change) => change.equipmentId === device) : this.all(),
    );
  });

  private readonly exerciseNames = computed(() => {
    const names = new Map<string, string>();
    const german = this.language() === 'de';
    for (const exercise of this.library.exercises() ?? [])
      names.set(exercise.id, (german ? exercise.nameDe : exercise.nameEn) || exercise.nameDe);
    return names;
  });

  /** Rückgängig, die beim letzten Blick noch in der Warteschlange standen. */
  private waiting = new Set<string>();

  constructor() {
    effect(() => {
      const id = this.target();
      if (id) untracked(() => void this.load(id));
    });
    // Ein übertragenes Rückgängig oder geänderte Stammdaten schreiben einen neuen Eintrag; gespiegelte Gyms bekommen
    // ihn über die Bereichsänderungen, alle anderen erst beim nächsten Laden. Deshalb danach die erste Seite neu holen.
    effect(() => {
      const pending = this.history.reverts();
      const version = this.gym()?.version;
      const id = this.target();
      const sent = [...this.waiting].some((key) => !pending.has(key));
      this.waiting = new Set(pending.keys());
      if (id && (sent || version !== this.seenVersion)) {
        const first = this.seenVersion === undefined && !sent;
        this.seenVersion = version;
        if (!first) untracked(() => void this.history.refresh(id).catch(() => null));
      }
    });
  }

  /** Version des Gyms beim letzten Laden (geänderte Stammdaten). */
  private seenVersion: number | undefined;

  protected pending(change: GymChange): RevertState | null {
    return this.history.reverts().get(change.id) ?? null;
  }

  protected canRevert(change: GymChange): boolean {
    return (
      this.editable() &&
      this.maintainable() &&
      change.revertible &&
      !change.undone &&
      !this.pending(change)
    );
  }

  protected laterOf(state: RevertState): readonly GymChange[] {
    return state.kind === 'conflict' ? state.later : [];
  }

  protected dayOfChange(change: GymChange): string {
    return dayOf(change.changedAt);
  }

  protected dayLabel(day: string): string {
    const today = dayOf(new Date().toISOString());
    const yesterday = dayOf(new Date(Date.now() - 86_400_000).toISOString());
    if (day === today) return this.text('gyms.history.today');
    if (day === yesterday) return this.text('gyms.history.yesterday');
    return this.format.date(`${day}T12:00:00`, 'short');
  }

  protected time(change: GymChange): string {
    return this.format.date(change.changedAt, 'time');
  }

  /** Was sich geändert hat, als ein Satz: Gegenstand und „alt → neu“ je Feld. */
  protected describe(change: GymChange): string {
    const subject = this.subject(change);
    const fields = changedFields(change).map((field) => {
      const before = this.value(field, change.oldValue?.[field]);
      const after = this.value(field, change.newValue?.[field]);
      const label = this.text(`gyms.history.field.${field}`);
      return this.text('gyms.history.fromTo', { field: label, from: before, to: after });
    });
    return [subject, fields.join(', ')].filter(Boolean).join(': ');
  }

  /** Name der Zeile für „Melden“: was sich geändert hat, ohne Werte die Art. */
  protected reportName(change: GymChange): string {
    return this.describe(change) || this.text(`gyms.history.kind.${change.kind}`);
  }

  protected async revert(change: GymChange): Promise<void> {
    const later = this.history.laterThan(change);
    let force = false;
    if (later.length > 0) {
      const confirmed = await this.confirmService.confirm({
        title: this.text('gyms.history.changedTitle'),
        message: this.text('gyms.history.changedMessage', {
          changes: later.map((item) => this.describe(item)).join('; '),
        }),
        confirmLabel: this.text('gyms.history.revertAnyway'),
        cancelLabel: this.text('gyms.history.keep'),
      });
      if (!confirmed) return;
      force = true;
    }
    await this.history.revert(change, force);
    this.toast.show(this.text('gyms.history.reverting'));
  }

  protected async resolve(state: RevertState, choice: 'local' | 'server'): Promise<void> {
    if (state.kind === 'sending') return;
    await this.history.resolve(state.conflictId, choice);
  }

  protected rejectedText(state: RevertState): string {
    const key = state.kind === 'rejected' ? state.errorKey : undefined;
    if (key && this.translate.instant(key) !== key) return this.text(key);
    return this.text('gyms.history.rejected');
  }

  protected async report(change: GymChange): Promise<void> {
    const result = await this.sheets.open<AbuseReportResult, AbuseReportData>(AbuseReportSheet, {
      label: this.text('gyms.report.titleChange'),
      data: { gymId: change.gymId, changeId: change.id },
    }).result;
    if (result === 'sent') this.toast.show(this.text('gyms.report.sent'));
    else if (result === 'failed') this.toast.show(this.text('gyms.report.failed'));
  }

  protected async more(): Promise<void> {
    const id = this.target();
    const before = this.next();
    if (!id || !before) return;
    const page = await this.history.refresh(id, before).catch(() => null);
    if (page) this.next.set(page.next);
  }

  private async load(id: string): Promise<void> {
    this.next.set(null);
    const page = await this.history.refresh(id).catch(() => null);
    if (page && id === this.target()) this.next.set(page.next);
  }

  private subject(change: GymChange): string {
    if (change.kind.startsWith('exercise-override')) {
      const exercise = exerciseOf(change);
      const name =
        (exercise && this.exerciseNames().get(exercise)) ?? this.text('gyms.history.exercise');
      return change.equipmentName ? `${name} (${change.equipmentName})` : name;
    }
    if (change.equipmentName) return change.equipmentName;
    if (change.kind.startsWith('gym-')) return this.gym()?.name ?? '';
    return '';
  }

  private value(field: string, raw: unknown): string {
    if (raw === undefined || raw === null || raw === '') {
      if (field === 'area') return this.text('gyms.equipment.noArea');
      if (field === 'kind') return this.text('gyms.history.override.none');
      return '–';
    }
    if (WEIGHT_FIELDS.has(field) && !Number.isNaN(Number(raw)))
      return this.format.weight(Number(raw));
    if (field === 'quantity') return this.text('gyms.equipment.quantity', { count: raw });
    if (field === 'status') return this.text(`gyms.equipment.status.${String(raw)}`);
    if (field === 'kind') return this.text(`gyms.history.override.${String(raw)}`);
    if (field === 'typeId') return this.text(`gyms.type.${String(raw)}`);
    if (field === 'weightKind') return this.text(`gyms.weightKind.${String(raw)}`);
    return String(raw);
  }

  private text(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
