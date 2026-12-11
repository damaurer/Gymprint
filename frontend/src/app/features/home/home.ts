import { BreakpointObserver } from '@angular/cdk/layout';
import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  OnInit,
  computed,
  effect,
  inject,
  viewChild,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { map } from 'rxjs';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { AccountService } from '../../core/auth/account.service';
import { type DashboardDay, dayString, localDay } from '../../core/dashboard/dashboard';
import {
  DashboardService,
  type RecentSession,
  deviceZone,
} from '../../core/dashboard/dashboard.service';
import { FormatService } from '../../core/format/format.service';
import { CurrentGymService } from '../../core/gyms/current-gym.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import type { Plan } from '../../core/plans/plan';
import { planMinutes } from '../../core/plans/plan-duration';
import { OtherGymCard } from '../program/other-gym-card';
import { RivalCard } from '../rivals/rival-card';
import { ProgramService } from '../../core/program/program.service';
import { ProgramProposalPanel } from '../program/proposal-panel';
import { primaryEntry } from '../../core/program/schedule';
import { WorkoutService } from '../../core/workout/workout.service';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { Skeleton } from '../../shared/ui/skeleton/skeleton';
import { GymChip } from '../gym-choice/gym-chip';
import { NutritionToday } from './nutrition-today';
import { OnboardingInvite, onboardingInviteVisible } from '../onboarding/onboarding-invite';

/** Vor 11 Uhr „Guten Morgen“, vor 18 Uhr „Hallo“, danach „Guten Abend“. */
export function greetingKey(now: Date): string {
  const hour = now.getHours();
  if (hour < 11) return 'home.greeting.morning';
  if (hour < 18) return 'home.greeting.day';
  return 'home.greeting.evening';
}

/**
 * Kalendertag „2026-11-23“ als Zeitpunkt am lokalen Mittag, damit `Intl` (Gerätezeitzone) genau diesen Tag zeigt. Mittag
 * UTC verrutscht ab UTC+12 (z. B. Neuseeland im Sommer) und ab UTC-12 auf den Nachbartag.
 */
export function calendarDate(date: string): Date {
  const [year, month, day] = date.split('-').map(Number);
  return new Date(year!, month! - 1, day!, 12);
}

/** Ein Balken der Woche: Höhe nach Trainingszeit des Tages im Verhältnis zum längsten Tag. */
interface Bar {
  readonly day: DashboardDay;
  readonly label: string;
  readonly long: string;
  readonly percent: number;
  readonly today: boolean;
  readonly future: boolean;
  /** Zustand des Programms an diesem Tag (#106); `null` ohne Programm oder ohne Trainingstag. */
  readonly planned: string | null;
}

/**
 * Dashboard `Main` (#76, docs/04 §5.3, FA-DASH-01 bis 08): Begrüßung mit Datum und Status, Volumen der Woche mit Dauer
 * und Sätzen (Klärung #23 Punkt 9, Ausdauer getrennt nach FR-25), Wochen-Streak mit den Tagen der Woche (Punkt 10),
 * laufendes Training, Schnellstart mit vorgeladenen Gewichten, „Meine Pläne“ und die letzten Einheiten. Rechnet aus der
 * lokalen Kopie (`DashboardService`), steht also offline. Gym-Chip (#86) mit Gym-Auswahl. „Heute fällig“ (#106) zeigt mit Programm den
 * fälligen Trainingstag im Schnellstart; Plätze für Planvorschlag bzw. Programm (#108), Kontrahenten (#120) sind im Aufbau vorgesehen; auf dem Desktop
 * zeigt `gp-nutrition-today` die Ernährung des Tages (#93).
 *
 * Smartphone eine Spalte; ab Stufe L (`MainTablet`) zwei, ab XL (`Desktop`) drei Spalten. Neue Konten ohne Plan und
 * ohne Training sehen den Leerzustand `DashboardLeer` (FA-DASH-08).
 */
