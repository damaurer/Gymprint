import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { MAX_SKIP_NOTE, SKIP_REASONS, type SkipReason } from '../../core/workout/workout';
import { Field, Input } from '../../shared/ui/form/field';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

export interface SkipSheetData {
  /** Name der Übung für den Untertitel. */
  readonly name: string;
}

export interface SkipChoice {
  readonly reason: SkipReason;
  readonly note?: string;
}

/**
 * Bildschirm `TrainingUeberspringen` (#72, docs/04 §5.19): große Schaltflächen je Grund, ein Tippen überspringt; die
 * Notiz darüber ist freiwillig. „Gerät belegt“, „Gerät defekt“ und „Nicht vorhanden“ stehen zuerst, „Einfach
 * überspringen“ zuletzt.
 */
@Component({
  selector: 'gp-skip-sheet',
  imports: [Field, Input, TranslatePipe],
  template: `
    <h2 class="title">{{ 'workout.skip.title' | translate }}</h2>
    <p class="lead">{{ 'workout.skip.lead' | translate: { name: data.name } }}</p>
    <gp-field [label]="'workout.skip.noteLabel' | translate">
      <input
        gpInput
        type="text"
        data-testid="skip-note"
        [attr.maxlength]="maxNote"
        [placeholder]="'workout.skip.notePlaceholder' | translate"
        [value]="note()"
        (input)="noted($event)"
      />
    </gp-field>
    <ul class="reasons" role="list">
      @for (reason of reasons; track reason) {
        <li [class.wide]="reason === 'other'">
          <button
            type="button"
            class="reason"
            [class.plain]="reason === 'other'"
            [attr.data-reason]="reason"
            (click)="choose(reason)"
          >
            {{ 'workout.skip.reason.' + reason | translate }}
          </button>
        </li>
      }
    </ul>
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-3);
    }

    .title {
      font: var(--gp-text-title-l);
    }

    .lead {
      margin: 0;
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .reasons {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: var(--gp-space-2);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .wide {
      grid-column: 1 / -1;
    }

    .reason {
      width: 100%;
      min-height: 64px;
      padding: var(--gp-space-3);
      border: 1px solid var(--gp-color-outline);
      border-radius: var(--gp-radius-l);
      background: var(--gp-color-surface-alt);
      color: var(--gp-color-text);
      font: var(--gp-text-body);
      font-weight: 600;
      cursor: pointer;
    }

    .reason:hover {
      background:
        linear-gradient(var(--gp-color-action-tint), var(--gp-color-action-tint)),
        var(--gp-color-surface-alt);
    }

    .reason.plain {
      border-style: dashed;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class SkipSheet {
  protected readonly data = inject<SkipSheetData>(SHEET_DATA);
  private readonly ref = inject<SheetRef<SkipChoice>>(SheetRef);

  protected readonly reasons = SKIP_REASONS;
  protected readonly maxNote = MAX_SKIP_NOTE;
  protected readonly note = signal('');

  protected noted(event: Event): void {
    this.note.set((event.target as HTMLInputElement).value);
  }

  protected choose(reason: SkipReason): void {
    const note = this.note().trim();
    this.ref.close(note ? { reason, note } : { reason });
  }
}
