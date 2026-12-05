import { ChangeDetectionStrategy, Component, computed, inject, input, output } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import {
  type SetTimer,
  type TimerMode,
  intervalPosition,
  isPaused,
  timerElapsed,
} from '../../core/workout/set-timer';
import { Chip } from '../../shared/ui/chip/chip';
import { NumberInput } from '../../shared/ui/number-input/number-input';

/** Laufende Zeit in Sekunden: angefangene Sekunden zählen rückwärts voll, vorwärts nicht (wie eine Stoppuhr). */
function secondsUp(ms: number): number {
  return Math.floor(ms / 1000);
}

function secondsDown(ms: number): number {
  return Math.ceil(ms / 1000);
}

/**
 * Halten auf Zeit (Artboard `TrainingHalten`, FA-TYPE-06): vor dem Start die Wahl „Countdown“ oder „Stoppuhr“,
 * während des Haltens die Zeit in Display-Größe mit „Ziel 0:45 · läuft“ darüber und dem letzten Mal darunter. Die Zeit
 * ist kein Live-Bereich; Start und Ende meldet das Training (docs/04 §8).
 */
@Component({
  selector: 'gp-hold-timer',
  imports: [Chip, TranslatePipe],
  template: `
    @if (timer(); as timer) {
      <p class="status">
        @if (target(); as target) {
          {{ 'workout.timer.targetRunning' | translate: { target: format.clock(target) } }}
        } @else {
          {{ 'workout.timer.running' | translate }}
        }
      </p>
      <p
        class="time gp-num"
        role="timer"
        data-testid="hold-time"
        [attr.aria-label]="
          (timer.mode === 'countdown'
            ? 'workout.timer.remainingLabel'
            : 'workout.timer.elapsedLabel'
          ) | translate
        "
      >
        {{ shown() }}
      </p>
    } @else {
      <div class="modes" role="group" [attr.aria-label]="'workout.timer.mode' | translate">
        @for (option of modes; track option) {
          <button
            gpChip
            type="button"
            [attr.data-mode]="option"
            [selected]="option === mode()"
            (click)="modeChange.emit(option)"
          >
            {{ 'workout.timer.modes.' + option | translate }}
          </button>
        }
      </div>
    }
    @if (previous(); as previous) {
      <p class="previous gp-num">
        {{ 'workout.timer.lastTime' | translate: { value: format.clock(previous) } }}
      </p>
    }
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-2);
      justify-items: center;
      text-align: center;
    }

    .status {
      margin: 0;
      color: var(--gp-color-action-text);
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
    }

    .time {
      margin: 0;
      color: var(--gp-color-text-strong);
      font: var(--gp-text-metric-xl);
    }

    .previous {
      margin: 0;
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .modes {
      display: flex;
      flex-wrap: wrap;
      justify-content: center;
      gap: var(--gp-space-2);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class HoldTimer {
  protected readonly format = inject(FormatService);

  readonly timer = input<SetTimer | undefined>();
  readonly now = input.required<number>();
  readonly mode = input.required<TimerMode>();
  /** Zuletzt erreichte Haltezeit dieses Satzes (FR-26). */
  readonly previous = input<number | undefined>();
  readonly modeChange = output<TimerMode>();

  protected readonly modes: readonly TimerMode[] = ['countdown', 'stopwatch'];
  protected readonly target = computed(() => this.timer()?.targetSeconds);
  protected readonly shown = computed(() => {
    const timer = this.timer();
    if (!timer) return '';
    const elapsed = timerElapsed(timer, this.now());
    if (timer.mode === 'countdown' && timer.targetSeconds)
      return this.format.clock(secondsDown(Math.max(0, timer.targetSeconds * 1000 - elapsed)));
    return this.format.clock(secondsUp(elapsed));
  });
}

/** Änderung der Intensität der laufenden Phase eines Intervalls. */
export interface PhaseIntensityChange {
  readonly phase: 'work' | 'rest';
  readonly value: number;
}

/**
 * Laufendes Intervall (Artboard `TrainingIntervall`, FA-TYPE-04): Phasenname groß („ARBEIT“, „PAUSE“), die
 * verbleibende Phasenzeit in Display-Größe, „Runde 3 von 8“, Intensität der Phase mit Plus und Minus, was als Nächstes
 * kommt und wie lange das Intervall noch dauert. Arbeit und Pause unterscheiden sich durch einen deutlichen
 * Flächenwechsel und immer auch durch Text, nie nur durch Farbe.
 */
@Component({
  selector: 'gp-interval-timer',
  imports: [NumberInput, TranslatePipe],
  host: {
    '[attr.data-phase]': 'position().phase',
    '[class.work]': "position().phase === 'work'",
    '[class.paused]': 'paused()',
  },
  template: `
    <p class="phase" data-testid="interval-phase">
      {{ 'workout.timer.phase.' + position().phase | translate }}
      @if (paused()) {
        <span class="paused-tag">{{ 'workout.timer.paused' | translate }}</span>
      }
    </p>
    <p
      class="time gp-num"
      role="timer"
      data-testid="interval-time"
      [attr.aria-label]="'workout.timer.phaseLabel' | translate"
    >
      {{ format.clock(phaseSeconds()) }}
    </p>
    <p class="round gp-num" data-testid="interval-round">
      {{ 'workout.timer.round' | translate: { round: position().round, rounds: rounds() } }}
    </p>
    @if (position().phase !== 'done') {
      <gp-number-input
        compact
        class="intensity"
        data-testid="interval-intensity"
        [label]="'workout.timer.intensity.' + position().phase | translate"
        [unit]="unit()"
        [step]="1"
        [min]="0"
        [max]="9999"
        [value]="phaseIntensity()"
        (valueChange)="changeIntensity($event)"
      />
      <p class="next gp-num">
        @if (next(); as next) {
          {{
            'workout.timer.next'
              | translate
                : {
                    phase: 'workout.timer.phase.' + next.phase | translate,
                    time: format.clock(next.seconds),
                  }
          }}
          ·
        }
        {{ 'workout.timer.left' | translate: { time: format.clock(totalSeconds()) } }}
      </p>
    }
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-2);
      justify-items: center;
      padding: var(--gp-space-4) var(--gp-space-3);
      border: 2px solid var(--gp-color-outline);
      border-radius: var(--gp-radius-l);
      background: var(--gp-color-surface);
      color: var(--gp-color-text-strong);
      text-align: center;
    }

    /* Arbeit: Akzentfläche; Pause: ruhige Fläche (zusätzlich immer der Phasenname) */
    :host(.work) {
      border-color: var(--gp-color-action);
      background: var(--gp-color-action);
      color: var(--gp-color-on-action);
    }

    .phase {
      display: inline-flex;
      align-items: center;
      gap: var(--gp-space-2);
      margin: 0;
      font: var(--gp-text-title-l);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
    }

    .paused-tag {
      padding: 2px var(--gp-space-2);
      border: 1px solid currentColor;
      border-radius: var(--gp-radius-full);
      font: var(--gp-text-label);
    }

    .time {
      margin: 0;
      font: var(--gp-text-metric-xl);
    }

    .round,
    .next {
      margin: 0;
      font: var(--gp-text-body);
    }

    .intensity {
      width: min(100%, 240px);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class IntervalTimer {
  protected readonly format = inject(FormatService);

  readonly timer = input.required<SetTimer>();
  readonly now = input.required<number>();
  /** Intensität der Arbeitsphase (Wert des Satzes) und der Pausenphase (`params.restIntensity`). */
  readonly workIntensity = input<number | undefined>();
  readonly restIntensity = input<number | undefined>();
  readonly unit = input.required<string>();
  readonly intensityChange = output<PhaseIntensityChange>();

  protected readonly paused = computed(() => isPaused(this.timer()));
  private readonly plan = computed(
    () => this.timer().interval ?? { workSeconds: 1, restSeconds: 0, rounds: 1 },
  );
  protected readonly rounds = computed(() => this.plan().rounds);
  protected readonly position = computed(() =>
    intervalPosition(this.plan(), timerElapsed(this.timer(), this.now())),
  );
  protected readonly phaseSeconds = computed(() => secondsDown(this.position().phaseRemainingMs));
  protected readonly totalSeconds = computed(() => secondsDown(this.position().totalRemainingMs));
  /** Die Phase danach: nach der Arbeit die Pause (außer nach der letzten Runde), nach der Pause die Arbeit. */
  protected readonly next = computed(() => {
    const position = this.position();
    const plan = this.plan();
    if (position.phase === 'work' && position.round < plan.rounds && plan.restSeconds > 0)
      return { phase: 'rest', seconds: plan.restSeconds };
    if (position.phase === 'rest') return { phase: 'work', seconds: plan.workSeconds };
    return null;
  });
  protected readonly phaseIntensity = computed(
    () =>
      (this.position().phase === 'rest' ? this.restIntensity() : this.workIntensity()) ??
      this.workIntensity() ??
      0,
  );

  protected changeIntensity(value: number): void {
    const phase = this.position().phase;
    if (phase === 'done' || value === this.phaseIntensity()) return;
    this.intensityChange.emit({ phase, value });
  }
}

/**
 * Laufende Ausdauer (Artboard `TrainingAusdauer`, FA-TYPE-05): „Läuft seit“ und die Dauer in Display-Größe; Distanz,
 * Intensität und die übrigen Werte gibt der aktive Satz darunter ein.
 */
@Component({
  selector: 'gp-endurance-timer',
  imports: [TranslatePipe],
  template: `
    <p class="status">
      {{ (paused() ? 'workout.timer.paused' : 'workout.timer.runningSince') | translate }}
    </p>
    <p
      class="time gp-num"
      role="timer"
      data-testid="endurance-time"
      [attr.aria-label]="'workout.timer.elapsedLabel' | translate"
    >
      {{ format.clock(seconds()) }}
    </p>
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-1);
      justify-items: center;
      text-align: center;
    }

    .status {
      margin: 0;
      color: var(--gp-color-action-text);
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
    }

    .time {
      margin: 0;
      color: var(--gp-color-text-strong);
      font: var(--gp-text-metric-xl);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class EnduranceTimer {
  protected readonly format = inject(FormatService);

  readonly timer = input.required<SetTimer>();
  readonly now = input.required<number>();

  protected readonly paused = computed(() => isPaused(this.timer()));
  protected readonly seconds = computed(() => secondsUp(timerElapsed(this.timer(), this.now())));
}
