import { ChangeDetectionStrategy, Component, computed, inject, input, output } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import { REST_EXTENSION_SECONDS, type RestTimer as Rest } from '../../core/workout/workout';
import { Button } from '../../shared/ui/button/button';

/** Radius des Rings im Koordinatensystem 0 bis 100. */
const RADIUS = 45;
const CIRCUMFERENCE = 2 * Math.PI * RADIUS;

/**
 * Pausenanzeige in der Daumenzone (Artboard `Pause`, docs/04 §5.7 Punkt 5): „Nächster Satz“ darüber, der Countdown in
 * sehr großer Schrift in einem Ring als reiner Form, darunter „Überspringen“ und „+30 s“ (FA-WORK-04). Die Restzeit
 * rechnet die Seite aus dem Endzeitpunkt; hier wird nur angezeigt. Der Countdown ist kein Live-Bereich, Start und
 * Ende der Pause meldet `Training` (docs/04 §8).
 */
@Component({
  selector: 'gp-rest-timer',
  imports: [Button, TranslatePipe],
  template: `
    @if (next(); as next) {
      <p class="next">
        <span class="next-label">{{ 'workout.rest.next' | translate }}</span>
        <span class="next-text gp-num" data-testid="rest-next">{{ next }}</span>
      </p>
    }
    <div class="ring">
      <svg viewBox="0 0 100 100" aria-hidden="true">
        <circle class="track" cx="50" cy="50" [attr.r]="radius" />
        <circle
          class="fill"
          cx="50"
          cy="50"
          [attr.r]="radius"
          [attr.stroke-dasharray]="circumference"
          [attr.stroke-dashoffset]="offset()"
        />
      </svg>
      <div
        class="time"
        role="timer"
        data-testid="rest-timer"
        [attr.aria-label]="'workout.rest.label' | translate"
      >
        <span class="label">{{ 'workout.rest.title' | translate }}</span>
        <span class="countdown gp-num" data-testid="rest-countdown">{{ countdown() }}</span>
        <span class="of gp-num">{{ 'workout.rest.of' | translate: { total: total() } }}</span>
      </div>
    </div>
    <div class="actions">
      <button
        gpButton="secondary"
        size="training"
        type="button"
        data-testid="rest-skip"
        (click)="skip.emit()"
      >
        {{ 'workout.rest.skip' | translate }}
      </button>
      <button
        gpButton="secondary"
        size="training"
        type="button"
        class="gp-num"
        data-testid="rest-extend"
        [attr.aria-label]="'workout.rest.extendLabel' | translate: { seconds: extension }"
        (click)="extend.emit()"
      >
        {{ 'workout.rest.extend' | translate: { seconds: extension } }}
      </button>
    </div>
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-3);
      justify-items: center;
    }

    .next {
      display: flex;
      gap: var(--gp-space-3);
      align-items: center;
      justify-content: space-between;
      width: 100%;
      margin: 0;
      padding: var(--gp-space-2) var(--gp-space-3);
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-action-tint);
    }

    .next-label {
      color: var(--gp-color-action-text);
      font: var(--gp-text-label);
      text-transform: uppercase;
      letter-spacing: 0.1em;
    }

    .next-text {
      color: var(--gp-color-text-strong);
      font: var(--gp-text-title-m);
      text-align: end;
    }

    .ring {
      position: relative;
      display: grid;
      place-items: center;
      width: min(220px, 60vw, 28dvh);
      aspect-ratio: 1;
    }

    svg {
      position: absolute;
      inset: 0;
      transform: rotate(-90deg);
    }

    circle {
      fill: none;
      stroke-width: 6;
    }

    .track {
      stroke: var(--gp-color-control);
    }

    .fill {
      stroke: var(--gp-color-action);
      stroke-linecap: round;
    }

    .time {
      position: relative;
      display: grid;
      justify-items: center;
      gap: var(--gp-space-1);
    }

    .label {
      color: var(--gp-color-text-muted);
      font: var(--gp-text-label);
      text-transform: uppercase;
      letter-spacing: 0.2em;
    }

    .countdown {
      color: var(--gp-color-text-strong);
      font: var(--gp-text-metric-training);
    }

    .of {
      color: var(--gp-color-text-muted);
    }

    .actions {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: var(--gp-space-2);
      width: 100%;
    }

    @media (prefers-reduced-motion: no-preference) {
      .fill {
        transition: stroke-dashoffset 250ms linear;
      }
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RestTimer {
  private readonly format = inject(FormatService);

  readonly rest = input.required<Rest>();
  /** Restzeit in Millisekunden. */
  readonly remaining = input.required<number>();
  /** Nächster Satz („Satz 4 · 62,5 kg × 8“), schon vorbereitet. */
  readonly next = input<string | null>(null);
  readonly skip = output<void>();
  readonly extend = output<void>();

  protected readonly radius = RADIUS;
  protected readonly circumference = CIRCUMFERENCE;
  protected readonly extension = REST_EXTENSION_SECONDS;

  protected readonly countdown = computed(() =>
    this.format.clock(Math.ceil(this.remaining() / 1000)),
  );
  protected readonly total = computed(() => this.format.clock(this.rest().seconds));
  /** Der Ring leert sich mit der Zeit. */
  protected readonly offset = computed(() => {
    const total = this.rest().seconds * 1000;
    const share = total > 0 ? Math.min(1, Math.max(0, this.remaining() / total)) : 0;
    return CIRCUMFERENCE * (1 - share);
  });
}
