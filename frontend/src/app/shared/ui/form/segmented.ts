import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  forwardRef,
  inject,
  input,
  model,
} from '@angular/core';
import { NG_VALUE_ACCESSOR } from '@angular/forms';

import { Icon } from '../../icon/icon';
import { ModelValueAccessor } from './value-accessor';

export interface SegmentOption {
  readonly value: string;
  /** Übersetzter Text. */
  readonly label: string;
}

/**
 * Segmentauswahl als Radiogruppe: Pfeiltasten wechseln und wählen, nur das gewählte Segment ist in
 * der Tab-Reihenfolge. Die Wahl zeigt zusätzlich ein Häkchen.
 */
@Component({
  selector: 'gp-segmented',
  imports: [Icon],
  template: `
    <div class="group" role="radiogroup" [attr.aria-label]="label()">
      @for (option of options(); track option.value) {
        <button
          type="button"
          (keydown)="onKeydown($event)"
          role="radio"
          class="segment"
          [attr.aria-checked]="option.value === value()"
          [tabIndex]="option.value === value() || (!value() && $first) ? 0 : -1"
          [disabled]="formDisabled()"
          (click)="update(option.value)"
          (blur)="onTouched()"
        >
          @if (option.value === value()) {
            <gp-icon name="check" class="check" />
          }
          {{ option.label }}
        </button>
      }
    </div>
  `,
  styleUrl: './segmented.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
  providers: [
    { provide: NG_VALUE_ACCESSOR, useExisting: forwardRef(() => Segmented), multi: true },
  ],
})
export class Segmented extends ModelValueAccessor<string | null> {
  readonly label = input.required<string>();
  readonly options = input.required<readonly SegmentOption[]>();
  readonly value = model<string | null>(null);

  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);

  protected onKeydown(event: KeyboardEvent): void {
    const options = this.options();
    const current = Math.max(
      0,
      options.findIndex((option) => option.value === this.value()),
    );
    const moves: Record<string, number> = {
      ArrowRight: current + 1,
      ArrowDown: current + 1,
      ArrowLeft: current - 1,
      ArrowUp: current - 1,
      Home: 0,
      End: options.length - 1,
    };
    if (!(event.key in moves)) return;
    event.preventDefault();
    const next = (moves[event.key] + options.length) % options.length;
    this.update(options[next].value);
    queueMicrotask(() =>
      this.host.nativeElement.querySelectorAll<HTMLElement>('[role="radio"]')[next]?.focus(),
    );
  }

  protected emptyValue(): string | null {
    return null;
  }
}
