import {
  ChangeDetectionStrategy,
  Component,
  Directive,
  booleanAttribute,
  computed,
  inject,
  input,
  output,
} from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { kgToUnit, unitToKg, type WeightUnit } from '../../../core/format/weight';
import type { IntensityUnit, SetTemplate } from '../../../core/plans/plan';
import {
  TRACKING_SPECS,
  defaultValue,
  fieldMax,
  fieldMin,
  fieldStep,
  type SetField,
  type TrackingType,
} from '../../../core/plans/set-fields';
import { Icon } from '../../../shared/icon/icon';
import { NumberInput } from '../../../shared/ui/number-input/number-input';

/** Was eine Satzkarte über die Planübung wissen muss; dieselbe Schnittstelle nutzt später das Training (#68, #69). */
export interface SetCardContext {
  readonly type: TrackingType;
  readonly unit: WeightUnit;
  /** Gewichtsschritt in der Anzeigeeinheit (Standard je Equipment-Klasse, Gerätewerte ab #86). */
  readonly weightStep: number;
  readonly intensityUnit: IntensityUnit;
  /** Einseitig zeigt die linke Seite keine Pause, weil die Seite sofort wechselt. */
  readonly showRest: boolean;
}

/** Übersetzungsschlüssel der Beschriftung eines Felds je Erfassungsart (lang für Screenreader, kurz als Einheit). */
export function fieldKey(field: SetField, type: TrackingType, form: 'label' | 'short'): string {
  const base = `plans.config.${form}.${field}`;
  if (field === 'weightKg') return `${base}.${TRACKING_SPECS[type].weightRole ?? 'load'}`;
  if (field === 'durationSeconds') return `${base}.${type}`;
  if (field === 'restSeconds') return `${base}.${type === 'interval' ? 'interval' : 'default'}`;
  return base;
}

/**
 * Ein Wert einer Satzkarte als kompakte Zahleneingabe: Gewicht in der gewählten Einheit (gespeichert in kg, FR-06),
 * Zeiten als „m:ss“. Optionale Werte lassen sich wieder entfernen, dann bleibt das Feld leer.
 */
