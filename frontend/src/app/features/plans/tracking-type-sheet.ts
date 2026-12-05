import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { TRACKING_SPECS, type TrackingType } from '../../core/plans/set-fields';
import { Icon } from '../../shared/icon/icon';
import { Switch } from '../../shared/ui/form/switch';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

export interface TrackingTypeSheetData {
  /** Name der Übung für den Untertitel. */
  readonly name: string;
  /** Für die Übung erlaubte Arten (FA-TYPE-03), Standardart zuerst. */
  readonly types: readonly TrackingType[];
  readonly current: TrackingType;
  readonly unilateral: boolean;
  /** Übersetzungsschlüssel des Hinweises unten; ohne gilt die Wahl für die Planübung. */
  readonly note?: string;
  /** Konfigurator (#71): Schalter „Als meine Übungseinstellung merken“ anbieten. */
  readonly remember?: boolean;
}

export interface TrackingTypeChoice {
  readonly type: TrackingType;
  readonly unilateral: boolean;
  /** Die Wahl soll auch als Übungseinstellung gelten (#71). */
  readonly remember?: boolean;
}

/**
 * Bildschirm `Erfassungsart` (#60, docs/04 §5.6): nur die für die Übung erlaubten Arten, je mit einem Satz Erklärung;
 * darunter „Einseitig“ für Arten mit Werten je Seite. Die Wahl gilt für diese Planübung bzw. im Training (#68) für
 * dieses Training; im Konfigurator auf Wunsch zusätzlich als Übungseinstellung (#71).
 */
@Component({
  selector: 'gp-tracking-type-sheet',
  imports: [Icon, Switch, TranslatePipe],
  template: `
    <h2 class="title">{{ 'plans.config.typeSheet.title' | translate }}</h2>
    <p class="lead">{{ 'plans.config.typeSheet.lead' | translate: { name: data.name } }}</p>
    <ul class="options" role="list">
      @for (type of data.types; track type) {
        <li>
          <button
            class="option"
            type="button"
            [class.current]="type === data.current"
            [attr.aria-current]="type === data.current ? 'true' : null"
            [attr.data-type]="type"
            (click)="choose(type)"
          >
            <span class="badge" aria-hidden="true">{{
              'plans.config.typeBadge.' + type | translate
            }}</span>
            <span class="text">
              <span class="name">{{ 'exercises.value.trackingType.' + type | translate }}</span>
              <span class="hint">{{ 'plans.config.typeHint.' + type | translate }}</span>
            </span>
            @if (type === data.current) {
              <gp-icon name="check" class="check" />
            }
          </button>
        </li>
      }
    </ul>
    @if (sides) {
      <gp-switch
        class="sides"
        data-testid="tracking-unilateral"
        [label]="'plans.config.typeSheet.unilateral' | translate"
        [hint]="'plans.config.typeSheet.unilateralHint' | translate"
        [value]="data.unilateral"
        (valueChange)="toggleSides($event)"
      />
    }
    @if (data.remember) {
      <gp-switch
        class="sides"
        data-testid="tracking-remember"
        [label]="'plans.config.typeSheet.remember' | translate"
        [hint]="'plans.config.typeSheet.rememberHint' | translate"
        [value]="remember()"
        (valueChange)="remember.set($event)"
      />
    }
    <p class="note">{{ data.note ?? 'plans.config.typeSheet.note' | translate }}</p>
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-3);
    }

    .title {
      font: var(--gp-text-title-l);
    }

    .lead,
    .note {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .options {
      display: grid;
      gap: var(--gp-space-2);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .option {
      display: flex;
      align-items: center;
      gap: var(--gp-space-3);
      width: 100%;
      min-height: 64px;
      padding: var(--gp-space-3);
      border: 1px solid var(--gp-color-outline);
      border-radius: var(--gp-radius-l);
      background: var(--gp-color-surface-alt);
      color: var(--gp-color-text);
      text-align: start;
      cursor: pointer;
    }

    .option:hover {
      background:
        linear-gradient(var(--gp-color-action-tint), var(--gp-color-action-tint)),
        var(--gp-color-surface-alt);
    }

    .option.current {
      border-color: var(--gp-color-action);
      box-shadow: var(--gp-glow-action-soft);
    }

    .badge {
      display: grid;
      flex: none;
      place-items: center;
      width: 44px;
      height: 44px;
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-action-tint);
      color: var(--gp-color-action-text);
      font-weight: 700;
    }

    .text {
      display: grid;
      flex: 1;
      gap: 2px;
    }

    .name {
      font: var(--gp-text-body);
      font-weight: 700;
    }

    .hint {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .check {
      color: var(--gp-color-action-text);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class TrackingTypeSheet {
  protected readonly data = inject<TrackingTypeSheetData>(SHEET_DATA);
  private readonly ref = inject<SheetRef<TrackingTypeChoice>>(SheetRef);

  protected readonly sides = TRACKING_SPECS[this.data.current].sides;
  protected readonly remember = signal(false);

  protected choose(type: TrackingType): void {
    this.ref.close(
      this.choice({ type, unilateral: this.data.unilateral && TRACKING_SPECS[type].sides }),
    );
  }

  protected toggleSides(unilateral: boolean): void {
    this.ref.close(this.choice({ type: this.data.current, unilateral }));
  }

  private choice(choice: TrackingTypeChoice): TrackingTypeChoice {
    return this.data.remember && this.remember() ? { ...choice, remember: true } : choice;
  }
}
