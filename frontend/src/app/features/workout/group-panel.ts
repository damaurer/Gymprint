import { ChangeDetectionStrategy, Component, inject, input, output } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import { NumberInput } from '../../shared/ui/number-input/number-input';

/** Eine Übung der Gruppe als Chip in der Gruppenleiste. */
export interface GroupMember {
  readonly index: number;
  readonly name: string;
  /** „1/3“: fertige gegen geplante Sätze; bei AMRAP nur die fertigen. */
  readonly progress: string;
  readonly current: boolean;
  readonly done: boolean;
}

/**
 * Gruppenleiste über dem aktiven Satz (Artboard `Training`, docs/04 §5.7, FA-TYPE-11): Art und Runde („Supersatz ·
 * Runde 2 von 3“), darunter die Übungen der Gruppe als Chips mit Fortschritt, die aktive hervorgehoben. Ein Tippen
 * wechselt zur Übung; nach jedem Satz springt das Training von selbst weiter.
 */
@Component({
  selector: 'gp-group-bar',
  imports: [TranslatePipe],
  template: `
    <p class="title" data-testid="group-title">{{ title() }}</p>
    <ul class="members" role="list" [attr.aria-label]="'workout.group.members' | translate">
      @for (member of members(); track member.index) {
        <li>
          <button
            type="button"
            class="member"
            data-testid="group-member"
            [class.current]="member.current"
            [class.gp-glow]="member.current"
            [class.done]="member.done"
            [attr.aria-current]="member.current ? 'step' : null"
            (click)="selectMember.emit(member.index)"
          >
            <span class="name">{{ member.name }}</span>
            <span class="count gp-num">{{ member.progress }}</span>
          </button>
        </li>
      }
    </ul>
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-2);
    }

    .title {
      margin: 0;
      color: var(--gp-color-action-text);
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
    }

    .members {
      display: flex;
      gap: var(--gp-space-2);
      margin: 0;
      padding: 0;
      overflow-x: auto;
      list-style: none;
    }

    .member {
      display: grid;
      gap: 2px;
      min-height: 44px;
      padding: var(--gp-space-1) var(--gp-space-3);
      border: 1px solid var(--gp-color-outline);
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface);
      color: var(--gp-color-text);
      font: var(--gp-text-body-s);
      text-align: start;
      cursor: pointer;
    }

    .member.current {
      border-color: var(--gp-color-action);
      color: var(--gp-color-text-strong);
    }

    .member.done {
      color: var(--gp-color-text-secondary);
    }

    .name {
      max-width: 14ch;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }

    .count {
      color: var(--gp-color-text-secondary);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class GroupBar {
  readonly title = input.required<string>();
  readonly members = input.required<readonly GroupMember[]>();
  readonly selectMember = output<number>();
}

/** Zeile der AMRAP- bzw. EMOM-Anzeige: Übung mit ihrem Ziel je Runde bzw. Minute. */
export interface RoundTask {
  readonly name: string;
  readonly values: string;
}

/** Eingabe der Wiederholungen der angefangenen Runde (AMRAP) für eine Übung. */
export interface PartialInput {
  readonly exerciseId: string;
  readonly name: string;
  readonly reps: number;
}

/**
 * AMRAP und EMOM (Artboard `TrainingIntervall`, FA-TYPE-10): vor dem Start das Zeitfenster und die Übungen mit ihrem
 * Ziel, danach die Uhr groß (Zeitstempel, kein Live-Bereich: Wechsel meldet das Training). AMRAP zählt die fertigen
 * Runden und fragt nach dem Ende die Wiederholungen der angefangenen Runde ab; EMOM zeigt Minute, Aufgabe der Minute
 * mit anpassbaren Wiederholungen und nach dem Erfassen den Rest der Minute als Pause. Die Aktionen stehen in der
 * Daumenzone des Trainings.
 */
@Component({
  selector: 'gp-round-panel',
  imports: [NumberInput, TranslatePipe],
  template: `
    <p class="status">{{ status() }}</p>
    @if (clock() !== null) {
      <p
        class="time gp-num"
        role="timer"
        data-testid="round-clock"
        [attr.aria-label]="clockLabel() | translate"
      >
        {{ format.clock(clock()!) }}
      </p>
    }
    @if (headline(); as headline) {
      <p class="headline gp-num" data-testid="round-headline">{{ headline }}</p>
    }
    @if (partial().length > 0) {
      <p class="hint">{{ 'workout.round.partialHint' | translate }}</p>
      <div class="partial">
        @for (item of partial(); track item.exerciseId) {
          <gp-number-input
            compact
            [attr.data-partial]="item.exerciseId"
            [label]="item.name"
            [unit]="'workout.round.repsUnit' | translate"
            [step]="1"
            [min]="0"
            [max]="999"
            [value]="item.reps"
            (valueChange)="partialChange.emit({ exerciseId: item.exerciseId, reps: $event })"
          />
        }
      </div>
    } @else if (reps() !== null) {
      <gp-number-input
        training
        data-field="reps"
        [label]="'workout.field.reps' | translate"
        [unit]="'workout.round.repsUnit' | translate"
        [step]="1"
        [min]="0"
        [max]="999"
        [value]="reps()!"
        (valueChange)="repsChange.emit($event)"
      />
    }
    @if (tasks().length > 0) {
      <ul class="tasks" role="list">
        @for (task of tasks(); track $index) {
          <li>
            <span class="task-name">{{ task.name }}</span>
            <span class="task-values gp-num">{{ task.values }}</span>
          </li>
        }
      </ul>
    }
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-3);
      padding: var(--gp-space-3);
      border-radius: var(--gp-radius-l);
      background: var(--gp-color-action-tint);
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

    .headline {
      margin: 0;
      color: var(--gp-color-text-strong);
      font: var(--gp-text-title-m);
    }

    .hint {
      margin: 0;
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .partial {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(120px, 1fr));
      gap: var(--gp-space-2);
    }

    .tasks {
      display: grid;
      gap: var(--gp-space-1);
      margin: 0;
      padding: 0;
      list-style: none;
      text-align: start;
    }

    .tasks li {
      display: flex;
      justify-content: space-between;
      gap: var(--gp-space-2);
      font: var(--gp-text-body-s);
    }

    .task-values {
      color: var(--gp-color-text-secondary);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RoundPanel {
  protected readonly format = inject(FormatService);

  /** „AMRAP 12:00 · so viele Runden wie möglich“, „Minute 3 von 10“, „Zeit vorbei“. */
  readonly status = input.required<string>();
  /** Angezeigte Zeit in Sekunden (Restzeit des Zeitfensters bzw. der Minute); `null` ohne Uhr. */
  readonly clock = input<number | null>(null);
  readonly clockLabel = input('workout.round.remainingLabel');
  /** „3 Runden fertig“, „Kniebeuge“; `null` ohne. */
  readonly headline = input<string | null>(null);
  readonly tasks = input<readonly RoundTask[]>([]);
  readonly partial = input<readonly PartialInput[]>([]);
  /** EMOM: Wiederholungen der Minute zum Anpassen; `null` ohne Eingabe. */
  readonly reps = input<number | null>(null);
  readonly partialChange = output<{ exerciseId: string; reps: number }>();
  readonly repsChange = output<number>();
}
