import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  afterNextRender,
  computed,
  input,
  output,
  signal,
  viewChild,
} from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { CODE_LENGTH, normalizeCode } from '../../core/rivals/rival-pairing';
import { Icon } from '../../shared/icon/icon';

const DIGITS = ['1', '2', '3', '4', '5', '6', '7', '8', '9'] as const;

/**
 * Zahlencode eingeben (#117, Artboard `Zahlencode`, docs/07 11.13): sechs große Felder und eine eigene Zifferntastatur;
 * nach der sechsten Ziffer prüft der Bildschirm den Code sofort. Auf Geräten mit Tastatur nimmt die Feldgruppe
 * Ziffern, Rücktaste und Einfügen direkt an.
 */
@Component({
  selector: 'gp-rival-code-entry',
  imports: [Icon, TranslatePipe],
  template: `
    <div class="entry">
      <p class="intro">{{ 'rivals.connect.code.intro' | translate }}</p>
      <div
        #group
        class="fields"
        role="group"
        tabindex="0"
        data-testid="rival-code-fields"
        [attr.aria-label]="'rivals.connect.code.group' | translate: { count: digits().length }"
        [attr.aria-busy]="busy()"
        (keydown)="onKey($event)"
        (paste)="onPaste($event)"
      >
        @for (slot of slots; track slot) {
          @if (slot === 3) {
            <span class="gap" aria-hidden="true"></span>
          }
          <span class="field" aria-hidden="true" [class.current]="slot === digits().length">
            @if (digits()[slot]; as digit) {
              {{ digit }}
            } @else if (slot === digits().length) {
              <span class="caret"></span>
            }
          </span>
        }
      </div>
      <p class="hint" role="status">
        {{ (busy() ? 'rivals.connect.code.checking' : 'rivals.connect.code.hint') | translate }}
      </p>
      <div class="pad" role="group" [attr.aria-label]="'rivals.connect.code.keypad' | translate">
        @for (digit of keys; track digit) {
          <button
            type="button"
            class="key"
            [attr.data-testid]="'rival-key-' + digit"
            [disabled]="busy()"
            (click)="add(digit)"
          >
            {{ digit }}
          </button>
        }
        <span></span>
        <button
          type="button"
          class="key"
          data-testid="rival-key-0"
          [disabled]="busy()"
          (click)="add('0')"
        >
          0
        </button>
        <button
          type="button"
          class="key plain"
          data-testid="rival-key-delete"
          [attr.aria-label]="'rivals.connect.code.delete' | translate"
          [disabled]="busy()"
          (click)="remove()"
        >
          <gp-icon name="backspace" />
        </button>
      </div>
    </div>
  `,
  styles: `
    :host {
      display: block;
    }
    .entry {
      display: grid;
      gap: var(--gp-space-4);
      max-width: 420px;
      margin-inline: auto;
    }
    .intro {
      margin: 0;
      color: var(--gp-color-text-secondary);
    }
    .fields {
      display: flex;
      justify-content: center;
      gap: var(--gp-space-2);
      border-radius: var(--gp-radius-m);
    }
    .fields:focus-visible {
      outline: 3px solid var(--gp-color-action);
      outline-offset: 4px;
    }
    .gap {
      width: 6px;
    }
    .field {
      display: grid;
      place-items: center;
      width: 50px;
      height: 64px;
      border: 1px solid var(--gp-color-outline);
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface);
      font: var(--gp-text-metric-m);
      font-size: 32px;
      color: var(--gp-color-text-strong);
    }
    .field.current {
      border: 2px solid var(--gp-color-action);
      box-shadow: var(--gp-glow-action-soft);
    }
    .caret {
      width: 2px;
      height: 30px;
      background: var(--gp-color-action);
      animation: blink var(--gp-motion-breathe);
    }
    @keyframes blink {
      50% {
        opacity: 0;
      }
    }
    .hint {
      margin: 0;
      text-align: center;
      font: var(--gp-text-body-s);
      color: var(--gp-color-text-muted);
    }
    .pad {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: var(--gp-space-2);
    }
    .key {
      min-height: var(--gp-touch-training);
      border: 0;
      border-radius: var(--gp-radius-s);
      background: var(--gp-color-control);
      color: var(--gp-color-text-strong);
      font: var(--gp-text-metric-m);
      font-size: 24px;
    }
    .key.plain {
      background: transparent;
      display: grid;
      place-items: center;
    }
    .key:focus-visible {
      outline: 3px solid var(--gp-color-action);
      outline-offset: 2px;
    }
    .key:disabled {
      opacity: 0.5;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RivalCodeEntry {
  readonly busy = input(false);
  /** Alle sechs Ziffern sind da. */
  readonly code = output<string>();

  protected readonly slots = Array.from({ length: CODE_LENGTH }, (_, i) => i);
  protected readonly keys = DIGITS;
  protected readonly digits = signal('');
  protected readonly complete = computed(() => this.digits().length === CODE_LENGTH);
  private readonly group = viewChild.required<ElementRef<HTMLElement>>('group');

  constructor() {
    afterNextRender(() => this.group().nativeElement.focus());
  }

  /** Nach „Code abgelaufen – neu eingeben“ wieder leer. */
  clear(): void {
    this.digits.set('');
  }

  protected add(digit: string): void {
    if (this.busy() || this.complete()) return;
    this.set(this.digits() + digit);
  }

  protected remove(): void {
    if (this.busy()) return;
    this.digits.update((value) => value.slice(0, -1));
  }

  protected onKey(event: KeyboardEvent): void {
    if (/^\d$/.test(event.key)) {
      event.preventDefault();
      this.add(event.key);
    } else if (event.key === 'Backspace') {
      event.preventDefault();
      this.remove();
    }
  }

  protected onPaste(event: ClipboardEvent): void {
    const text = normalizeCode(event.clipboardData?.getData('text') ?? '');
    if (!text || this.busy()) return;
    event.preventDefault();
    this.set(text);
  }

  private set(value: string): void {
    const digits = normalizeCode(value);
    this.digits.set(digits);
    if (digits.length === CODE_LENGTH) this.code.emit(digits);
  }
}
