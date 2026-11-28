import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { calendarDate } from '../home/home';
import { FormatService } from '../../core/format/format.service';
import { planMinutes } from '../../core/plans/plan-duration';
import { dateInWeek, manualLimit, manualTriggersLeft } from '../../core/program/program';
import { type ProgramDayView, ProgramService } from '../../core/program/program.service';
import type { ScheduleCell, ScheduleState } from '../../core/program/schedule';
import { primaryEntry } from '../../core/program/schedule';
import { PreferencesService } from '../../core/preferences/preferences.service';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { EmptyState } from '../../shared/ui/empty-state/empty-state';
import { Switch } from '../../shared/ui/form/switch';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { Skeleton } from '../../shared/ui/skeleton/skeleton';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { type MoveChoice, type MoveSheetData, ProgramMoveSheet } from './move-sheet';
import { ProposalRequestFlow } from './proposal-flow';
import { ProgramProposalPanel } from './proposal-panel';
import { OnlineOnly } from '../../shared/ui/online-only/online-only';

/** Ein Tag der Wochenleiste: Zustand als Form und Text, nie nur über Farbe (FA-DAY-06). */
interface StripDay {
  readonly date: string;
  readonly short: string;
  readonly number: string;
  readonly state: ScheduleState | null;
  readonly today: boolean;
  /** Trainingstag, der hier geplant ist (zum Verschieben per Gedrückthalten) */
  readonly dayId: string | null;
  readonly label: string;
}

/** So lange gedrückt halten, bis das Verschieben aufgeht. */
export const LONG_PRESS_MS = 500;

/**
 * Bildschirm `Programm` (#106, docs/04 §5.15, Artboard `Programm`): Name, Version mit Gültigkeit und Erklärung
 * („Mehr lesen“), Wochenleiste Mo bis So mit erledigt, geplant, verschoben, ausgelassen und heute, Tageskarten mit
 * „Heute fällig“ und Start, Verschieben (Gedrückthalten in der Leiste oder Schaltfläche an der Karte) nur für diese
 * Woche oder dauerhaft, Aktualisierung mit „Automatisch nach Leistung“. Alles aus der lokalen Kopie, also auch
 * offline; Tablet zwei, Desktop drei Spalten. Ohne Programm der Leerzustand mit „Programm erstellen lassen“.
 */
