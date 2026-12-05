import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { Icon } from '../../shared/icon/icon';
import { IconName } from '../../shared/icon/icon-names';
import { Button } from '../../shared/ui/button/button';
import { Field, Input } from '../../shared/ui/form/field';
import { Segmented } from '../../shared/ui/form/segmented';
import { NumberInput } from '../../shared/ui/number-input/number-input';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

/** Nachbau des Artboards „PlanMenue“ aus Basisbausteinen (#35). */
@Component({
  selector: 'gp-dev-plan-menu',
  imports: [Icon, TranslatePipe],
  template: `
    <div class="head">
      <span class="eyebrow">{{ 'devUi.sample.plan' | translate }}</span>
      <h2 class="title">{{ data }}</h2>
    </div>
    <div class="actions">
      @for (action of actions; track action.key) {
        <button
          type="button"
          class="action"
          [class.danger]="action.key === 'delete'"
          (click)="ref.close(action.key)"
        >
          <span class="icon"><gp-icon [name]="action.icon" /></span>
          <span class="text">{{ 'devUi.sample.' + action.key | translate }}</span>
        </button>
      }
    </div>
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-4);
    }
    .eyebrow {
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      color: var(--gp-color-text-muted);
      text-transform: uppercase;
    }
    .title {
      font: var(--gp-text-title-l);
    }
    .actions {
      display: grid;
      gap: var(--gp-space-2);
    }
    .action {
      display: flex;
      align-items: center;
      gap: var(--gp-space-3);
      min-height: var(--gp-touch-training);
      padding: var(--gp-space-2) var(--gp-space-4);
      border: 0;
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface-alt);
      color: var(--gp-color-text);
      font: var(--gp-text-body);
      text-align: left;
    }
    .action.danger {
      color: var(--gp-color-error-text);
    }
    .icon {
      display: grid;
      place-items: center;
      width: 36px;
      height: 36px;
      border-radius: var(--gp-radius-s);
      background: var(--gp-color-control);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class DevPlanMenu {
  protected readonly data = inject<string>(SHEET_DATA);
  protected readonly ref = inject(SheetRef);
  protected readonly actions: readonly { key: string; icon: IconName }[] = [
    { key: 'edit', icon: 'edit' },
    { key: 'duplicate', icon: 'copy' },
    { key: 'share', icon: 'share' },
    { key: 'export', icon: 'download' },
    { key: 'delete', icon: 'trash' },
  ];
}

/** Nachbau des Artboards „ErnaehrungEintrag“ aus Basisbausteinen (#35). */
@Component({
  selector: 'gp-dev-nutrition-entry',
  imports: [Button, Field, Input, NumberInput, Segmented, TranslatePipe],
  template: `
    <h2 class="title">{{ 'devUi.sample.nutritionTitle' | translate }}</h2>
    <gp-segmented
      [label]="'devUi.sample.meal' | translate"
      [options]="[
        { value: 'breakfast', label: 'devUi.sample.breakfast' | translate },
        { value: 'lunch', label: 'devUi.sample.lunch' | translate },
        { value: 'dinner', label: 'devUi.sample.dinner' | translate },
        { value: 'snack', label: 'devUi.sample.snack' | translate },
      ]"
      [(value)]="meal"
    />
    <gp-field
      [label]="'devUi.sample.food' | translate"
      [required]="true"
      [error]="touched() && !food() ? ('error.field.notBlank' | translate) : null"
    >
      <input
        gpInput
        type="text"
        [value]="food()"
        (input)="food.set($any($event.target).value)"
        (blur)="touched.set(true)"
      />
    </gp-field>
    <gp-number-input
      [label]="'devUi.sample.calories' | translate"
      unit="kcal"
      [step]="10"
      [max]="5000"
      [(value)]="calories"
    />
    <gp-field [label]="'devUi.sample.time' | translate">
      <input gpInput type="time" value="12:30" />
    </gp-field>
    <button gpButton type="button" size="training" (click)="save()">
      {{ 'devUi.sample.save' | translate }}
    </button>
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-4);
    }
    .title {
      font: var(--gp-text-title-l);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class DevNutritionEntry {
  private readonly ref = inject(SheetRef);
  protected readonly meal = signal<string | null>('lunch');
  protected readonly food = signal('');
  protected readonly touched = signal(false);
  protected readonly calories = signal(450);

  protected save(): void {
    this.touched.set(true);
    if (this.food()) this.ref.close(this.food());
  }
}
