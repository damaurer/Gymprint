import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  effect,
  inject,
  signal,
  untracked,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { map } from 'rxjs';

import { FormatService } from '../../core/format/format.service';
import { CurrentGymService } from '../../core/gyms/current-gym.service';
import { GymStore } from '../../core/gyms/gym.service';
import { type BackIntercept, BackStackService } from '../../core/navigation/back-stack.service';
import type { Plan } from '../../core/plans/plan';
import { PlanService } from '../../core/plans/plan.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { RivalService } from '../../core/rivals/rival.service';
import { RestNotificationService } from '../../core/workout/rest-notification.service';
import {
  type ActiveWorkout,
  type WorkoutState,
  progressOf,
  suggestedEnd,
  summarize,
} from '../../core/workout/workout';
import { WorkoutService } from '../../core/workout/workout.service';
import { Button } from '../../shared/ui/button/button';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { EmptyState } from '../../shared/ui/empty-state/empty-state';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { applyTodayVariant } from '../../core/program/program';
import { ProgramService } from '../../core/program/program.service';
import { Skeleton } from '../../shared/ui/skeleton/skeleton';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { type FinishChoice, FinishSheet, type FinishSheetData } from './finish-sheet';
import { ResumeSheet, type ResumeChoice, type ResumeSheetData } from './resume-sheet';
import { Training } from './training';

/** Was die Seite gerade zeigt. */
type View = 'loading' | 'starting' | 'training' | 'empty' | 'missing';

/**
 * Aktives Training im Vollbild ohne Rahmen (#65, Route `/workout`). Mit `?plan=<id>` startet es ein Training aus dem
 * Plan; läuft schon eins, fragt es nach FR-01, ob fortgesetzt oder verworfen wird. Ohne Parameter zeigt es das
 * laufende Training, auch eines, das ein anderes Gerät übertragen hat (FA-WORK-11). Die Zurück-Geste fragt nach,
 * statt das Training unbemerkt zu verlassen (docs/04 §7); das Training bleibt dabei gespeichert.
 */