@Component({
  selector: 'gp-program',
  imports: [
    Button,
    Card,
    EmptyState,
    Icon,
    OnlineOnly,
    ProgramProposalPanel,
    RouterLink,
    Skeleton,
    Switch,
    TranslatePipe,
  ],
  templateUrl: './program.html',
  styleUrl: './program.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Program {
  private readonly programs = inject(ProgramService);
  private readonly format = inject(FormatService);
  private readonly translate = inject(TranslateService);
  private readonly sheets = inject(SheetService);
  private readonly toasts = inject(ToastService);
  private readonly preferences = inject(PreferencesService);

  private readonly flow = inject(ProposalRequestFlow);

  protected readonly active = this.programs.active;
  protected readonly proposal = this.programs.proposal;
  protected readonly expanded = signal(false);
  private pressTimer: ReturnType<typeof setTimeout> | null = null;

  protected readonly validFrom = computed(() => {
    const version = this.active()?.version;
    return version?.validFrom ? this.format.date(calendarDate(version.validFrom), 'short') : '';
  });

  protected readonly strip = computed<StripDay[]>(() => {
    const active = this.active();
    if (!active) return [];
    const labels = new Map(active.days.map((day) => [day.id, day.label]));
    return active.week.days.map((cell) => {
      const entry = primaryEntry(cell);
      const date = calendarDate(cell.date);
      const planned = cell.entries.find((e) => e.state === 'planned' && e.dayId)?.dayId ?? null;
      return {
        date: cell.date,
        short: this.format.date(date, 'weekday'),
        number: this.format.date(date, 'day'),
        state: entry?.state ?? null,
        today: cell.date === active.week.today,
        dayId: planned,
        label: this.cellLabel(cell, labels),
      };
    });
  });

  protected readonly done = computed(() => this.active()?.week.sessionCount ?? 0);

  /** Höchstzahl je Tag aus der Administration (#110), sonst der Standard. */
  protected readonly limit = computed(() => manualLimit(this.active()?.settings ?? null));

  /** Noch mögliche Anforderungen heute (FA-PROG-07a, Zähler des Servers aus dem Spiegel). */
  protected readonly triggersLeft = computed(() => {
    const active = this.active();
    return active ? manualTriggersLeft(active.settings, active.week.today) : this.limit();
  });

  /** Warum „Jetzt aktualisieren“ gesperrt ist: Grenze erreicht (bis Mitternacht) oder ein Vorschlag entsteht. */
  protected readonly updateBlocked = computed<'limit' | 'running' | null>(() => {
    if (this.proposal()?.status === 'generating' || this.flow.busy()) return 'running';
    if (this.triggersLeft() <= 0) return 'limit';
    return null;
  });

  /** Signale der letzten Entscheidung als Text (#109). */
  protected readonly signalText = computed(() =>
    (this.active()?.settings?.lastDecisionSignals ?? [])
      .filter((key) => key !== 'low_acceptance')
      .map((key) => this.t(`program.update.signal.${key}`))
      .join(', '),
  );

  protected readonly decidedAt = computed(() => {
    const at = this.active()?.settings?.lastDecisionAt;
    return at ? this.format.date(new Date(at), 'short') : '';
  });

  protected minutes(day: ProgramDayView): number {
    return day.plan ? planMinutes(day.plan) : 0;
  }

  /** Wochentag bzw. Datum der Karte: verschoben zeigt den neuen Tag. */
  protected when(day: ProgramDayView): string {
    if (day.skipped) return this.t('program.day.skipped');
    if (day.plannedDate) return this.format.date(calendarDate(day.plannedDate), 'long');
    return this.t('program.day.noWeekday');
  }

  /** „Jetzt aktualisieren“ (#107): neuer Vorschlag für das aktive Programm, zählt zur Grenze je Tag. */
  protected updateNow(): Promise<boolean> {
    if (this.updateBlocked() !== null) return Promise.resolve(false);
    return this.flow.start('manual');
  }

  protected setAuto(value: boolean): void {
    void this.programs.setAutoUpdate(value);
  }

  // --- Verschieben ---

  protected pressStart(day: StripDay): void {
    this.pressEnd();
    if (!day.dayId) return;
    const id = day.dayId;
    this.pressTimer = setTimeout(() => {
      this.pressTimer = null;
      void this.move(id);
    }, LONG_PRESS_MS);
  }

  protected pressEnd(): void {
    if (this.pressTimer) clearTimeout(this.pressTimer);
    this.pressTimer = null;
  }

  async move(dayId: string): Promise<void> {
    const active = this.active();
    const day = active?.days.find((d) => d.id === dayId);
    if (!active || !day) return;
    const weekStart = active.week.weekStart;
    const original =
      day.weekday === null
        ? null
        : dateInWeek(weekStart, day.weekday, this.preferences.weekStart());
    const occupants = new Map<string, string>();
    for (const other of active.days)
      if (other.id !== dayId && other.plannedDate) occupants.set(other.plannedDate, other.label);
    const data: MoveSheetData = {
      label: day.label,
      current: day.plannedDate,
      original,
      skipped: day.skipped,
      targets: active.week.days.map((cell) => ({
        date: cell.date,
        short: this.format.date(calendarDate(cell.date), 'weekday'),
        occupant: occupants.get(cell.date) ?? null,
      })),
    };
    const choice = await this.sheets.open<MoveChoice, MoveSheetData>(ProgramMoveSheet, {
      label: this.t('program.move.title', { label: day.label }),
      data,
    }).result;
    if (!choice) return;
    switch (choice.action) {
      case 'week':
        await this.programs.moveThisWeek(dayId, choice.target);
        this.toasts.show(this.t('program.move.done'));
        break;
      case 'forever':
        await this.programs.moveForever(dayId, choice.target);
        this.toasts.show(this.t('program.move.done'));
        break;
      case 'skip':
        await this.programs.skipThisWeek(dayId, true);
        this.toasts.show(this.t('program.move.skippedToast'));
        break;
      case 'unskip':
        await this.programs.skipThisWeek(dayId, false);
        break;
      case 'reset':
        if (original) await this.programs.moveThisWeek(dayId, original);
        break;
    }
  }

  private cellLabel(cell: ScheduleCell, labels: Map<string, string>): string {
    const date = this.format.date(calendarDate(cell.date), 'long');
    if (cell.entries.length === 0) return this.t('program.week.dayRest', { date });
    const entries = cell.entries
      .map((entry) => {
        const state = this.t(`program.week.state.${entry.state}`);
        return entry.dayId ? `${labels.get(entry.dayId) ?? ''} ${state}`.trim() : state;
      })
      .join(', ');
    return this.t('program.week.day', { date, entries });
  }

  private t(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