@Component({
  selector: 'gp-set-value',
  imports: [Icon, NumberInput, TranslatePipe],
  template: `
    <gp-number-input
      compact
      [label]="label()"
      [unit]="unit()"
      [value]="display()"
      [step]="step()"
      [min]="min()"
      [max]="max()"
      [format]="isTime() ? 'duration' : 'number'"
      (valueChange)="update($event)"
    />
    @if (removable()) {
      <button
        class="remove"
        type="button"
        [attr.aria-label]="'plans.config.removeValue' | translate: { label: label() }"
        (click)="changed.emit(without())"
      >
        <gp-icon name="close" />
      </button>
    }
  `,
  styles: `
    :host {
      position: relative;
      display: block;
      min-width: 0;
    }

    .remove {
      position: absolute;
      inset-block-start: calc(var(--gp-space-1) * -1);
      inset-inline-end: calc(var(--gp-space-1) * -1);
      display: grid;
      place-items: center;
      width: 32px;
      height: 32px;
      border: 0;
      border-radius: var(--gp-radius-full);
      background: none;
      color: var(--gp-color-text-muted);
      cursor: pointer;
      --gp-icon-size: 16px;
    }

    /* Trefferfläche 48 px trotz kleinem Symbol */
    .remove::after {
      content: '';
      position: absolute;
      inset: -8px;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class SetValue {
  readonly field = input.required<SetField>();
  readonly set = input.required<SetTemplate>();
  readonly context = input.required<SetCardContext>();
  /** Name des Satzes, z. B. „Satz 2, links“; ergibt mit dem Feld den Namen für Screenreader. */
  readonly row = input.required<string>();
  readonly removable = input(false, { transform: booleanAttribute });
  readonly changed = output<SetTemplate>();

  private readonly translate = inject(TranslateService);

  protected readonly isTime = computed(
    () => this.field() === 'durationSeconds' || this.field() === 'restSeconds',
  );
  protected readonly label = computed(
    () =>
      `${this.row()}: ${this.translate.instant(fieldKey(this.field(), this.context().type, 'label'))}`,
  );
  protected readonly unit = computed(() => {
    const field = this.field();
    if (field === 'weightKg') return this.context().unit;
    if (field === 'intensityValue')
      return this.translate.instant(`plans.config.intensityUnit.${this.context().intensityUnit}`);
    return this.translate.instant(fieldKey(field, this.context().type, 'short'));
  });
  protected readonly display = computed(() => {
    const raw = this.set()[this.field()] ?? defaultValue(this.context().type, this.field());
    return this.field() === 'weightKg' ? kgToUnit(raw, this.context().unit) : raw;
  });
  protected readonly step = computed(() =>
    this.field() === 'weightKg'
      ? this.context().weightStep
      : fieldStep(this.field(), this.context().type),
  );
  protected readonly min = computed(() => fieldMin(this.field()));
  protected readonly max = computed(() => {
    const max = fieldMax(this.field());
    return this.field() === 'weightKg' ? kgToUnit(max, this.context().unit) : max;
  });

  protected update(value: number): void {
    const field = this.field();
    const stored =
      field === 'weightKg'
        ? unitToKg(value, this.context().unit)
        : field === 'distanceMeters' || field === 'intensityValue'
          ? Math.round(value * 10) / 10
          : Math.round(value);
    const next: Record<string, unknown> = { ...this.set(), [field]: stored };
    if (field === 'intensityValue') next['intensityUnit'] = this.context().intensityUnit;
    this.changed.emit(next as SetTemplate);
  }

  protected without(): SetTemplate {
    const next: Record<string, unknown> = { ...this.set() };
    delete next[this.field()];
    if (this.field() === 'intensityValue') delete next['intensityUnit'];
    return next as SetTemplate;
  }
}

/** Schaltfläche „+ Zusatzgewicht“ für einen leeren optionalen Wert. */
@Component({
  selector: 'gp-set-value-add',
  imports: [Icon, TranslatePipe],
  template: `
    <button class="add" type="button" (click)="add()">
      <gp-icon name="plus" />
      <span
        >{{ fieldLabel() | translate }}<span class="gp-sr-only">, {{ row() }}</span></span
      >
    </button>
  `,
  styles: `
    :host {
      display: block;
      min-width: 0;
    }

    .add {
      display: flex;
      align-items: center;
      justify-content: center;
      gap: var(--gp-space-1);
      width: 100%;
      height: 100%;
      min-height: var(--gp-touch-min);
      padding: var(--gp-space-2);
      border: 1px dashed var(--gp-color-outline);
      border-radius: var(--gp-radius-m);
      background: none;
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
      font-weight: 600;
      cursor: pointer;
      --gp-icon-size: 16px;
    }

    .add:hover {
      color: var(--gp-color-action-text);
      border-color: var(--gp-color-action);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class SetValueAdd {
  readonly field = input.required<SetField>();
  readonly set = input.required<SetTemplate>();
  readonly context = input.required<SetCardContext>();
  readonly row = input.required<string>();
  readonly changed = output<SetTemplate>();

  protected readonly fieldLabel = computed(() =>
    fieldKey(this.field(), this.context().type, 'label'),
  );

  protected add(): void {
    const next: Record<string, unknown> = {
      ...this.set(),
      [this.field()]: defaultValue(this.context().type, this.field()),
    };
    if (this.field() === 'intensityValue') next['intensityUnit'] = this.context().intensityUnit;
    this.changed.emit(next as SetTemplate);
  }
}

/**
 * Gemeinsame Schnittstelle der Satzkarten je Erfassungsart (Artboard `Konfigurator`): bekommt einen Satz und den
 * Kontext und meldet jede Änderung als neuen Satz. Der Konfigurator rahmt die Karte (Titel, Kopieren, Entfernen).
 */
@Directive()
export abstract class SetCard {
  readonly set = input.required<SetTemplate>();
  readonly context = input.required<SetCardContext>();
  readonly row = input.required<string>();
  readonly changed = output<SetTemplate>();

  protected has(field: SetField): boolean {
    return this.set()[field] !== undefined;
  }
}

/** Gemeinsame Stile: Werte nebeneinander, auf schmalen Geräten umbrechend. */
export const SET_CARD_STYLES = `
  :host {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(104px, 1fr));
    gap: var(--gp-space-3) var(--gp-space-2);
  }
`;