@Component({
  selector: 'gp-home',
  imports: [
    OtherGymCard,
    RivalCard,
    Button,
    Card,
    GymChip,
    Icon,
    NutritionToday,
    OnboardingInvite,
    ProgramProposalPanel,
    RouterLink,
    Skeleton,
    TranslatePipe,
  ],
  templateUrl: './home.html',
  styleUrl: './home.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Home implements OnInit {
  protected readonly accountService = inject(AccountService);
  protected readonly dashboard = inject(DashboardService);
  protected readonly format = inject(FormatService);
  private readonly translate = inject(TranslateService);
  private readonly connectivity = inject(ConnectivityService);
  private readonly workouts = inject(WorkoutService);
  protected readonly currentGym = inject(CurrentGymService);
  private readonly program = inject(ProgramService);

  /** Programmkarte ohne Programm (#76, #107): „Programm erstellen lassen“ bzw. Stand des Vorschlags. */
  protected readonly withoutProgram = computed(() => this.program.active() === null);
  protected readonly openProposal = this.program.openProposal;
  private readonly inviteVisible = onboardingInviteVisible();
  /**
   * Noch kein Plan und kein Programm: der KI-Fragebogen ist der empfohlene Einstieg (Einladung statt „Ersten Plan
   * erstellen“); den eigenen Plan gibt es daneben als zweiten Weg.
   */
  protected readonly invite = computed(() => this.inviteVisible() && this.suggested() === null);

  protected readonly view = this.dashboard.view;
  protected readonly suggested = this.dashboard.suggested;
  protected readonly offline = this.connectivity.offline;
  protected readonly active = this.workouts.active;

  /**
   * „Heute fällig“ bzw. „Nächster Trainingstag“ (#106, FR-27): der fällige Tag des Programms mit Plan; `weekDone`, wenn
   * alle Trainingstage der Woche erledigt sind. `null` ohne Programm (dann gilt der Schnellstart wie bisher).
   */
  protected readonly due = computed(() => {
    const program = this.program.active();
    if (!program) return null;
    const day = program.dueDay;
    if (!day) return { weekDone: program.week.weekComplete, day: null, title: '', variant: null };
    // Startet der Schnellstart einen anderen Plan (Plan des Tags archiviert oder leer), gilt er nicht als dieser Tag
    if (this.suggested()?.id !== day.planId)
      return { weekDone: false, day: null, title: '', variant: null };
    const title =
      day.plannedDate === program.week.today
        ? 'home.due.today'
        : day.plannedDate === null
          ? 'home.due.unplanned'
          : 'home.due.next';
    const variant = day.planId ? this.program.todayVariant(day.planId) : null;
    return { weekDone: false, day, title, variant };
  });

  /** Zustand des Programms je Tag der Woche (geplant, verschoben, ausgelassen) für die Wochenleiste. */
  private readonly planned = computed(() => {
    const week = this.program.active()?.week;
    const states = new Map<string, string>();
    for (const cell of week?.days ?? []) {
      const entry = primaryEntry(cell);
      if (entry) states.set(cell.date, entry.state);
    }
    return states;
  });

  protected readonly greeting = computed(() => greetingKey(this.dashboard.now()));
  protected readonly date = computed(() => this.format.date(this.dashboard.now(), 'long'));
  protected readonly name = computed(() => {
    const account = this.accountService.account();
    return account ? (account.name ?? account.login) : null;
  });

  /** Gym-Chip: Gym-Auswahl (FA-GYM-24), Wahl gilt auf diesem Gerät. */
  protected chooseGym(): void {
    void this.currentGym.openChoice();
  }

  /** Weder Training noch nutzbarer Plan: Leerzustand `DashboardLeer`. */
  protected readonly empty = computed(() => {
    const view = this.view();
    if (view === undefined || this.active()) return false;
    // Während der Erstbefüllung nach dem Server (#280), danach nach der lokalen Kopie
    if (this.dashboard.emptyOnServer()) return true;
    return this.suggested() === null && view.sessionCount === 0;
  });

  /** Weitere Pläne für „Meine Pläne“ (ohne den vorgeschlagenen, ohne archivierte). */
  protected readonly otherPlans = computed(() => {
    const suggested = this.suggested();
    return (this.dashboard.plans() ?? []).filter(
      (plan) => !plan.archived && plan.id !== suggested?.id,
    );
  });

  protected readonly bars = computed<Bar[]>(() => {
    const view = this.view();
    if (!view) return [];
    const longest = Math.max(1, ...view.days.map((day) => day.durationSeconds));
    const today = dayString(localDay(this.dashboard.now(), deviceZone()));
    return view.days.map((day) => {
      const date = calendarDate(day.date);
      return {
        day,
        label: this.format.date(date, 'weekday'),
        long: this.format.date(date, 'long'),
        percent:
          day.sessionCount > 0
            ? Math.max(20, Math.round((day.durationSeconds / longest) * 100))
            : 0,
        today: day.date === today,
        future: day.date > today,
        planned: this.planned().get(day.date) ?? null,
      };
    });
  });

  /** Verstrichene Minuten des laufenden Trainings (FA-DASH-05). */
  protected readonly elapsed = computed(() => {
    const workout = this.active();
    if (!workout) return 0;
    const seconds = (this.dashboard.now().getTime() - Date.parse(workout.startedAt)) / 1000;
    return Math.max(0, Math.floor(seconds / 60));
  });

  private readonly quickStart = viewChild<string, ElementRef<HTMLElement>>('quickStart', {
    read: ElementRef,
  });
  /** Aus einer Trainingserinnerung geöffnet (`/?start=quick`, #92, FA-NOTI-04): Fokus auf den Schnellstart. */
  private readonly fromReminder = toSignal(
    inject(ActivatedRoute).queryParamMap.pipe(map((params) => params.get('start') === 'quick')),
    { initialValue: false },
  );
  private focusedQuickStart: HTMLElement | null = null;
  /** Ab Stufe XL (Desktop) die kompakte Ernährungsübersicht (#93). */
  protected readonly desktop = toSignal(
    inject(BreakpointObserver)
      .observe('(min-width: 1200px)')
      .pipe(map((state) => state.matches)),
    { initialValue: false },
  );

  constructor() {
    // Der Schnellstart kann neu entstehen, sobald der Vorschlag feststeht (Einheiten gelesen); dann erneut, solange
    // die Person nichts anderes fokussiert hat
    effect(() => {
      const button = this.quickStart()?.nativeElement;
      if (!this.fromReminder() || !button || button === this.focusedQuickStart) return;
      const active = button.ownerDocument.activeElement;
      const free =
        !active ||
        active === button.ownerDocument.body ||
        !active.isConnected ||
        active === this.focusedQuickStart;
      if (this.focusedQuickStart && !free) return;
      this.focusedQuickStart = button;
      button.focus();
      button.scrollIntoView?.({ block: 'center' });
    });
  }

  ngOnInit(): void {
    this.accountService.ensureLoaded().catch(() => undefined);
    this.dashboard.tick();
  }

  protected variantMinutes(seconds: number): number {
    return Math.max(1, Math.round(seconds / 60));
  }

  protected minutes(plan: Plan): number {
    return planMinutes(plan);
  }

  protected volume(kg: number): string {
    return this.format.weightValue(kg);
  }

  protected unit(): string {
    return this.format.weightUnit();
  }

  protected hours(seconds: number): string {
    const minutes = Math.round(seconds / 60);
    return `${Math.floor(minutes / 60)}:${String(minutes % 60).padStart(2, '0')}`;
  }

  /** „56 Min. · 24 Sätze“, bei Ausdauer zusätzlich Arbeitszeit und Strecke (FR-25). */
  protected meta(session: RecentSession): string {
    const totals = session.totals;
    const parts = [
      this.t('home.recent.minutes', { count: Math.round(totals.durationSeconds / 60) }),
    ];
    if (totals.workSeconds > 0)
      parts.push(this.t('home.recent.work', { value: this.format.duration(totals.workSeconds) }));
    if (totals.distanceMeters > 0) parts.push(this.format.distance(totals.distanceMeters));
    parts.push(
      totals.setCount === 1
        ? this.t('home.recent.setsOne')
        : this.t('home.recent.sets', { count: totals.setCount }),
    );
    return parts.join(' · ');
  }

  protected planName(name: string | null): string {
    return name ?? this.t('home.freeWorkout');
  }

  protected barLabel(bar: Bar): string {
    const text =
      bar.day.sessionCount === 0
        ? this.t('home.streak.dayRest', { date: bar.long })
        : this.t('home.streak.dayTrained', {
            date: bar.long,
            minutes: Math.round(bar.day.durationSeconds / 60),
          });
    // Mit Programm: geplant, verschoben oder ausgelassen (erledigt sagt schon die Trainingszeit)
    return bar.planned && bar.planned !== 'done' && bar.planned !== 'unplanned'
      ? `${text}, ${this.t(`home.streak.state.${bar.planned}`)}`
      : text;
  }

  private t(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
