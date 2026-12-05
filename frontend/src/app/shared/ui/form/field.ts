import {
  ChangeDetectionStrategy,
  Component,
  Directive,
  computed,
  contentChild,
  effect,
  input,
  signal,
} from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

let nextId = 0;

/**
 * Natives Eingabeelement im Gymprint-Stil: <input gpInput>, <textarea gpInput>, <select gpInput>,
 * auch <input type="time" gpInput> (öffnet die Systemauswahl). Id, aria-describedby und
 * aria-invalid setzt das umgebende gp-field.
 */
@Directive({
  selector: 'input[gpInput], textarea[gpInput], select[gpInput]',
  host: {
    class: 'gp-input',
    '[id]': 'id()',
    '[attr.aria-describedby]': 'describedBy()',
    '[attr.aria-invalid]': 'invalid() || null',
    '[attr.aria-required]': 'required() || null',
  },
})
export class Input {
  readonly id = signal(`gp-input-${nextId++}`);
  readonly describedBy = signal<string | null>(null);
  readonly invalid = signal(false);
  readonly required = signal(false);
}

/**
 * Formularfeld (docs/04 §6): Beschriftung oben, Pflichtfeld im Text gekennzeichnet, Hinweis und
 * Fehler unter dem Feld und per aria-describedby verknüpft. Der Fehler steht in einem Live-Bereich,
 * damit Screenreader ihn ansagen, sobald er erscheint.
 */
@Component({
  selector: 'gp-field',
  imports: [TranslatePipe],
  template: `
    <label class="label" [for]="control()?.id()">
      {{ label() }}
      @if (required()) {
        <span class="required">({{ 'ui.form.required' | translate }})</span>
      }
    </label>
    <ng-content />
    @if (hint()) {
      <span class="hint" [id]="hintId">{{ hint() }}</span>
    }
    <span class="error" [id]="errorId" aria-live="polite">{{ error() }}</span>
  `,
  styleUrl: './field.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { '[class.invalid]': '!!error()' },
})
export class Field {
  readonly label = input.required<string>();
  readonly hint = input<string>();
  /** Übersetzte Fehlermeldung; leer oder null heißt gültig. */
  readonly error = input<string | null>();
  readonly required = input(false);

  protected readonly control = contentChild(Input);
  protected readonly hintId = `gp-field-hint-${nextId}`;
  protected readonly errorId = `gp-field-error-${nextId++}`;

  private readonly describedBy = computed(
    () =>
      [this.hint() ? this.hintId : null, this.error() ? this.errorId : null]
        .filter(Boolean)
        .join(' ') || null,
  );

  constructor() {
    // Verknüpft Hinweis, Fehler und Pflicht mit dem Eingabeelement, bei jeder Änderung neu.
    effect(() => {
      const control = this.control();
      if (!control) return;
      control.describedBy.set(this.describedBy());
      control.invalid.set(!!this.error());
      control.required.set(this.required());
    });
  }
}
