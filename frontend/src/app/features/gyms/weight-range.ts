import { ChangeDetectionStrategy, Component, computed, input, model } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { EQUIPMENT_LIMITS } from '../../core/gyms/equipment';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { NumberInput } from '../../shared/ui/number-input/number-input';

/** Vorschlag, wenn jemand den Bereich angeben will: typischer Steckgewichtsblock. */
const START = { min: 5, max: 100, step: 5 };

/**
 * Gewichtsbereich und Schrittweite eines Geräts (#84) als große Zahleneingaben in kg. Überspringbar: ohne Angabe
 * steht nur „Gewichtsbereich angeben“ da, „Ohne Gewichtsbereich“ leert alle drei Werte wieder.
 */
@Component({
  selector: 'gp-weight-range',
  imports: [Button, Icon, NumberInput, TranslatePipe],
  template: `
    @if (set()) {
      <div class="inputs">
        <gp-number-input
          [label]="'gyms.equipment.weightMin' | translate"
          unit="kg"
          [step]="stepSize()"
          [max]="limit"
          [value]="min() ?? 0"
          (valueChange)="min.set($event)"
        />
        <gp-number-input
          [label]="'gyms.equipment.weightMax' | translate"
          unit="kg"
          [step]="stepSize()"
          [max]="limit"
          [value]="max() ?? 0"
          (valueChange)="max.set($event)"
        />
        <gp-number-input
          [label]="'gyms.equipment.weightStep' | translate"
          unit="kg"
          [step]="0.25"
          [min]="0.25"
          [max]="100"
          [value]="step() ?? 1"
          (valueChange)="step.set($event)"
        />
      </div>
      @if (invalid()) {
        <p class="error" role="alert">{{ 'gyms.equipment.rangeInvalid' | translate }}</p>
      }
      <button gpButton="text" type="button" (click)="clear()">
        {{ 'gyms.equipment.rangeClear' | translate }}
      </button>
    } @else {
      <button gpButton="secondary" type="button" data-testid="weight-range-add" (click)="start()">
        <gp-icon name="plus" />{{ 'gyms.equipment.rangeAdd' | translate }}
      </button>
    }
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-3);
      justify-items: start;
    }

    .inputs {
      display: grid;
      gap: var(--gp-space-3);
      width: 100%;
    }

    .error {
      color: var(--gp-color-error-text);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class WeightRange {
  readonly min = model<number | null>(null);
  readonly max = model<number | null>(null);
  readonly step = model<number | null>(null);
  /** Plus und Minus der Grenzen in diesem Takt (sonst 2,5 kg). */
  readonly stepHint = input<number | null>(null);

  protected readonly limit = EQUIPMENT_LIMITS.weight;
  protected readonly set = computed(
    () => this.min() !== null || this.max() !== null || this.step() !== null,
  );
  protected readonly stepSize = computed(() => this.step() ?? this.stepHint() ?? 2.5);
  protected readonly invalid = computed(() => rangeInvalid(this.min(), this.max()));

  protected start(): void {
    this.min.set(START.min);
    this.max.set(START.max);
    this.step.set(START.step);
  }

  protected clear(): void {
    this.min.set(null);
    this.max.set(null);
    this.step.set(null);
  }
}

/** Von größer als bis lehnt der Server ab. */
export function rangeInvalid(min: number | null, max: number | null): boolean {
  return min !== null && max !== null && min > max;
}
