import { ChangeDetectionStrategy, Component, forwardRef, input, model } from '@angular/core';
import { NG_VALUE_ACCESSOR } from '@angular/forms';
import { TranslatePipe } from '@ngx-translate/core';

import { ModelValueAccessor } from './value-accessor';

/** Schalter (role="switch"): Zustand zusätzlich als Text „An“/„Aus“, nicht nur über Farbe und Lage. */
@Component({
  selector: 'gp-switch',
  imports: [TranslatePipe],
  template: `
    <label class="switch">
      <span class="text">
        <span class="label">{{ label() }}</span>
        @if (hint()) {
          <span class="hint">{{ hint() }}</span>
        }
      </span>
      <span class="state" aria-hidden="true">{{
        (value() ? 'ui.form.on' : 'ui.form.off') | translate
      }}</span>
      <input
        type="checkbox"
        role="switch"
        class="input"
        [checked]="value()"
        [disabled]="formDisabled() || disabled()"
        (change)="update($any($event.target).checked)"
        (blur)="onTouched()"
      />
      <span class="track" aria-hidden="true"><span class="thumb"></span></span>
    </label>
  `,
  styleUrl: './switch.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
  providers: [{ provide: NG_VALUE_ACCESSOR, useExisting: forwardRef(() => Switch), multi: true }],
})
export class Switch extends ModelValueAccessor<boolean> {
  readonly label = input.required<string>();
  readonly hint = input<string>();
  readonly value = model(false);
  /** Gesperrt ohne Formular (z. B. solange eine Voraussetzung fehlt). */
  readonly disabled = input(false);

  protected emptyValue(): boolean {
    return false;
  }
}
