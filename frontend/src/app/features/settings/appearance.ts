import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import { WeightUnit } from '../../core/format/weight';
import { LANGUAGES, Language } from '../../core/i18n/i18n.config';
import { PreferencesService, ThemeChoice } from '../../core/preferences/preferences.service';
import { Card } from '../../shared/ui/card/card';
import { Segmented } from '../../shared/ui/form/segmented';

/** Einstellungen › Darstellung (docs/04 §5.12, FA-SET-01 bis 03): Sprache, Gewichtseinheit, Design. */
@Component({
  selector: 'gp-appearance-settings',
  imports: [Card, Segmented, TranslatePipe],
  template: `
    <gp-card>
      <h2 class="title">{{ 'settings.appearance.title' | translate }}</h2>
      <p class="hint">{{ 'settings.appearance.hint' | translate }}</p>

      <!-- Sichtbare Beschriftung; Screenreader lesen sie über [label] der Gruppe. -->
      <span class="label" aria-hidden="true">{{ 'settings.appearance.language' | translate }}</span>
      <gp-segmented
        [label]="'settings.appearance.language' | translate"
        [options]="languages"
        [value]="preferences.language()"
        (valueChange)="setLanguage($event)"
      />
      <!-- Sichtbare Beschriftung; Screenreader lesen sie über [label] der Gruppe. -->
      <span class="label" aria-hidden="true">{{
        'settings.appearance.weightUnit' | translate
      }}</span>
      <gp-segmented
        [label]="'settings.appearance.weightUnit' | translate"
        [options]="units"
        [value]="preferences.weightUnit()"
        (valueChange)="setUnit($event)"
      />
      <!-- Sichtbare Beschriftung; Screenreader lesen sie über [label] der Gruppe. -->
      <span class="label" aria-hidden="true">{{ 'settings.appearance.theme' | translate }}</span>
      <gp-segmented
        [label]="'settings.appearance.theme' | translate"
        [options]="[
          { value: 'system', label: 'settings.appearance.themeSystem' | translate },
          { value: 'light', label: 'settings.appearance.themeLight' | translate },
          { value: 'dark', label: 'settings.appearance.themeDark' | translate },
        ]"
        [value]="preferences.theme()"
        (valueChange)="setTheme($event)"
      />
      <p class="hint">{{ 'settings.appearance.themeHint' | translate }}</p>

      <p class="example">
        <span class="label">{{ 'settings.appearance.example' | translate }}</span>
        <span class="gp-num">{{ 'settings.appearance.exampleText' | translate: example() }}</span>
      </p>
    </gp-card>
  `,
  styles: `
    gp-card {
      display: grid;
      gap: var(--gp-space-3);
      max-width: 640px;
    }

    .title {
      font: var(--gp-text-title-m);
    }

    .hint {
      color: var(--gp-color-text-muted);
      font: var(--gp-text-body-s);
    }

    .example {
      display: grid;
      gap: var(--gp-space-1);
    }

    .label {
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      color: var(--gp-color-text-muted);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AppearanceSettings {
  protected readonly preferences = inject(PreferencesService);
  private readonly format = inject(FormatService);

  /** Sprachnamen stehen immer in der eigenen Sprache („English“ auch in der deutschen Oberfläche). */
  protected readonly languages = LANGUAGES.map((value) => ({
    value,
    label: value === 'de' ? 'Deutsch' : 'English',
  }));
  protected readonly units = (['kg', 'lb'] as const).map((value) => ({ value, label: value }));

  /** Beispielwerte, damit die Wirkung sofort sichtbar ist. */
  protected readonly example = computed(() => {
    this.format.language();
    return {
      weight: this.format.weight(82.5, this.preferences.weightUnit()),
      duration: this.format.duration(3930),
      date: this.format.date(new Date(), 'long'),
    };
  });

  protected setLanguage(value: string | null): void {
    if (value) this.preferences.language.set(value as Language);
  }

  protected setUnit(value: string | null): void {
    if (value) this.preferences.weightUnit.set(value as WeightUnit);
  }

  protected setTheme(value: string | null): void {
    if (value) this.preferences.theme.set(value as ThemeChoice);
  }
}
