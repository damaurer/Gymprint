import { ChangeDetectionStrategy, Component, computed, inject, input, output } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { Icon } from '../../shared/icon/icon';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

/** Eine Möglichkeit einer Auswahl; `label` ist schon übersetzt. */
export interface ChoiceOption<T> {
  readonly value: T;
  readonly label: string;
  readonly hint?: string;
}

interface ChoiceSheetData {
  readonly title: string;
  readonly options: readonly ChoiceOption<unknown>[];
  readonly value: unknown;
}

/** Auswahl als Sheet (docs/04 §5.12): eine Liste von Möglichkeiten, die gewählte ist markiert. */
@Component({
  selector: 'gp-choice-sheet',
  imports: [Icon, TranslatePipe],
  template: `
    <h2 class="title">{{ data.title }}</h2>
    <ul class="options" role="list">
      @for (option of data.options; track $index) {
        <li>
          <button
            type="button"
            class="option"
            [attr.aria-current]="option.value === data.value ? 'true' : null"
            (click)="ref.close({ value: option.value })"
          >
            <span class="text">
              <span class="label">{{ option.label }}</span>
              @if (option.hint) {
                <span class="hint">{{ option.hint }}</span>
              }
            </span>
            @if (option.value === data.value) {
              <gp-icon name="check" />
              <span class="gp-sr-only">{{ 'settings.choice.selected' | translate }}</span>
            }
          </button>
        </li>
      }
    </ul>
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-4);
    }

    .title {
      font: var(--gp-text-title-l);
    }

    .options {
      display: grid;
      gap: var(--gp-space-1);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .option {
      display: flex;
      align-items: center;
      gap: var(--gp-space-3);
      width: 100%;
      min-height: var(--gp-touch-min);
      padding: var(--gp-space-2) var(--gp-space-3);
      border: 1px solid transparent;
      border-radius: var(--gp-radius-m);
      background: none;
      color: var(--gp-color-text);
      font: var(--gp-text-body);
      text-align: start;
      cursor: pointer;
    }

    .option:hover {
      background: var(--gp-color-surface-alt);
    }

    .option[aria-current='true'] {
      border-color: var(--gp-color-action);
      color: var(--gp-color-text-strong);
    }

    .option gp-icon {
      color: var(--gp-color-action);
    }

    .text {
      display: grid;
      flex: 1;
    }

    .hint {
      color: var(--gp-color-text-muted);
      font: var(--gp-text-body-s);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ChoiceSheet {
  protected readonly data = inject<ChoiceSheetData>(SHEET_DATA);
  protected readonly ref = inject<SheetRef<{ value: unknown }>>(SheetRef);
}

/**
 * Zeile einer Auswahl in den Einstellungen: Beschriftung links, gewählter Wert rechts, öffnet ein
 * Sheet mit allen Möglichkeiten (docs/04 §5.12).
 */
@Component({
  selector: 'gp-choice-row',
  imports: [Icon],
  template: `
    <button type="button" class="row" aria-haspopup="dialog" (click)="open()">
      <span class="text">
        <span class="label">{{ label() }}</span>
        @if (hint()) {
          <span class="hint">{{ hint() }}</span>
        }
      </span>
      <span class="value">{{ current() }}</span>
      <gp-icon name="chevron-right" />
    </button>
  `,
  styles: `
    .row {
      display: flex;
      align-items: center;
      gap: var(--gp-space-3);
      width: 100%;
      min-height: var(--gp-touch-min);
      padding: 0;
      border: 0;
      background: none;
      color: var(--gp-color-text);
      font: var(--gp-text-body);
      text-align: start;
      cursor: pointer;
    }

    .text {
      display: grid;
      flex: 1;
    }

    .hint {
      color: var(--gp-color-text-muted);
      font: var(--gp-text-body-s);
    }

    .value {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    gp-icon {
      color: var(--gp-color-text-muted);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ChoiceRow<T> {
  private readonly sheets = inject(SheetService);

  readonly label = input.required<string>();
  readonly hint = input<string>();
  readonly options = input.required<readonly ChoiceOption<T>[]>();
  readonly value = input.required<T>();
  readonly valueChange = output<T>();

  protected readonly current = computed(
    () => this.options().find((option) => option.value === this.value())?.label ?? '',
  );

  protected async open(): Promise<void> {
    const handle = this.sheets.open<{ value: T }, ChoiceSheetData, ChoiceSheet>(ChoiceSheet, {
      label: this.label(),
      data: { title: this.label(), options: this.options(), value: this.value() },
    });
    const result = await handle.result;
    if (result && result.value !== this.value()) this.valueChange.emit(result.value);
  }
}
