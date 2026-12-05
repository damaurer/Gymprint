import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { HOMEGYM_DEFAULT_NAME_KEY, HOMEGYM_NAME_MAX } from '../../core/gyms/homegym';
import { Button } from '../../shared/ui/button/button';
import { Field, Input } from '../../shared/ui/form/field';
import { SheetRef } from '../../shared/ui/sheet/sheet-ref';

/**
 * „Homegym anlegen“ (#89, FA-GYM-18): nur ein Name, vorbelegt mit „Homegym“. Keine Adresse; das Homegym erscheint nie
 * in Suche oder Umkreis. Liefert den Namen, die Suche legt an und öffnet die Geräteliste.
 */
@Component({
  selector: 'gp-homegym-new-sheet',
  imports: [Button, Field, Input, TranslatePipe],
  template: `
    <form class="form" novalidate (submit)="$event.preventDefault(); save()">
      <h2 class="title">{{ 'gyms.home.newTitle' | translate }}</h2>
      <p class="hint">{{ 'gyms.home.newHint' | translate }}</p>
      <gp-field [label]="'gyms.new.name' | translate" [required]="true" [error]="nameError()">
        <input
          gpInput
          type="text"
          autocomplete="off"
          data-testid="homegym-name"
          [attr.maxlength]="max"
          [value]="name()"
          (input)="name.set($any($event.target).value)"
        />
      </gp-field>
      <div class="actions">
        <button gpButton="primary" type="submit" data-testid="homegym-create">
          {{ 'gyms.home.create' | translate }}
        </button>
        <button gpButton="secondary" type="button" (click)="ref.close()">
          {{ 'gyms.master.cancel' | translate }}
        </button>
      </div>
    </form>
  `,
  styles: `
    .form {
      display: grid;
      gap: var(--gp-space-4);
    }

    .title {
      font: var(--gp-text-title-l);
    }

    .hint {
      color: var(--gp-color-text-secondary);
    }

    .actions {
      display: grid;
      gap: var(--gp-space-2);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class HomegymNewSheet {
  protected readonly ref = inject<SheetRef<string>>(SheetRef);
  private readonly translate = inject(TranslateService);
  protected readonly max = HOMEGYM_NAME_MAX;

  protected readonly name = signal(this.translate.instant(HOMEGYM_DEFAULT_NAME_KEY) as string);
  private readonly submitted = signal(false);

  protected readonly nameError = computed(() =>
    this.submitted() && this.name().trim() === ''
      ? (this.translate.instant('gyms.new.nameRequired') as string)
      : null,
  );

  protected save(): void {
    this.submitted.set(true);
    if (this.nameError()) return;
    this.ref.close(this.name().trim());
  }
}
