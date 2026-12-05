import { DialogRef } from '@angular/cdk/dialog';
import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { Button } from '../ui/button/button';
import { Field, Input } from '../ui/form/field';

/** Einfache Prüfung im Client; die eigentliche Prüfung macht der Server (@Email). */
const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

/**
 * Erfassungsmaske „Person einladen“ (#46) als Sheet über `SheetService`; schließt mit der E-Mail-Adresse.
 * Gleich für Administration und Mitglieder.
 */
@Component({
  selector: 'gp-invite-sheet',
  imports: [Button, Field, Input, TranslatePipe],
  template: `
    <form (submit)="$event.preventDefault(); submit()">
      <h2 class="title">{{ 'invitations.sheet.title' | translate }}</h2>
      <p class="hint">{{ 'invitations.sheet.description' | translate }}</p>
      <gp-field
        [label]="'invitations.sheet.email' | translate"
        [error]="showError() ? ('error.field.email' | translate) : null"
        [required]="true"
      >
        <input
          gpInput
          type="email"
          autocomplete="off"
          inputmode="email"
          maxlength="254"
          [value]="email()"
          (input)="email.set($any($event.target).value); touched.set(false)"
        />
      </gp-field>
      <div class="buttons">
        <button gpButton type="submit">{{ 'invitations.sheet.send' | translate }}</button>
        <button gpButton="secondary" type="button" (click)="ref.close()">
          {{ 'invitations.sheet.cancel' | translate }}
        </button>
      </div>
    </form>
  `,
  styles: `
    form {
      display: grid;
      gap: var(--gp-space-4);
    }

    .title {
      font: var(--gp-text-title-m);
    }

    .hint {
      color: var(--gp-color-text-muted);
    }

    .buttons {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class InviteSheet {
  protected readonly ref = inject<DialogRef<string>>(DialogRef);
  protected readonly email = signal('');
  protected readonly touched = signal(false);
  private readonly valid = computed(() => EMAIL.test(this.email().trim()));
  protected readonly showError = computed(() => this.touched() && !this.valid());

  protected submit(): void {
    this.touched.set(true);
    if (this.valid()) this.ref.close(this.email().trim());
  }
}
