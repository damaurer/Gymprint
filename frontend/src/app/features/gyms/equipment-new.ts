import { BreakpointObserver } from '@angular/cdk/layout';
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  input,
  signal,
  untracked,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { map } from 'rxjs';

import {
  DEFAULT_EQUIPMENT_TYPES,
  EQUIPMENT_LIMITS,
  EQUIPMENT_TYPE_IDS,
  type EquipmentType,
  WEIGHT_KINDS,
  type WeightKind,
  blankToNull,
} from '../../core/gyms/equipment';
import { EquipmentStore } from '../../core/gyms/equipment.service';
import { GymStore } from '../../core/gyms/gym.service';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { Field, Input } from '../../shared/ui/form/field';
import { NumberInput } from '../../shared/ui/number-input/number-input';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { EquipmentText } from './equipment-text';
import { ExerciseChooser } from './exercise-chooser';
import { WeightRange, rangeInvalid } from './weight-range';

type Step = 1 | 2 | 3;

interface AdjustmentRow {
  readonly key: number;
  name: string;
  steps: string;
}

/**
 * Bildschirm `GeraetNeu` (#84, FA-GYM-31, FA-GYM-33): ein neues Gerät in drei Schritten, auf dem Smartphone je ein
 * Bildschirm, ab Tablet quer als Abschnitte einer Seite. (1) Bezeichnung und Art als große Auswahlkarten; (2)
 * Gewichtsbereich und Schrittweite (überspringbar), verstellbare Punkte, Hersteller und Modell als Text; (3) Übungen
 * zuordnen: Chips oben, Suche, darunter die nach der Art vorsortierte Bibliothek, keine automatische Zuordnung. Eine
 * fehlende Übung wird inline als eigene Übung angelegt und dann für alle vorgeschlagen (FA-EXER-10). Ohne Übungen
 * speichern ergibt „Übungen fehlen“. Gespeichert wird über die Warteschlange, auch offline.
 */
