import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { Button } from '../../shared/ui/button/button';
import { Field, Input } from '../../shared/ui/form/field';
import { type DescriptionLanguage } from './admin-api';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

export interface DescriptionEditData {
  readonly name: string;
  readonly language: DescriptionLanguage;
  readonly text: string | null;
  /** Text der anderen Sprache als Vorlage zum Vergleich. */
  readonly original: string | null;
}

/** Höchste Länge wie `Exercise.MAX_DESCRIPTION` auf dem Server. */
export const MAX_DESCRIPTION = 4000;

/**
 * Beschreibung bearbeiten (#104, Prüfliste „Beschreibungen“): Text einer Sprache, daneben der Text der anderen
 * Sprache. Schließt mit dem neuen Text; der gilt danach als geprüft.
 */
@Component({
  selector: 'gp-description-edit-sheet',
  imports: [Button, Field, Input, TranslatePipe],
  template: `
    <form class="sheet" (submit)="$event.preventDefault(); save()">
      <h2 class="title">
        {{ 'admin.descriptions.editTitle.' + data.language | translate: { name: data.name } }}
      </h2>
      @if (data.original) {
        <div class="original">
          <p class="label">{{ 'admin.descriptions.original' | translate }}</p>
          <p class="text" [attr.lang]="data.language === 'de' ? 'en' : 'de'">
            {{ data.original }}
          </p>
        </div>
      }
      <gp-field [label]="'admin.descriptions.text.' + data.language | translate">
        <textarea
          gpInput
          rows="8"
          data-testid="description-text"
          [attr.lang]="data.language"
          [attr.maxlength]="max"
          [value]="text()"
          (input)="text.set($any($event.target).value)"
        ></textarea>
      </gp-field>
      <div class="buttons">
        <button gpButton type="submit" [disabled]="!valid()">
          {{ 'admin.descriptions.save' | translate }}
        </button>
        <button gpButton="secondary" type="button" (click)="ref.close()">
          {{ 'exercises.form.cancel' | translate }}
        </button>
      </div>
    </form>
  `,
  styles: `
    .sheet {
      display: grid;
      gap: var(--gp-space-4);
    }

    .title {
      font: var(--gp-text-title-m);
    }

    .label {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-label);
    }

    .text {
      white-space: pre-line;
      font: var(--gp-text-body-s);
    }

    .buttons {
      display: flex;
      gap: var(--gp-space-2);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class DescriptionEditSheet {
  protected readonly ref = inject<SheetRef<string>>(SheetRef);
  protected readonly data = inject<DescriptionEditData>(SHEET_DATA);
  protected readonly max = MAX_DESCRIPTION;
  protected readonly text = signal(this.data.text ?? '');
  protected readonly valid = computed(() => {
    const text = this.text().trim();
    return text.length > 0 && text.length <= MAX_DESCRIPTION;
  });

  protected save(): void {
    if (this.valid()) this.ref.close(this.text().trim());
  }
}