@Component({
  selector: 'gp-workout',
  imports: [Button, EmptyState, RouterLink, Skeleton, Training, TranslatePipe],
  template: `
    @switch (view()) {
      @case ('training') {
        @if (workouts.active(); as workout) {
          <!-- Erst bei laufendem Training geladen (#280): Leerzustand und Start brauchen den Baustein nicht -->
          @defer (on immediate) {
            <gp-training
              [workout]="workout"
              [readOnly]="!workouts.isHere(workout)"
              (finish)="finish($event)"
              (takeOver)="takeOver(workout)"
            />
          } @placeholder {
            <main class="message" [attr.aria-busy]="true">
              <h1 class="gp-sr-only">{{ 'workout.title' | translate }}</h1>
              <gp-skeleton />
            </main>
          }
        }
      }
      @case ('empty') {
        <main class="message">
          <h1 class="gp-sr-only">{{ 'workout.title' | translate }}</h1>
          <gp-empty-state
            icon="play"
            [title]="'workout.empty.title' | translate"
            [text]="'workout.empty.text' | translate"
          >
            <a gpButton gpEmptyAction routerLink="/plans">{{
              'workout.empty.action' | translate
            }}</a>
          </gp-empty-state>
        </main>
      }
      @case ('missing') {
        <main class="message">
          <h1 class="gp-sr-only">{{ 'workout.title' | translate }}</h1>
          <gp-empty-state
            icon="plans"
            [title]="'workout.missing.title' | translate"
            [text]="'workout.missing.text' | translate"
          >
            <a gpButton gpEmptyAction routerLink="/plans">{{
              'workout.empty.action' | translate
            }}</a>
          </gp-empty-state>
        </main>
      }
      @default {
        <main class="message" [attr.aria-busy]="true">
          <h1 class="gp-sr-only">{{ 'workout.title' | translate }}</h1>
          <gp-skeleton />
        </main>
      }
    }
  `,
  styles: `
    .message {
      min-height: 100dvh;
      padding: env(safe-area-inset-top) var(--gp-page-margin) env(safe-area-inset-bottom);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Workout {
  protected readonly workouts = inject(WorkoutService);
  private readonly plans = inject(PlanService);
  private readonly confirm = inject(ConfirmService);
  private readonly sheets = inject(SheetService);
  private readonly toasts = inject(ToastService);
  private readonly rivals = inject(RivalService);
  private readonly online = inject(ConnectivityService).online;
  private readonly translate = inject(TranslateService);
  private readonly format = inject(FormatService);
  private readonly router = inject(Router);
  private readonly backStack = inject(BackStackService);
  private readonly notifications = inject(RestNotificationService);
  private readonly currentGym = inject(CurrentGymService);
  private readonly gyms = inject(GymStore);
  /** Fängt die Zurück-Geste ab, sobald das Training steht (erst nach dem Start, sonst führte Zurück erneut dorthin). */
  private intercept: BackIntercept | null = null;
  private finished = false;

  private readonly planParam = toSignal(
    inject(ActivatedRoute).queryParamMap.pipe(map((params) => params.get('plan'))),
    { initialValue: null },
  );
  private readonly dayParam = toSignal(
    inject(ActivatedRoute).queryParamMap.pipe(map((params) => params.get('day'))),
    { initialValue: null },
  );
  private readonly program = inject(ProgramService);
  private readonly startState = signal<'idle' | 'starting' | 'missing'>('idle');

  protected readonly view = computed<View>(() => {
    const active = this.workouts.active();
    if (this.startState() === 'missing') return 'missing';
    if (this.planParam() || this.startState() === 'starting') return 'starting';
    if (active === undefined) return 'loading';
    return active ? 'training' : 'empty';
  });

  constructor() {
    // Direkt ins Training geöffnet (ohne Rahmen): die Bestimmung des Gyms startet auch hier
    this.currentGym.start();
    // Jeder Start-Parameter wird genau einmal behandelt, auch wenn sich das Training währenddessen ändert
    let handled: string | null = null;
    effect(() => {
      const planId = this.planParam();
      if (!planId) handled = null;
      else if (planId !== handled && this.workouts.active() !== undefined) {
        handled = planId;
        untracked(() => void this.start(planId));
      }
    });
    effect(() => {
      if (this.view() === 'training' && !this.intercept && !this.finished)
        this.intercept = this.backStack.intercept(() => void this.askLeave());
    });
    inject(DestroyRef).onDestroy(() => this.intercept?.dispose());
  }

  /** Start aus einem Plan (FA-WORK-01); ein laufendes Training wird erkannt (FR-01). */
  private async start(planId: string): Promise<void> {
    this.startState.set('starting');
    try {
      const plan = await this.plans.get(planId);
      if (!plan) {
        this.startState.set('missing');
        await this.router.navigate([], { queryParams: {}, replaceUrl: true });
        return;
      }
      const running = await this.workouts.current();
      if (running) {
        const choice = await this.sheets.open<ResumeChoice, ResumeSheetData>(ResumeSheet, {
          label: this.t('workout.resume.title'),
          data: {
            runningPlan: running.planName,
            requestedPlan: plan.name,
            loggedSets: progressOf(running.state).done,
          },
        }).result;
        if (choice === undefined) {
          this.startState.set('idle');
          await this.afterOverlay();
          await this.router.navigate(['/plans']);
          return;
        }
        if (choice === 'discard') {
          const discard = await this.confirm.confirm({
            title: this.t('workout.discard.title'),
            message: this.t('workout.discard.message'),
            confirmLabel: this.t('workout.discard.confirm'),
            cancelLabel: this.t('workout.discard.cancel'),
            danger: true,
          });
          if (discard) {
            await this.workouts.discard(running);
            await this.begin(plan);
          }
        }
      } else {
        await this.begin(plan);
      }
      this.startState.set('idle');
      // Ohne Parameter: Neuladen zeigt das Training, statt erneut zu starten
      await this.afterOverlay();
      await this.router.navigate([], { queryParams: {}, replaceUrl: true });
    } catch (error) {
      this.startState.set('idle');
      throw error;
    }
  }

  /**
   * Startet mit dem aktuellen Gym (#86, FA-GYM-27): Gym und Art der Bestimmung bzw. „ohne Gym“ stehen am Training;
   * der zuletzt genutzte Standort des Anbieters wird fortgeschrieben (FA-GYM-24).
   */
  private async begin(plan: Plan): Promise<void> {
    const gym = this.currentGym.current();
    // Trainingstag des Programms (#106): aus dem Start-Parameter oder dem Tag, der diesen Plan trainiert; eine Variante
    // nur für heute (Trainer, „nur 30 Minuten“) ersetzt Sätze und Pausen
    const program = this.program.active();
    const day =
      program?.days.find((candidate) => candidate.id === this.dayParam()) ??
      (program?.dueDay?.planId === plan.id ? program.dueDay : null) ??
      program?.days.find((candidate) => candidate.planId === plan.id) ??
      null;
    const variant = this.program.todayVariant(plan.id);
    await this.workouts.start(
      variant ? applyTodayVariant(plan, variant) : plan,
      gym,
      day ? { programDayId: day.id, plannedFor: day.plannedDate } : null,
    );
    // Trainingsstart an die Kontrahenten (#118): der Server teilt ihn einmal mit, offline nach dem Abgleich
    if (this.rivals.active())
      this.toasts.show(
        this.t(this.online() ? 'workout.rivals.started' : 'workout.rivals.startedOffline'),
      );
    const known = gym.gymId ? this.currentGym.known(gym.gymId) : null;
    if (known) void this.gyms.markUsed(known).catch(() => undefined);
  }

  /**
   * „Beenden“ bzw. „Training beenden“ (FA-WORK-09): Sheet mit Zusammenfassung; „Training speichern“ legt die Einheit
   * an (aktive Zeit und Pausenzeit rechnet der Server nach FR-28), „Training abbrechen“ fragt mit Warnung nach und
   * speichert nichts (FR-02). Ein vergessenes Ende schlägt das Sheet zur Korrektur vor (FA-RES-01).
   */
  protected async finish(state: WorkoutState): Promise<void> {
    const workout = this.workouts.active();
    if (!workout) return;
    const shown: ActiveWorkout = { ...workout, state };
    const now = Date.now();
    const suggested = suggestedEnd(shown, now);
    const choice = await this.sheets.open<FinishChoice, FinishSheetData>(FinishSheet, {
      label: this.t('workout.finishSheet.title'),
      data: {
        summary: summarize(shown, new Date(now).toISOString()),
        correction: suggested ? { endedAt: suggested, summary: summarize(shown, suggested) } : null,
      },
    }).result;
    if (!choice) return;
    if (choice.action === 'discard') {
      await this.abort(shown);
      return;
    }
    // Der neueste Stand ist schon unterwegs; die Einheit nimmt ihn mit
    await this.workouts.settled();
    const current = { ...((await this.workouts.current()) ?? workout), state };
    const sessionId = await this.workouts.finish(current, choice.correctedEnd);
    this.left();
    const summary = summarize(current, choice.correctedEnd ?? new Date().toISOString());
    const text = this.t(summary.sets === 1 ? 'workout.saved.bodyOne' : 'workout.saved.body', {
      duration: this.format.duration(summary.durationSeconds),
      count: summary.sets,
    });
    const url = '/result/' + sessionId;
    // Benachrichtigung mit Planname, Dauer und Sätzen (FA-WORK-12), dann das Ergebnis (#67)
    void this.notifications.showSaved(current.planName ?? this.t('workout.freeWorkout'), text, url);
    this.toasts.show(this.t('workout.save.done'));
    await this.afterOverlay();
    await this.router.navigateByUrl(url);
  }

  /**
   * „Hier fortsetzen“ (FA-WORK-11): Dieses Gerät übernimmt mit dem zuletzt übertragenen Stand; das andere zeigt danach
   * nur noch an.
   */
  protected async takeOver(workout: ActiveWorkout): Promise<void> {
    await this.workouts.takeOver(workout);
    this.toasts.show(this.t('workout.elsewhere.takenOver'));
  }

  /** „Training abbrechen“: zweites Sheet mit Warnung, dann ohne Einheit verwerfen (FA-WORK-09, FR-02). */
  private async abort(workout: ActiveWorkout): Promise<void> {
    await this.afterOverlay();
    const confirmed = await this.confirm.confirm({
      title: this.t('workout.abort.title'),
      message: this.t('workout.abort.message', { count: progressOf(workout.state).done }),
      confirmLabel: this.t('workout.abort.confirm'),
      cancelLabel: this.t('workout.abort.cancel'),
      danger: true,
    });
    if (!confirmed) return;
    await this.workouts.settled();
    await this.workouts.discard((await this.workouts.current()) ?? workout);
    this.left();
    this.toasts.show(this.t('workout.abort.done'));
    await this.afterOverlay();
    await this.router.navigate(['/']);
  }

  /** Training ist vorbei: Zurück nicht mehr abfangen, Pausen-Benachrichtigung schließen. */
  private left(): void {
    this.finished = true;
    this.intercept?.dispose();
    void this.notifications.closeRest();
  }

  /**
   * Nach einem Sheet erst navigieren, wenn dessen Historieneintrag zurückgenommen ist; sonst nähme das verspätete
   * history.back() die Navigation wieder zurück.
   */
  private async afterOverlay(): Promise<void> {
    await this.backStack.settled();
    await new Promise((resolve) => setTimeout(resolve));
    await this.backStack.settled();
  }

  private async askLeave(): Promise<void> {
    const leave = await this.confirm.confirm({
      title: this.t('workout.leave.title'),
      message: this.t('workout.leave.message'),
      confirmLabel: this.t('workout.leave.confirm'),
      cancelLabel: this.t('workout.leave.cancel'),
    });
    if (leave) await this.intercept?.leave();
  }

  private t(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
