import { ChangeDetectionStrategy, Component, computed, inject, input, output } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import {
  EFFORT_SCALE,
  MAX_SET_NOTE,
  type SetMark,
  type SetType,
  nextSetType,
} from '../../core/workout/workout';
import { Chip } from '../../shared/ui/chip/chip';
import { Field, Input } from '../../shared/ui/form/field';

/**
 * Satzart mit einem Tippen umschalten (FA-LOG-05): normal → Aufwärmen → Drop → bis Versagen → normal. Der Name sagt
 * die aktuelle Art und dass ein Tippen sie ändert; die Art steht als Text auf dem Chip (nie nur als Farbe).
 */
@Component({
  selector: 'gp-set-type-toggle',
  imports: [Chip, TranslatePipe],
  template: `
    <button
      gpChip
      type="button"
      data-testid="set-type"
      [attr.data-type]="setType()"
      [selected]="setType() !== 'normal'"
      [attr.aria-label]="
        'workout.setType.toggle' | translate: { type: 'workout.setType.' + setType() | translate }
      "
      (click)="typeChange.emit(next())"
    >
      {{ 'workout.setType.' + setType() | translate }}
    </button>
  `,
  styles: `
    :host {
      display: flex;
      justify-content: center;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class SetTypeToggle {
  readonly setType = input.required<SetType>();
  readonly typeChange = output<SetType>();

  protected readonly next = computed(() => nextSetType(this.setType()));
}

/**
 * Anstrengung und Notiz je Satz (FA-LOG-04), nur wenn sie in den Einstellungen eingeschaltet sind: RPE als Skala mit
 * einem Tippen (erneutes Tippen nimmt sie zurück, Wiederholungen in Reserve als Hinweis) und eine kurze Notiz, die
 * beim Verlassen des Felds gilt.
 */
@Component({
  selector: 'gp-set-extras',
  imports: [Chip, Field, Input, TranslatePipe],
  template: `
    @if (showEffort()) {
      <div class="effort" role="group" [attr.aria-labelledby]="effortId">
        <p class="label" [id]="effortId">
          {{ 'workout.effort.label' | translate }}
          @if (effort(); as value) {
            <span class="hint" data-testid="effort-rir">
              {{ 'workout.effort.reserve' | translate: { count: reserve(value) } }}
            </span>
          }
        </p>
        <div class="scale">
          @for (value of scale; track value) {
            <button
              gpChip
              type="button"
              class="gp-num"
              [attr.data-effort]="value"
              [selected]="effort() === value"
              [attr.aria-label]="'workout.effort.value' | translate: { value: number(value) }"
              (click)="markChange.emit({ effort: effort() === value ? undefined : value })"
            >
              {{ number(value) }}
            </button>
          }
        </div>
      </div>
    }
    @if (showNote()) {
      <gp-field [label]="'workout.note.label' | translate">
        <input
          gpInput
          type="text"
          data-testid="set-note"
          [attr.maxlength]="maxNote"
          [placeholder]="'workout.note.placeholder' | translate"
          [value]="note() ?? ''"
          (change)="noted($event)"
        />
      </gp-field>
    }
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-3);
    }

    :host:empty {
      display: none;
    }

    .effort {
      display: grid;
      gap: var(--gp-space-2);
    }

    .label {
      margin: 0;
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
    }

    .hint {
      margin-inline-start: var(--gp-space-2);
      color: var(--gp-color-text);
      text-transform: none;
    }

    .scale {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class SetExtras {
  private readonly format = inject(FormatService);
  private static nextId = 0;

  readonly showEffort = input(false);
  readonly showNote = input(false);
  readonly effort = input<number | undefined>(undefined);
  readonly note = input<string | undefined>(undefined);
  readonly markChange = output<SetMark>();

  protected readonly scale = EFFORT_SCALE;
  protected readonly maxNote = MAX_SET_NOTE;
  protected readonly effortId = `gp-set-effort-${SetExtras.nextId++}`;

  protected number(value: number): string {
    return this.format.number(value, 1);
  }

  protected reserve(value: number): string {
    return this.format.number(Math.max(0, 10 - value), 1);
  }

  protected noted(event: Event): void {
    const value = (event.target as HTMLInputElement).value.trim();
    if (value === (this.note() ?? '')) return;
    this.markChange.emit({ note: value === '' ? undefined : value.slice(0, MAX_SET_NOTE) });
  }
}