@Component({
  selector: 'gp-equipment-new',
  imports: [Button, ExerciseChooser, Field, Icon, Input, NumberInput, TranslatePipe, WeightRange],
  template: `
    @if (!wide()) {
      <p class="step">{{ 'gyms.newEquipment.step' | translate: { step: step(), total: 3 } }}</p>
    }

    @if (wide() || step() === 1) {
      <section class="section" aria-labelledby="equipment-new-1">
        <h2 id="equipment-new-1" class="title">{{ 'gyms.newEquipment.titleName' | translate }}</h2>
        <gp-field
          [label]="'gyms.newEquipment.name' | translate"
          [required]="true"
          [error]="nameError()"
        >
          <input
            gpInput
            type="text"
            autocomplete="off"
            maxlength="200"
            data-testid="equipment-name"
            [value]="name()"
            (input)="name.set($any($event.target).value)"
          />
        </gp-field>
        <fieldset class="types">
          <legend class="label">{{ 'gyms.newEquipment.type' | translate }}</legend>
          @for (id of typeIds; track id) {
            <label class="type" [class.selected]="typeId() === id">
              <input
                type="radio"
                name="equipment-type"
                [value]="id"
                [checked]="typeId() === id"
                (change)="typeId.set(id)"
              />
              <span class="type-name">{{ 'gyms.type.' + id | translate }}</span>
              <span class="type-hint">{{ 'gyms.typeHint.' + id | translate }}</span>
            </label>
          }
        </fieldset>
        @if (typeError(); as error) {
          <p class="error" role="alert">{{ error }}</p>
        }
      </section>
    }

    @if (wide() || step() === 2) {
      <section class="section" aria-labelledby="equipment-new-2">
        <h2 id="equipment-new-2" class="title">
          {{ 'gyms.newEquipment.titleWeights' | translate }}
        </h2>
        <p class="hint">{{ 'gyms.newEquipment.weightsHint' | translate }}</p>
        <gp-weight-range [(min)]="weightMin" [(max)]="weightMax" [(step)]="weightStep" />
        <gp-field [label]="'gyms.newEquipment.weightKind' | translate">
          <select
            gpInput
            [value]="weightKind() ?? ''"
            (change)="setWeightKind($any($event.target).value)"
          >
            <option value="">{{ 'gyms.newEquipment.weightKindNone' | translate }}</option>
            @for (kind of weightKinds; track kind) {
              <option [value]="kind">{{ 'gyms.weightKind.' + kind | translate }}</option>
            }
          </select>
        </gp-field>
        <gp-number-input
          [label]="'gyms.equipment.quantityLabel' | translate"
          [unit]="'gyms.equipment.quantityUnit' | translate"
          [min]="1"
          [max]="maxQuantity"
          [value]="quantity()"
          (valueChange)="quantity.set($event)"
        />
        <gp-field
          [label]="'gyms.equipment.area' | translate"
          [hint]="'gyms.equipment.areaHint' | translate"
        >
          <input
            gpInput
            type="text"
            maxlength="100"
            [value]="area()"
            (input)="area.set($any($event.target).value)"
          />
        </gp-field>
        <div class="adjustments">
          <h3 class="label">{{ 'gyms.newEquipment.adjustments' | translate }}</h3>
          @for (row of adjustments(); track row.key; let i = $index) {
            <div class="adjustment">
              <gp-field [label]="'gyms.newEquipment.adjustmentName' | translate">
                <input
                  gpInput
                  type="text"
                  maxlength="100"
                  [value]="row.name"
                  (input)="row.name = $any($event.target).value"
                />
              </gp-field>
              <gp-field [label]="'gyms.newEquipment.adjustmentSteps' | translate">
                <input
                  gpInput
                  type="text"
                  maxlength="100"
                  [value]="row.steps"
                  (input)="row.steps = $any($event.target).value"
                />
              </gp-field>
              <button
                gpButton="icon"
                type="button"
                [attr.aria-label]="
                  'gyms.newEquipment.adjustmentRemove' | translate: { index: i + 1 }
                "
                (click)="removeAdjustment(row.key)"
              >
                <gp-icon name="trash" />
              </button>
            </div>
          }
          @if (adjustments().length < maxAdjustments) {
            <button gpButton="text" type="button" (click)="addAdjustment()">
              <gp-icon name="plus" />{{ 'gyms.newEquipment.adjustmentAdd' | translate }}
            </button>
          }
        </div>
        <div class="row">
          <gp-field [label]="'gyms.newEquipment.manufacturer' | translate">
            <input
              gpInput
              type="text"
              maxlength="200"
              [value]="manufacturer()"
              (input)="manufacturer.set($any($event.target).value)"
            />
          </gp-field>
          <gp-field [label]="'gyms.newEquipment.model' | translate">
            <input
              gpInput
              type="text"
              maxlength="200"
              [value]="modelText()"
              (input)="modelText.set($any($event.target).value)"
            />
          </gp-field>
        </div>
      </section>
    }

    @if (wide() || step() === 3) {
      <section class="section" aria-labelledby="equipment-new-3">
        <h2 id="equipment-new-3" class="title">
          {{ 'gyms.newEquipment.titleExercises' | translate }}
        </h2>
        <p class="sub">{{ summary() }}</p>
        <gp-exercise-chooser
          [(selected)]="chosenIds"
          [typeId]="typeId()"
          [libraryEquipment]="libraryEquipment()"
        />
      </section>
    }

    <div class="footer">
      @if (wide() || step() === 3) {
        <p class="count" role="status" data-testid="equipment-new-count">{{ countText() }}</p>
      }
      <div class="actions">
        @if (!wide() && step() > 1) {
          <button gpButton="text" type="button" (click)="back()">
            {{ 'gyms.newEquipment.back' | translate }}
          </button>
        }
        @if (!wide() && step() === 2) {
          <button gpButton="text" type="button" (click)="step.set(3)">
            {{ 'gyms.newEquipment.skip' | translate }}
          </button>
        }
        @if (!wide() && step() < 3) {
          <button gpButton="primary" type="button" data-testid="equipment-next" (click)="next()">
            {{ 'gyms.newEquipment.next' | translate }}
          </button>
        } @else {
          <button
            gpButton="primary"
            type="button"
            data-testid="equipment-new-save"
            [disabled]="busy()"
            (click)="save()"
          >
            {{ 'gyms.newEquipment.save' | translate }}
          </button>
        }
      </div>
    </div>
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-5);
      max-width: 48rem;
    }

    .step,
    .label {
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      color: var(--gp-color-text-muted);
    }

    .section {
      display: grid;
      gap: var(--gp-space-4);
    }

    .title {
      font: var(--gp-text-title-l);
    }

    .hint,
    .sub,
    .meta,
    .type-hint {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .error {
      color: var(--gp-color-error-text);
    }

    .types {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(9rem, 1fr));
      gap: var(--gp-space-3);
      margin: 0;
      padding: 0;
      border: 0;
    }

    .types legend {
      margin-bottom: var(--gp-space-2);
    }

    .type {
      position: relative;
      display: grid;
      gap: var(--gp-space-1);
      min-height: 5rem;
      padding: var(--gp-space-4);
      border: 1px solid var(--gp-color-outline);
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface-alt);
      cursor: pointer;
    }

    .type.selected {
      border-color: var(--gp-color-action);
      background:
        linear-gradient(var(--gp-color-action-tint), var(--gp-color-action-tint)),
        var(--gp-color-surface);
    }

    .type:focus-within {
      outline: 2px solid var(--gp-color-action);
      outline-offset: 2px;
    }

    .type input {
      position: absolute;
      opacity: 0;
      pointer-events: none;
    }

    .type-name {
      font: var(--gp-text-title-m);
    }

    .adjustments {
      display: grid;
      gap: var(--gp-space-2);
      justify-items: start;
    }

    .adjustment,
    .row {
      display: flex;
      flex-wrap: wrap;
      align-items: end;
      gap: var(--gp-space-3);
      width: 100%;
    }

    .adjustment gp-field,
    .row gp-field {
      flex: 1 1 12rem;
    }

    .footer {
      position: sticky;
      bottom: 0;
      display: grid;
      gap: var(--gp-space-2);
      padding: var(--gp-space-3) 0;
      background: var(--gp-color-ground);
    }

    .count {
      color: var(--gp-color-action-text);
      font-weight: 600;
    }

    .actions {
      display: flex;
      flex-wrap: wrap;
      justify-content: flex-end;
      gap: var(--gp-space-3);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class EquipmentNew {
  private readonly equipment = inject(EquipmentStore);
  private readonly gyms = inject(GymStore);
  private readonly router = inject(Router);
  private readonly toast = inject(ToastService);
  private readonly translate = inject(TranslateService);
  private readonly equipmentText = inject(EquipmentText);

  /** Routenparameter: Gym. */
  readonly id = input.required<string>();
  /** `?return=setup`: zurück zur Geräteliste beim Einrichten. */
  private readonly returnTo: string | null;

  protected readonly wide = toSignal(
    inject(BreakpointObserver)
      .observe('(min-width: 900px)')
      .pipe(map((state) => state.matches)),
    { initialValue: false },
  );

  protected readonly typeIds = EQUIPMENT_TYPE_IDS;
  protected readonly weightKinds = WEIGHT_KINDS;
  protected readonly maxQuantity = EQUIPMENT_LIMITS.quantity;
  protected readonly maxAdjustments = EQUIPMENT_LIMITS.adjustments;

  protected readonly step = signal<Step>(1);
  protected readonly submitted = signal(false);
  protected readonly busy = signal(false);
  protected readonly name = signal('');
  protected readonly typeId = signal<string | null>(null);
  protected readonly weightMin = signal<number | null>(null);
  protected readonly weightMax = signal<number | null>(null);
  protected readonly weightStep = signal<number | null>(null);
  protected readonly weightKind = signal<WeightKind | null>(null);
  protected readonly quantity = signal(1);
  protected readonly area = signal('');
  protected readonly manufacturer = signal('');
  protected readonly modelText = signal('');
  protected readonly adjustments = signal<AdjustmentRow[]>([]);
  protected readonly chosenIds = signal<readonly string[]>([]);
  private readonly types = signal<readonly EquipmentType[]>(DEFAULT_EQUIPMENT_TYPES);
  private readonly gymName = signal<string | null>(null);
  private nextKey = 0;

  protected readonly nameError = computed(() =>
    this.submitted() && this.name().trim() === ''
      ? this.text('gyms.newEquipment.nameRequired')
      : null,
  );
  protected readonly typeError = computed(() =>
    this.submitted() && this.typeId() === null ? this.text('gyms.newEquipment.typeRequired') : null,
  );

  protected readonly libraryEquipment = computed(
    () => this.types().find((item) => item.id === this.typeId())?.libraryEquipment ?? [],
  );

  /** „Kabelzug · 2,5–80 kg“ wie im Artboard. */
  protected readonly summary = computed(() => {
    const parts = [this.name().trim() || this.text('gyms.newEquipment.unnamed')];
    if (this.typeId()) parts.push(this.text(`gyms.type.${this.typeId()}`));
    const min = this.weightMin();
    const max = this.weightMax();
    if (min !== null && max !== null)
      parts.push(this.text('gyms.equipment.range', { min: this.kg(min), max: this.kg(max) }));
    return parts.join(' · ');
  });

  protected readonly countText = computed(() => {
    const count = this.chosenIds().length;
    const gym = this.gymName() ?? '';
    if (count === 0) return this.text('gyms.newEquipment.countNone');
    return this.text(count === 1 ? 'gyms.newEquipment.countOne' : 'gyms.newEquipment.count', {
      count,
      gym,
    });
  });

  constructor() {
    // `?name=` aus der Gerätesuche, `?area=` vorbelegt, `?return=setup`
    const query = inject(ActivatedRoute).snapshot.queryParamMap;
    this.name.set(query.get('name') ?? '');
    this.area.set(query.get('area') ?? '');
    this.returnTo = query.get('return');
    void this.equipment.types().then((types) => this.types.set(types));
    effect(() => {
      const id = this.id();
      untracked(
        () =>
          void this.gyms
            .load(id)
            .then((loaded) => this.gymName.set(loaded?.gym.name ?? null))
            .catch(() => undefined),
      );
    });
  }

  protected setWeightKind(value: string): void {
    this.weightKind.set(
      (WEIGHT_KINDS as readonly string[]).includes(value) ? (value as WeightKind) : null,
    );
  }

  protected addAdjustment(): void {
    this.adjustments.update((rows) => [...rows, { key: this.nextKey++, name: '', steps: '' }]);
  }

  protected removeAdjustment(key: number): void {
    this.adjustments.update((rows) => rows.filter((row) => row.key !== key));
  }

  protected next(): void {
    if (this.step() === 1) {
      this.submitted.set(true);
      if (!this.firstStepValid()) return;
      this.step.set(2);
      return;
    }
    if (rangeInvalid(this.weightMin(), this.weightMax())) return;
    this.step.set(3);
  }

  protected back(): void {
    if (this.step() > 1) this.step.set((this.step() - 1) as Step);
  }

  protected async save(): Promise<void> {
    this.submitted.set(true);
    if (!this.firstStepValid()) {
      if (!this.wide()) this.step.set(1);
      return;
    }
    if (rangeInvalid(this.weightMin(), this.weightMax())) {
      if (!this.wide()) this.step.set(2);
      return;
    }
    this.busy.set(true);
    try {
      const gymId = this.id();
      const name = this.name().trim();
      await this.equipment.create(
        gymId,
        {
          name,
          typeId: this.typeId()!,
          manufacturerText: blankToNull(this.manufacturer()),
          modelText: blankToNull(this.modelText()),
          weightKind: this.weightKind(),
          weightMin: this.weightMin(),
          weightMax: this.weightMax(),
          weightStep: this.weightStep(),
          adjustments: this.adjustments().map((row) => ({
            name: row.name,
            steps: blankToNull(row.steps),
          })),
          exerciseIds: this.chosenIds(),
        },
        { quantity: this.quantity(), area: blankToNull(this.area()) },
      );
      this.toast.show(
        this.text(
          this.chosenIds().length === 0
            ? 'gyms.newEquipment.savedMissing'
            : 'gyms.newEquipment.saved',
          { name },
        ),
      );
      await this.router.navigate(
        this.returnTo === 'setup' ? ['/gyms', gymId, 'setup'] : ['/gyms', gymId],
        { replaceUrl: true },
      );
    } finally {
      this.busy.set(false);
    }
  }

  private firstStepValid(): boolean {
    return this.name().trim() !== '' && this.typeId() !== null;
  }

  private kg(value: number): string {
    return this.equipmentText.kg(value);
  }

  private text(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
