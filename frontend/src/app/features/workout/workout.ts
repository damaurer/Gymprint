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
import { type BackIntercept, BackStackService } from '../../core/navigation/back-stack.service';
import { PlanService } from '../../core/plans/plan.service';
import { type WorkoutState, progressOf } from '../../core/workout/workout';
import { WorkoutService } from '../../core/workout/workout.service';
import { Button } from '../../shared/ui/button/button';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { EmptyState } from '../../shared/ui/empty-state/empty-state';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { Skeleton } from '../../shared/ui/skeleton/skeleton';
import { ToastService } from '../../shared/ui/toast/toast.service';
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
          <gp-training [workout]="workout" (finish)="finish($event)" />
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
  private readonly translate = inject(TranslateService);
  private readonly format = inject(FormatService);
  private readonly router = inject(Router);
  private readonly backStack = inject(BackStackService);
  /** Fängt die Zurück-Geste ab, sobald das Training steht (erst nach dem Start, sonst führte Zurück erneut dorthin). */
  private intercept: BackIntercept | null = null;
  private finished = false;

  private readonly planParam = toSignal(
    inject(ActivatedRoute).queryParamMap.pipe(map((params) => params.get('plan'))),
    { initialValue: null },
  );
  private readonly startState = signal<'idle' | 'starting' | 'missing'>('idle');

  protected readonly view = computed<View>(() => {
    const active = this.workouts.active();
    if (this.startState() === 'missing') return 'missing';
    if (this.planParam() || this.startState() === 'starting') return 'starting';
    if (active === undefined) return 'loading';
    return active ? 'training' : 'empty';
  });

  constructor() {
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
            await this.workouts.start(plan);
          }
        }
      } else {
        await this.workouts.start(plan);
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
   * „Beenden“ bzw. „Training beenden“ (FA-WORK-09): Rückfrage mit kurzer Zusammenfassung, dann wird die Einheit
   * gespeichert. Das Sheet mit Zusammenfassung, Weitertrainieren und Abbrechen folgt mit #66.
   */
  protected async finish(state: WorkoutState): Promise<void> {
    const workout = this.workouts.active();
    if (!workout) return;
    const { done } = progressOf(state);
    const save = await this.confirm.confirm({
      title: this.t('workout.save.title'),
      message: this.t(done === 1 ? 'workout.save.messageOne' : 'workout.save.message', {
        count: done,
        duration: this.format.duration((Date.now() - Date.parse(workout.startedAt)) / 1000),
      }),
      confirmLabel: this.t('workout.save.confirm'),
      cancelLabel: this.t('workout.save.cancel'),
    });
    if (!save) return;
    // Der neueste Stand ist schon unterwegs; die Einheit nimmt ihn mit
    await this.workouts.settled();
    const current = (await this.workouts.current()) ?? workout;
    await this.workouts.finish({ ...current, state });
    this.finished = true;
    this.intercept?.dispose();
    this.toasts.show(this.t('workout.save.done'));
    await this.afterOverlay();
    await this.router.navigate(['/']);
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
