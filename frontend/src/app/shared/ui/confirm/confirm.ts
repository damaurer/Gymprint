import { DIALOG_DATA, DialogRef } from '@angular/cdk/dialog';
import {
  ChangeDetectionStrategy,
  Component,
  Injectable,
  computed,
  inject,
  signal,
} from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { Button } from '../button/button';
import { Field, Input } from '../form/field';
import { SheetService } from '../sheet/sheet.service';

export interface ConfirmOptions {
  readonly title: string;
  readonly message: string;
  readonly confirmLabel: string;
  /** Standard: „Abbrechen“. */
  readonly cancelLabel?: string;
  /** Gefahraktion: Bestätigen erscheint als rote Gefahrschaltfläche. */
  readonly danger?: boolean;
  /** Doppelte Bestätigung: Bestätigen erst nach Eingabe dieses Worts (z. B. Kontolöschung). */
  readonly requireText?: string;
}

/** Rückfrage im Sheet (docs/04 §4.1): Bestätigungen stehen in der Daumenzone. */
@Component({
  selector: 'gp-confirm',
  imports: [Button, Field, Input, TranslatePipe],
  template: `
    <h2 class="title">{{ data.title }}</h2>
    <p class="message">{{ data.message }}</p>
    @if (data.requireText; as word) {
      <gp-field [label]="'ui.confirm.typeToConfirm' | translate: { word }">
        <input gpInput type="text" autocomplete="off" [value]="typed()" (input)="onType($event)" />
      </gp-field>
    }
    <div class="actions">
      <button
        [gpButton]="data.danger ? 'danger' : 'primary'"
        type="button"
        [disabled]="!confirmable()"
        (click)="ref.close(true)"
      >
        {{ data.confirmLabel }}
      </button>
      <button gpButton="secondary" type="button" (click)="ref.close(false)">
        {{ data.cancelLabel ?? ('ui.confirm.cancel' | translate) }}
      </button>
    </div>
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-4);
    }

    .title {
      font: var(--gp-text-title-l);
    }

    .message {
      color: var(--gp-color-text-secondary);
    }

    .actions {
      display: grid;
      gap: var(--gp-space-2);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Confirm {
  protected readonly data = inject<ConfirmOptions>(DIALOG_DATA);
  protected readonly ref = inject<DialogRef<boolean>>(DialogRef);
  protected readonly typed = signal('');
  protected readonly confirmable = computed(
    () =>
      !this.data.requireText ||
      this.typed().trim().toLocaleUpperCase() === this.data.requireText.toLocaleUpperCase(),
  );

  protected onType(event: Event): void {
    this.typed.set((event.target as HTMLInputElement).value);
  }
}

/** Fragt nach und liefert true nur bei ausdrücklicher Bestätigung. */
@Injectable({ providedIn: 'root' })
export class ConfirmService {
  private readonly sheets = inject(SheetService);

  async confirm(options: ConfirmOptions): Promise<boolean> {
    const handle = this.sheets.open<boolean, ConfirmOptions>(Confirm, {
      label: options.title,
      data: options,
    });
    return (await handle.result) === true;
  }
}
